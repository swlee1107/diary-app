"""Database layer with SQLite WAL mode for safety and concurrency."""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from src.utils.paths import get_user_data_dir


@dataclass
class Entry:
    """Diary entry data class."""
    id: int
    entry_date: str          # 'YYYY-MM-DD'
    content: str
    mood: str | None
    tags: str | None
    created_at: str
    updated_at: str


@dataclass
class Capsule:
    """Time capsule data class (locked until open_date)."""
    id: int
    open_date: str           # 'YYYY-MM-DD'
    content: str
    created_at: str
    opened: bool


def get_db_path() -> Path:
    """Get platform-appropriate database path."""
    return get_user_data_dir("diary-app") / "diary.db"


DB_PATH = get_db_path()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA foreign_keys=ON;
PRAGMA busy_timeout=5000;

CREATE TABLE IF NOT EXISTS entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_date  TEXT NOT NULL UNIQUE,  -- 'YYYY-MM-DD'
    content     TEXT NOT NULL DEFAULT '',
    mood        TEXT,                  -- emoji or text
    tags        TEXT,                  -- space-separated tags '#daily #study'
    created_at  TEXT DEFAULT (datetime('now')),
    updated_at  TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_date ON entries(entry_date);
CREATE INDEX IF NOT EXISTS idx_mood ON entries(mood);
CREATE INDEX IF NOT EXISTS idx_tags ON entries(tags);

CREATE TRIGGER IF NOT EXISTS trg_updated_at
AFTER UPDATE ON entries
BEGIN
    UPDATE entries SET updated_at = datetime('now') WHERE id = NEW.id;
END;

CREATE TABLE IF NOT EXISTS time_capsules (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    open_date   TEXT NOT NULL,             -- 'YYYY-MM-DD' (날짜 잠금)
    content     TEXT NOT NULL,
    created_at  TEXT DEFAULT (datetime('now')),
    opened      INTEGER NOT NULL DEFAULT 0 -- 0=봉인, 1=열람함
);

CREATE INDEX IF NOT EXISTS idx_capsule_open_date ON time_capsules(open_date);
"""


@contextmanager
def get_conn():
    """Context manager for database connections with WAL mode."""
    conn = sqlite3.connect(DB_PATH, timeout=5.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    # Ensure WAL mode is active for this connection
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Initialize database schema."""
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def upsert_entry(entry_date: str, content: str, mood: str = "", tags: str = "") -> int:
    """Insert or update a diary entry."""
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO entries (entry_date, content, mood, tags)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(entry_date) DO UPDATE SET
                   content = excluded.content,
                   mood = excluded.mood,
                   tags = excluded.tags""",
            (entry_date, content, mood or None, tags or None)
        )
        return cur.lastrowid


def get_entry(entry_date: str) -> Entry | None:
    """Get a single entry by date."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM entries WHERE entry_date = ?", (entry_date,)
        ).fetchone()
        return Entry(**row) if row else None


def list_entries(limit: int = 100, offset: int = 0) -> list[Entry]:
    """List entries in descending date order (newest first)."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM entries ORDER BY entry_date DESC LIMIT ? OFFSET ?",
            (limit, offset)
        ).fetchall()
        return [Entry(**r) for r in rows]


def search_entries(query: str, limit: int = 100) -> list[Entry]:
    """Search entries by content, tags, or mood."""
    with get_conn() as conn:
        like = f"%{query}%"
        rows = conn.execute(
            """SELECT * FROM entries
               WHERE content LIKE ? OR tags LIKE ? OR mood LIKE ?
               ORDER BY entry_date DESC LIMIT ?""",
            (like, like, like, limit)
        ).fetchall()
        return [Entry(**r) for r in rows]


def delete_entry(entry_date: str) -> bool:
    """Delete an entry by date. Returns True if deleted."""
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM entries WHERE entry_date = ?", (entry_date,))
        return cur.rowcount > 0


def get_entry_count() -> int:
    """Get total number of entries."""
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]


def get_date_range() -> tuple[str | None, str | None]:
    """Get earliest and latest entry dates."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT MIN(entry_date), MAX(entry_date) FROM entries"
        ).fetchone()
        return (row[0], row[1]) if row else (None, None)


def vacuum_db() -> None:
    """Vacuum database to reclaim space."""
    with get_conn() as conn:
        conn.execute("VACUUM;")


# --- Feature queries: memories, heat map, mood stats, streak ---


def get_on_this_day(month: int, day: int) -> list[Entry]:
    """Get entries written on the same month/day in past years (newest first)."""
    pattern = f"%-{month:02d}-{day:02d}"
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM entries WHERE entry_date LIKE ? ORDER BY entry_date DESC",
            (pattern,),
        ).fetchall()
        return [Entry(**r) for r in rows]


def get_month_heat(year: int, month: int) -> dict[str, int]:
    """Get content length per entry_date for a month: {'YYYY-MM-DD': length}."""
    start = f"{year:04d}-{month:02d}-01"
    end = f"{year:04d}-{month:02d}-31"  # ISO 문자열 비교로 월 전체 커버
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT entry_date, LENGTH(content) FROM entries WHERE entry_date BETWEEN ? AND ?",
            (start, end),
        ).fetchall()
        return {r[0]: r[1] for r in rows}


def get_mood_stats(year: int, month: int) -> list[tuple[str, int]]:
    """Get mood counts for a month, sorted by count descending."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT mood, COUNT(*) FROM entries
               WHERE entry_date LIKE ? AND mood IS NOT NULL AND mood != ''
               GROUP BY mood ORDER BY COUNT(*) DESC""",
            (f"{year:04d}-{month:02d}-%",),
        ).fetchall()
        return [(r[0], r[1]) for r in rows]


def list_entry_dates() -> set[str]:
    """Get the set of all entry dates (for streak calculation)."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT entry_date FROM entries WHERE content != ''"
        ).fetchall()
        return {r[0] for r in rows}


def get_streak() -> int:
    """Count consecutive writing days ending today (or yesterday if today is unwritten)."""
    from datetime import date, timedelta

    dates = list_entry_dates()
    if not dates:
        return 0

    day = date.today()
    if day.isoformat() not in dates:
        day -= timedelta(days=1)  # 오늘 아직 못 썼으면 어제부터 계산
        if day.isoformat() not in dates:
            return 0

    streak = 0
    while day.isoformat() in dates:
        streak += 1
        day -= timedelta(days=1)
    return streak


# --- Time capsules (date-locked letters to your future self) ---


def create_capsule(open_date: str, content: str) -> int:
    """Create a time capsule that unlocks on open_date."""
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO time_capsules (open_date, content) VALUES (?, ?)",
            (open_date, content),
        )
        return cur.lastrowid


def list_capsules() -> list[Capsule]:
    """List all time capsules, soonest to unlock first."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT * FROM time_capsules
               ORDER BY opened ASC, open_date ASC, id DESC"""
        ).fetchall()
        return [
            Capsule(
                id=r["id"],
                open_date=r["open_date"],
                content=r["content"],
                created_at=r["created_at"],
                opened=bool(r["opened"]),
            )
            for r in rows
        ]


def get_due_capsules(today: str) -> list[Capsule]:
    """Get unopened capsules whose open_date has arrived or passed."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT * FROM time_capsules
               WHERE opened = 0 AND open_date <= ?
               ORDER BY open_date ASC""",
            (today,),
        ).fetchall()
        return [
            Capsule(
                id=r["id"],
                open_date=r["open_date"],
                content=r["content"],
                created_at=r["created_at"],
                opened=bool(r["opened"]),
            )
            for r in rows
        ]


def mark_capsule_opened(capsule_id: int) -> bool:
    """Mark a capsule as opened (unlocked)."""
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE time_capsules SET opened = 1 WHERE id = ?", (capsule_id,)
        )
        return cur.rowcount > 0


def delete_capsule(capsule_id: int) -> bool:
    """Delete a time capsule by id."""
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM time_capsules WHERE id = ?", (capsule_id,))
        return cur.rowcount > 0

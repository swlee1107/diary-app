"""Database layer with SQLite WAL mode for safety and concurrency."""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import platformdirs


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


def get_db_path() -> Path:
    """Get platform-appropriate database path."""
    return Path(platformdirs.user_data_dir("diary-app", "DiaryApp")) / "diary.db"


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

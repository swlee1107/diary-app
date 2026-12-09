"""Database layer tests."""


# Import after path setup
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.db import (
    delete_entry,
    get_date_range,
    get_entry,
    get_entry_count,
    init_db,
    list_entries,
    search_entries,
    upsert_entry,
)


@pytest.fixture(autouse=True)
def temp_db(monkeypatch):
    """Use a temporary database for each test."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        tmp_path = Path(f.name)

    # Patch the DB_PATH
    monkeypatch.setattr("src.db.DB_PATH", tmp_path)
    monkeypatch.setattr("src.db.get_db_path", lambda: tmp_path)

    init_db()
    yield

    # Cleanup
    try:
        tmp_path.unlink()
        # Also remove WAL/SHM files
        for suffix in ["-wal", "-shm"]:
            wal_file = tmp_path.with_suffix(tmp_path.suffix + suffix)
            if wal_file.exists():
                wal_file.unlink()
    except OSError:
        pass


def test_init_db_creates_schema():
    """Test that database initialization creates tables and indexes."""
    # If we get here without error, schema was created
    count = get_entry_count()
    assert count == 0


def test_upsert_and_get():
    """Test inserting and retrieving an entry."""
    upsert_entry("2026-12-09", "첫 번째 일기", "😊", "#테스트 #일상")
    entry = get_entry("2026-12-09")

    assert entry is not None
    assert entry.entry_date == "2026-12-09"
    assert entry.content == "첫 번째 일기"
    assert entry.mood == "😊"
    assert entry.tags == "#테스트 #일상"
    assert entry.created_at is not None
    assert entry.updated_at is not None


def test_upsert_update_existing():
    """Test updating an existing entry."""
    upsert_entry("2026-12-09", "원본 내용", "😊", "#원본")
    upsert_entry("2026-12-09", "수정된 내용", "😢", "#수정")

    entry = get_entry("2026-12-09")
    assert entry.content == "수정된 내용"
    assert entry.mood == "😢"
    assert entry.tags == "#수정"
    # Both timestamps may be same if within same second (SQLite second precision)
    # Just verify they're valid timestamps
    assert entry.created_at is not None
    assert entry.updated_at is not None


def test_upsert_empty_mood_tags():
    """Test upsert with empty mood and tags."""
    upsert_entry("2026-12-10", "기분/태그 없음", "", "")
    entry = get_entry("2026-12-10")

    assert entry.mood is None or entry.mood == ""
    assert entry.tags is None or entry.tags == ""


def test_get_nonexistent_entry():
    """Test getting an entry that doesn't exist."""
    entry = get_entry("2026-01-01")
    assert entry is None


def test_list_entries_order():
    """Test entries are listed in descending date order."""
    upsert_entry("2026-12-01", "1일")
    upsert_entry("2026-12-03", "3일")
    upsert_entry("2026-12-02", "2일")

    entries = list_entries()
    assert len(entries) == 3
    assert [e.entry_date for e in entries] == ["2026-12-03", "2026-12-02", "2026-12-01"]


def test_list_entries_limit_offset():
    """Test pagination with limit and offset."""
    for i in range(5):
        upsert_entry(f"2026-12-{i+1:02d}", f"{i+1}일")

    # First page
    page1 = list_entries(limit=2, offset=0)
    assert len(page1) == 2
    assert page1[0].entry_date == "2026-12-05"
    assert page1[1].entry_date == "2026-12-04"

    # Second page
    page2 = list_entries(limit=2, offset=2)
    assert len(page2) == 2
    assert page2[0].entry_date == "2026-12-03"
    assert page2[1].entry_date == "2026-12-02"


def test_search_by_content():
    """Test searching entries by content."""
    upsert_entry("2026-12-01", "파이썬 공부함", tags="#공부")
    upsert_entry("2026-12-02", "자바스크립트 학습", tags="#공부")
    upsert_entry("2026-12-03", "그냥 쉬는 날")

    results = search_entries("공부")
    assert len(results) == 2
    assert all("공부" in r.content or "공부" in (r.tags or "") for r in results)


def test_search_by_tags():
    """Test searching entries by tags."""
    upsert_entry("2026-12-01", "내용1", tags="#파이썬 #프로그래밍")
    upsert_entry("2026-12-02", "내용2", tags="#자바 #프로그래밍")
    upsert_entry("2026-12-03", "내용3", tags="#요리")

    results = search_entries("#프로그래밍")
    assert len(results) == 2


def test_search_by_mood():
    """Test searching entries by mood."""
    upsert_entry("2026-12-01", "기쁜 날", mood="😊")
    upsert_entry("2026-12-02", "슬픈 날", mood="😢")
    upsert_entry("2026-12-03", "화난 날", mood="😡")

    results = search_entries("😊")
    assert len(results) == 1
    assert results[0].mood == "😊"


def test_search_case_insensitive():
    """Test that search is case-insensitive."""
    upsert_entry("2026-12-01", "Python Study")
    upsert_entry("2026-12-02", "python practice")

    results = search_entries("PYTHON")
    assert len(results) == 2


def test_search_limit():
    """Test search respects limit."""
    for i in range(10):
        upsert_entry(f"2026-12-{i+1:02d}", f"공부 {i}")

    results = search_entries("공부", limit=3)
    assert len(results) == 3


def test_delete_entry():
    """Test deleting an entry."""
    upsert_entry("2026-12-09", "지울 글")
    assert delete_entry("2026-12-09") is True
    assert get_entry("2026-12-09") is None
    # Deleting again should return False
    assert delete_entry("2026-12-09") is False


def test_delete_nonexistent():
    """Test deleting non-existent entry returns False."""
    assert delete_entry("2026-01-01") is False


def test_get_entry_count():
    """Test entry count."""
    assert get_entry_count() == 0
    upsert_entry("2026-12-01", "첫 번째")
    assert get_entry_count() == 1
    upsert_entry("2026-12-02", "두 번째")
    assert get_entry_count() == 2
    delete_entry("2026-12-01")
    assert get_entry_count() == 1


def test_get_date_range():
    """Test getting date range."""
    assert get_date_range() == (None, None)

    upsert_entry("2026-12-01", "첫 번째")
    upsert_entry("2026-12-10", "마지막")
    upsert_entry("2026-12-05", "중간")

    first, last = get_date_range()
    assert first == "2026-12-01"
    assert last == "2026-12-10"


def test_unicode_content():
    """Test handling of Unicode content (Korean, emojis, etc.)."""
    content = "한글 내용 😊🎉\n두 번째 줄\n특수문자: <>&\"'"
    upsert_entry("2026-12-09", content, "😍", "#유니코드 #테스트")

    entry = get_entry("2026-12-09")
    assert entry.content == content
    assert entry.mood == "😍"
    assert entry.tags == "#유니코드 #테스트"


def test_long_content():
    """Test handling of long content."""
    long_content = "아주 긴 내용. " * 1000  # ~15KB
    upsert_entry("2026-12-09", long_content)

    entry = get_entry("2026-12-09")
    assert entry.content == long_content


def test_wal_mode_enabled():
    """Test that WAL mode is enabled."""
    from src.db import get_conn
    with get_conn() as conn:
        result = conn.execute("PRAGMA journal_mode;").fetchone()
        assert result[0].lower() == "wal"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

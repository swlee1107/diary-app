"""Database layer tests."""


# Import after path setup
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.db import (
    create_capsule,
    delete_capsule,
    delete_entry,
    get_date_range,
    get_due_capsules,
    get_entry,
    get_entry_count,
    get_month_heat,
    get_mood_stats,
    get_on_this_day,
    get_streak,
    init_db,
    list_capsules,
    list_entries,
    mark_capsule_opened,
    search_entries,
    upsert_entry,
)
from src.data.prompts import PROMPTS, get_today_prompt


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


# --- 작년 오늘 (On This Day) ---


def test_get_on_this_day():
    """Test finding past entries on the same month/day."""
    upsert_entry("2024-12-12", "2년 전 오늘")
    upsert_entry("2025-12-12", "작년 오늘")
    upsert_entry("2025-12-11", "다른 날")
    upsert_entry("2026-01-12", "다른 달")

    memories = get_on_this_day(12, 12)
    dates = [m.entry_date for m in memories]
    assert dates == ["2025-12-12", "2024-12-12"]  # newest first


def test_get_on_this_day_empty():
    """Test no memories when nothing was written on this day."""
    assert get_on_this_day(3, 15) == []


# --- 잔디 캘린더 (Month heat) ---


def test_get_month_heat():
    """Test heat map returns content lengths per date."""
    upsert_entry("2026-12-05", "짧은 글")
    upsert_entry("2026-12-06", "더 긴 글입니다" * 10)

    heat = get_month_heat(2026, 12)
    assert heat["2026-12-05"] == len("짧은 글")
    assert heat["2026-12-06"] == len("더 긴 글입니다" * 10)
    assert "2026-12-07" not in heat


def test_get_month_heat_month_boundary():
    """Test heat map does not leak into adjacent months."""
    upsert_entry("2026-11-30", "11월 글")
    upsert_entry("2026-12-01", "12월 글")
    upsert_entry("2027-01-01", "1월 글")

    heat = get_month_heat(2026, 12)
    assert list(heat.keys()) == ["2026-12-01"]


# --- 기분 통계 (Mood stats) ---


def test_get_mood_stats():
    """Test mood counting for a month."""
    upsert_entry("2026-12-01", "1", mood="😊")
    upsert_entry("2026-12-02", "2", mood="😊")
    upsert_entry("2026-12-03", "3", mood="😢")
    upsert_entry("2026-12-04", "4", mood="")  # 빈 기분 제외

    stats = get_mood_stats(2026, 12)
    assert stats[0] == ("😊", 2)
    assert ("😢", 1) in stats
    assert all(mood for mood, _ in stats)


def test_get_mood_stats_month_scope():
    """Test mood stats are scoped to a single month."""
    upsert_entry("2026-11-30", "11월", mood="😡")
    upsert_entry("2026-12-01", "12월", mood="😊")

    assert get_mood_stats(2026, 12) == [("😊", 1)]
    assert get_mood_stats(2026, 11) == [("😡", 1)]


# --- 작성 스트릭 (Streak) ---


def test_get_streak_empty():
    """Test streak is 0 with no entries."""
    assert get_streak() == 0


def test_get_streak_consecutive():
    """Test counting consecutive days ending today."""
    from datetime import date, timedelta
    today = date.today()
    for i in range(3):
        upsert_entry((today - timedelta(days=i)).isoformat(), f"{i}일 전 글")
    upsert_entry((today - timedelta(days=10)).isoformat(), "끊긴 과거 글")

    assert get_streak() == 3


def test_get_streak_yesterday_fallback():
    """Test streak counts from yesterday when today is not yet written."""
    from datetime import date, timedelta
    today = date.today()
    upsert_entry((today - timedelta(days=1)).isoformat(), "어제 글")
    upsert_entry((today - timedelta(days=2)).isoformat(), "그저께 글")

    assert get_streak() == 2


def test_get_streak_gap_resets():
    """Test streak stops at the first gap."""
    from datetime import date, timedelta
    today = date.today()
    upsert_entry(today.isoformat(), "오늘 글")
    upsert_entry((today - timedelta(days=1)).isoformat(), "어제 글")
    upsert_entry((today - timedelta(days=3)).isoformat(), "2일 전 글 (끊김)")

    assert get_streak() == 2


# --- 타임캡슐 (Time capsules) ---


def test_create_and_list_capsules():
    """Test creating and listing time capsules."""
    cid = create_capsule("2027-12-12", "미래의 나에게")
    assert cid > 0

    capsules = list_capsules()
    assert len(capsules) == 1
    assert capsules[0].open_date == "2027-12-12"
    assert capsules[0].content == "미래의 나에게"
    assert capsules[0].opened is False


def test_list_capsules_locked_first():
    """Test capsules sort: unopened soonest first, opened last."""
    c1 = create_capsule("2028-01-01", "먼 미래")
    c2 = create_capsule("2027-01-01", "가까운 미래")
    mark_capsule_opened(c1)

    capsules = list_capsules()
    assert [c.id for c in capsules] == [c2, c1]


def test_get_due_capsules():
    """Test only unopened capsules with open_date <= today are due."""
    past = (date.today() - timedelta(days=1)).isoformat()
    future = (date.today() + timedelta(days=10)).isoformat()

    arrived_id = create_capsule(past, "도착한 편지")
    create_capsule(future, "아직 봉인된 편지")

    due = get_due_capsules(date.today().isoformat())
    assert len(due) == 1
    assert due[0].id == arrived_id


def test_get_due_capsules_excludes_opened():
    """Test opened capsules are not returned as due."""
    past = (date.today() - timedelta(days=1)).isoformat()
    cid = create_capsule(past, "이미 열어본 편지")
    mark_capsule_opened(cid)

    assert get_due_capsules(date.today().isoformat()) == []


def test_mark_capsule_opened():
    """Test marking a capsule as opened."""
    cid = create_capsule("2027-01-01", "내용")
    assert mark_capsule_opened(cid) is True
    assert list_capsules()[0].opened is True
    assert mark_capsule_opened(9999) is False


def test_delete_capsule():
    """Test deleting a capsule."""
    cid = create_capsule("2027-01-01", "지울 편지")
    assert delete_capsule(cid) is True
    assert list_capsules() == []
    assert delete_capsule(cid) is False


def test_capsule_table_survives_reinit():
    """Test init_db is idempotent for the capsules table (migration safety)."""
    create_capsule("2027-01-01", "데이터 보존 확인")
    init_db()  # 재초기화해도 데이터 유지
    assert len(list_capsules()) == 1


# --- 오늘의 질문 (Today's prompt) ---


def test_prompts_non_empty():
    """Test the prompt pool is populated."""
    assert len(PROMPTS) >= 100
    assert all(p.strip() for p in PROMPTS)


def test_get_today_prompt_deterministic():
    """Test the same date always returns the same prompt."""
    from datetime import date as date_cls
    d = date_cls(2026, 12, 12)
    assert get_today_prompt(d) == get_today_prompt(d)


def test_get_today_prompt_cycles():
    """Test prompts cycle through the pool without index errors."""
    from datetime import date as date_cls, timedelta
    base = date_cls(2026, 1, 1)
    seen = {get_today_prompt(base + timedelta(days=i)) for i in range(len(PROMPTS))}
    assert len(seen) == len(PROMPTS)  # 모든 질문이 순환에 포함


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

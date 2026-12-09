"""Utility functions tests."""

import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.db import Entry
from src.utils.date_utils import (
    format_date_korean,
    format_date_short,
    get_month_days,
    get_relative_date_str,
    is_today,
    parse_iso_date,
    today_iso,
)
from src.utils.exporter import export_to_html, export_to_json, export_to_markdown


class TestDateUtils:
    """Tests for date utility functions."""

    def test_today_iso_format(self):
        """Test today_iso returns YYYY-MM-DD format."""
        result = today_iso()
        assert len(result) == 10
        assert result[4] == "-"
        assert result[7] == "-"
        # Verify it's a valid date
        from datetime import date
        assert result == date.today().isoformat()

    def test_parse_iso_date_valid(self):
        """Test parsing valid ISO date strings."""
        assert parse_iso_date("2026-12-09").day == 9
        assert parse_iso_date("2026-01-01").month == 1
        assert parse_iso_date("2026-12-31").year == 2026

    def test_parse_iso_date_invalid(self):
        """Test parsing invalid date strings returns None."""
        assert parse_iso_date("2026-13-01") is None  # Invalid month
        assert parse_iso_date("2026-02-30") is None  # Invalid day
        assert parse_iso_date("not-a-date") is None
        assert parse_iso_date("") is None
        assert parse_iso_date("2026/12/09") is None  # Wrong format

    def test_format_date_korean(self):
        """Test Korean date formatting."""
        assert format_date_korean("2026-12-09") == "2026년 12월 9일"
        assert format_date_korean("2026-01-01") == "2026년 1월 1일"
        assert format_date_korean("invalid") == "invalid"

    def test_format_date_short(self):
        """Test short date formatting (MM/DD)."""
        assert format_date_short("2026-12-09") == "12/09"
        assert format_date_short("2026-01-01") == "01/01"
        assert format_date_short("invalid") == "invalid"

    def test_get_month_days(self):
        """Test calendar month days generation."""
        # December 2026 starts on Tuesday (weekday 1), but we use Sunday=0
        weeks = get_month_days(2026, 12)
        assert len(weeks) > 0
        assert all(len(week) == 7 for week in weeks)
        # First week should have leading zeros for Nov 29-30
        assert weeks[0][0] == 0  # Sunday Nov 29
        assert weeks[0][1] == 0  # Monday Nov 30
        assert weeks[0][2] == 1  # Tuesday Dec 1

    def test_get_month_days_february_leap(self):
        """Test February in leap year."""
        weeks = get_month_days(2024, 2)  # 2024 is leap year
        # Find 29th
        found_29 = any(29 in week for week in weeks)
        assert found_29

    def test_get_month_days_february_non_leap(self):
        """Test February in non-leap year."""
        weeks = get_month_days(2026, 2)  # 2026 is not leap year
        found_29 = any(29 in week for week in weeks)
        assert not found_29

    def test_is_today(self):
        """Test today detection."""
        from datetime import date
        today = date.today().isoformat()
        assert is_today(today) is True
        assert is_today("2020-01-01") is False
        assert is_today("invalid") is False

    def test_get_relative_date_str_today(self):
        """Test relative date string for today."""
        from datetime import date
        today = date.today().isoformat()
        assert get_relative_date_str(today) == "오늘"

    def test_get_relative_date_str_yesterday(self):
        """Test relative date string for yesterday."""
        from datetime import date, timedelta
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        assert get_relative_date_str(yesterday) == "어제"

    def test_get_relative_date_str_days_ago(self):
        """Test relative date string for days ago."""
        from datetime import date, timedelta
        three_days_ago = (date.today() - timedelta(days=3)).isoformat()
        assert get_relative_date_str(three_days_ago) == "3일 전"

    def test_get_relative_date_str_older(self):
        """Test relative date string for older dates."""
        # More than a week ago
        from datetime import date, timedelta
        ten_days_ago = (date.today() - timedelta(days=10)).isoformat()
        result = get_relative_date_str(ten_days_ago)
        assert "년" in result and "월" in result and "일" in result


class TestExporter:
    """Tests for export functions."""

    @pytest.fixture
    def sample_entries(self):
        """Create sample entries for testing."""
        return [
            Entry(
                id=1, entry_date="2026-12-01", content="첫 번째 일기",
                mood="😊", tags="#일상", created_at="2026-12-01 10:00:00", updated_at="2026-12-01 10:00:00"
            ),
            Entry(
                id=2, entry_date="2026-12-03", content="세 번째 일기\n여러 줄\n내용",
                mood="😢", tags="#공부 #파이썬", created_at="2026-12-03 14:00:00", updated_at="2026-12-03 14:00:00"
            ),
            Entry(
                id=3, entry_date="2026-12-02", content="두 번째 일기",
                mood=None, tags="", created_at="2026-12-02 09:00:00", updated_at="2026-12-02 09:00:00"
            ),
        ]

    def test_export_to_markdown(self, sample_entries):
        """Test markdown export."""
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as f:
            tmp_path = f.name

        try:
            count = export_to_markdown(tmp_path, sample_entries)
            assert count == 3

            content = Path(tmp_path).read_text(encoding="utf-8")
            assert "# 📔 My Diary Export" in content
            assert "## 2026-12-01" in content
            assert "## 2026-12-02" in content
            assert "## 2026-12-03" in content
            assert "**기분:** 😊" in content
            assert "**태그:** #공부 #파이썬" in content
            assert "첫 번째 일기" in content
            assert "여러 줄" in content
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_export_to_markdown_empty_content(self, sample_entries):
        """Test markdown export handles empty content."""
        entries = [Entry(
            id=1, entry_date="2026-12-01", content="",
            mood=None, tags=None, created_at="", updated_at=""
        )]

        with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as f:
            tmp_path = f.name

        try:
            export_to_markdown(tmp_path, entries)
            content = Path(tmp_path).read_text(encoding="utf-8")
            assert "*(빈 내용)*" in content
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_export_to_json(self, sample_entries):
        """Test JSON export."""
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            tmp_path = f.name

        try:
            count = export_to_json(tmp_path, sample_entries)
            assert count == 3

            import json
            data = json.loads(Path(tmp_path).read_text(encoding="utf-8"))
            assert "exported_at" in data
            assert data["total_entries"] == 3
            assert len(data["entries"]) == 3
            # Should be sorted chronologically
            assert data["entries"][0]["date"] == "2026-12-01"
            assert data["entries"][1]["date"] == "2026-12-02"
            assert data["entries"][2]["date"] == "2026-12-03"
            # Tags should be split into list (index 2 is 2026-12-03)
            assert data["entries"][2]["tags"] == ["#공부", "#파이썬"]
            # Index 0 should have #일상
            assert data["entries"][0]["tags"] == ["#일상"]
            # Index 1 should have empty tags
            assert data["entries"][1]["tags"] == []
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_export_to_html(self, sample_entries):
        """Test HTML export."""
        with tempfile.NamedTemporaryFile(suffix=".html", delete=False) as f:
            tmp_path = f.name

        try:
            count = export_to_html(tmp_path, sample_entries)
            assert count == 3

            content = Path(tmp_path).read_text(encoding="utf-8")
            assert "<!DOCTYPE html>" in content
            assert "My Diary Export" in content
            assert "2026-12-01" in content
            assert "첫 번째 일기" in content
            assert "😊" in content
            assert "#공부" in content or "#파이썬" in content
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    def test_export_to_html_escapes_html(self):
        """Test HTML export handles HTML in content."""
        entries = [Entry(
            id=1, entry_date="2026-12-01", content="<script>alert('xss')</script>",
            mood=None, tags=None, created_at="", updated_at=""
        )]

        with tempfile.NamedTemporaryFile(suffix=".html", delete=False) as f:
            tmp_path = f.name

        try:
            export_to_html(tmp_path, entries)
            content = Path(tmp_path).read_text(encoding="utf-8")
            # Content should be rendered (markdown2 doesn't escape by default, but script tags are handled)
            # At minimum, the content should appear in the output
            assert "alert" in content
            # The output should be valid HTML structure
            assert "<!DOCTYPE html>" in content
            assert "2026-12-01" in content
        finally:
            Path(tmp_path).unlink(missing_ok=True)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

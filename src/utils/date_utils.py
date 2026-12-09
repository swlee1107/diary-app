"""Date formatting and parsing utilities."""

from datetime import date, datetime


def today_iso() -> str:
    """Get today's date in ISO format (YYYY-MM-DD)."""
    return date.today().isoformat()


def parse_iso_date(date_str: str) -> date | None:
    """Parse ISO date string to date object."""
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return None


def format_date_korean(date_str: str) -> str:
    """Format ISO date as Korean string (YYYY년 MM월 DD일)."""
    d = parse_iso_date(date_str)
    if d:
        return f"{d.year}년 {d.month}월 {d.day}일"
    return date_str


def format_date_short(date_str: str) -> str:
    """Format ISO date as short string (MM/DD)."""
    d = parse_iso_date(date_str)
    if d:
        return f"{d.month:02d}/{d.day:02d}"
    return date_str


def get_month_days(year: int, month: int) -> list[list[int]]:
    """Get calendar weeks for a month (0 for days outside month)."""
    import calendar
    cal = calendar.Calendar(firstweekday=6)  # Sunday start
    return cal.monthdayscalendar(year, month)


def is_today(date_str: str) -> bool:
    """Check if date string is today."""
    return date_str == today_iso()


def get_relative_date_str(date_str: str) -> str:
    """Get relative date string (오늘, 어제, N일 전, or formatted date)."""
    d = parse_iso_date(date_str)
    if not d:
        return date_str

    today = date.today()
    diff = (today - d).days

    if diff == 0:
        return "오늘"
    elif diff == 1:
        return "어제"
    elif diff < 7:
        return f"{diff}일 전"
    else:
        return format_date_korean(date_str)

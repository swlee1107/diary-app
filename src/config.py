"""Configuration management with JSON persistence."""

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from src.utils.paths import get_user_config_dir


def _default_font_family() -> str:
    """Choose platform-appropriate default UI font."""
    if sys.platform == "win32":
        return "Segoe UI"
    elif sys.platform == "darwin":
        return ".AppleSystemUIFont"
    return "sans-serif"


@dataclass
class AppConfig:
    """Application configuration."""
    # UI Settings
    theme: str = "system"           # "light", "dark", "system"
    font_family: str = _default_font_family()
    font_size: int = 10
    editor_font_size: int = 11

    # Behavior
    auto_save_interval: int = 30    # seconds, 0 = disabled
    confirm_delete: bool = True
    start_maximized: bool = False
    remember_window_size: bool = True
    window_width: int = 1000
    window_height: int = 650
    window_x: int = 0
    window_y: int = 0

    # Editor
    show_line_numbers: bool = False
    word_wrap: bool = True
    tab_spaces: int = 4

    # Preview
    preview_markdown: bool = True
    preview_theme: str = "github"   # "github", "gitlab", "light", "dark"

    # Advanced
    enable_wal: bool = True
    backup_on_startup: bool = False

    # Milestones (celebrated once)
    last_streak_milestone: int = 0   # 마지막으로 축하한 연속 작성일
    last_count_milestone: int = 0    # 마지막으로 축하한 총 일기 개수


DEFAULT_CONFIG = AppConfig()

# Allow override for testing
_CONFIG_DIR_OVERRIDE: Path | None = None
_CONFIG_PATH_OVERRIDE: Path | None = None


def _get_config_dir() -> Path:
    """Get config directory, respecting test override."""
    if _CONFIG_DIR_OVERRIDE is not None:
        return _CONFIG_DIR_OVERRIDE
    return get_user_config_dir("diary-app")


def _get_config_path() -> Path:
    """Get config file path, respecting test override."""
    if _CONFIG_PATH_OVERRIDE is not None:
        return _CONFIG_PATH_OVERRIDE
    return _get_config_dir() / "config.json"


def set_config_path_override(config_dir: Path | None = None, config_path: Path | None = None) -> None:
    """Set override paths for testing. Pass None to reset."""
    global _CONFIG_DIR_OVERRIDE, _CONFIG_PATH_OVERRIDE
    _CONFIG_DIR_OVERRIDE = config_dir
    _CONFIG_PATH_OVERRIDE = config_path


def load_config() -> AppConfig:
    """Load configuration from file, falling back to defaults."""
    config_path = _get_config_path()
    if not config_path.exists():
        return DEFAULT_CONFIG

    try:
        with open(config_path, encoding="utf-8") as f:
            data = json.load(f)
        # Merge with defaults to handle missing keys
        merged = {**asdict(DEFAULT_CONFIG), **data}
        return AppConfig(**merged)
    except (json.JSONDecodeError, TypeError, ValueError):
        return DEFAULT_CONFIG


def save_config(config: AppConfig) -> None:
    """Save configuration to file."""
    config_path = _get_config_path()
    try:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(asdict(config), f, indent=2, ensure_ascii=False)
    except OSError:
        pass  # Silently fail - config is not critical


def reset_config() -> AppConfig:
    """Reset to default configuration."""
    save_config(DEFAULT_CONFIG)
    return DEFAULT_CONFIG

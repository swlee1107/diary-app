"""Cross-platform directory helpers with stdlib fallback when platformdirs is not installed."""

import os
import sys
from pathlib import Path

try:
    import platformdirs

    HAS_PLATFORMDIRS = True
except ImportError:
    HAS_PLATFORMDIRS = False


def get_user_data_dir(app_name: str = "diary-app") -> Path:
    """Return platform-appropriate persistent data directory (for SQLite DB)."""
    if HAS_PLATFORMDIRS:
        return Path(platformdirs.user_data_dir(app_name, "DiaryApp"))

    home = Path.home()
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
        base_dir = Path(base) if base else home / "AppData" / "Roaming"
        return base_dir / app_name
    elif sys.platform == "darwin":
        return home / "Library" / "Application Support" / app_name
    else:
        # Linux / XDG
        base = os.environ.get("XDG_DATA_HOME")
        base_dir = Path(base) if base else home / ".local" / "share"
        return base_dir / app_name


def get_user_config_dir(app_name: str = "diary-app") -> Path:
    """Return platform-appropriate configuration directory."""
    if HAS_PLATFORMDIRS:
        return Path(platformdirs.user_config_dir(app_name, "DiaryApp"))

    home = Path.home()
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        base_dir = Path(base) if base else home / "AppData" / "Roaming"
        return base_dir / app_name
    elif sys.platform == "darwin":
        return home / "Library" / "Application Support" / app_name
    else:
        base = os.environ.get("XDG_CONFIG_HOME")
        base_dir = Path(base) if base else home / ".config"
        return base_dir / app_name


def get_user_cache_dir(app_name: str = "diary-app") -> Path:
    """Return platform-appropriate cache directory (for autosave drafts)."""
    if HAS_PLATFORMDIRS:
        return Path(platformdirs.user_cache_dir(app_name, "DiaryApp"))

    home = Path.home()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        base_dir = Path(base) if base else home / "AppData" / "Local"
        return base_dir / app_name / "Cache"
    elif sys.platform == "darwin":
        return home / "Library" / "Caches" / app_name
    else:
        base = os.environ.get("XDG_CACHE_HOME")
        base_dir = Path(base) if base else home / ".cache"
        return base_dir / app_name

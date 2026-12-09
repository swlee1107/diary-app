"""Configuration management tests."""

import json
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.config import (
    DEFAULT_CONFIG,
    AppConfig,
    load_config,
    reset_config,
    save_config,
    set_config_path_override,
)


@pytest.fixture
def temp_config_dir(monkeypatch):
    """Use a temporary directory for config."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        config_path = tmp_path / "config.json"
        set_config_path_override(config_dir=tmp_path, config_path=config_path)
        yield tmp_path
        set_config_path_override(None, None)


def test_default_config_values():
    """Test default configuration has expected values."""
    config = DEFAULT_CONFIG
    assert config.theme == "system"
    assert config.font_size == 10
    assert config.editor_font_size == 11
    assert config.auto_save_interval == 30
    assert config.confirm_delete is True
    assert config.word_wrap is True


def test_load_config_creates_default_when_missing(temp_config_dir):
    """Test load_config returns defaults when config file doesn't exist."""
    config = load_config()
    assert config.theme == "system"
    assert config.auto_save_interval == 30


def test_load_config_reads_existing(temp_config_dir):
    """Test load_config reads existing config file."""
    custom_config = {
        "theme": "dark",
        "font_size": 14,
        "auto_save_interval": 60,
        "confirm_delete": False,
    }
    config_path = temp_config_dir / "config.json"
    config_path.write_text(json.dumps(custom_config), encoding="utf-8")

    config = load_config()
    assert config.theme == "dark"
    assert config.font_size == 14
    assert config.auto_save_interval == 60
    assert config.confirm_delete is False
    # Other values should be defaults
    assert config.editor_font_size == 11


def test_load_config_merges_with_defaults(temp_config_dir):
    """Test load_config merges partial config with defaults."""
    partial_config = {"theme": "light"}
    config_path = temp_config_dir / "config.json"
    config_path.write_text(json.dumps(partial_config), encoding="utf-8")

    config = load_config()
    assert config.theme == "light"
    assert config.font_size == 10  # default
    assert config.auto_save_interval == 30  # default


def test_load_config_handles_invalid_json(temp_config_dir):
    """Test load_config handles corrupted config file."""
    config_path = temp_config_dir / "config.json"
    config_path.write_text("invalid json {", encoding="utf-8")

    config = load_config()
    # Should return defaults
    assert config.theme == "system"


def test_save_config_writes_file(temp_config_dir):
    """Test save_config writes configuration to file."""
    config = AppConfig(theme="dark", font_size=12)
    save_config(config)

    config_path = temp_config_dir / "config.json"
    assert config_path.exists()
    data = json.loads(config_path.read_text(encoding="utf-8"))
    assert data["theme"] == "dark"
    assert data["font_size"] == 12


def test_save_config_creates_directory(temp_config_dir):
    """Test save_config creates config directory if needed."""
    config_path = temp_config_dir / "config.json"
    # Remove directory
    if temp_config_dir.exists():
        import shutil
        shutil.rmtree(temp_config_dir)

    config = AppConfig(theme="dark")
    save_config(config)

    assert config_path.exists()


def test_reset_config(temp_config_dir):
    """Test reset_config restores defaults."""
    # Save custom config first
    custom = AppConfig(theme="dark", font_size=20)
    save_config(custom)

    # Reset
    config = reset_config()

    assert config.theme == "system"
    assert config.font_size == 10

    # File should be updated
    config_path = temp_config_dir / "config.json"
    data = json.loads(config_path.read_text(encoding="utf-8"))
    assert data["theme"] == "system"


def test_config_dataclass_serialization():
    """Test AppConfig can be serialized to dict."""
    config = AppConfig(theme="dark", font_size=14)
    data = config.__dict__

    assert isinstance(data, dict)
    assert data["theme"] == "dark"
    assert data["font_size"] == 14


def test_config_equality():
    """Test AppConfig equality comparison."""
    config1 = AppConfig(theme="dark", font_size=14)
    config2 = AppConfig(theme="dark", font_size=14)
    config3 = AppConfig(theme="light", font_size=14)

    assert config1 == config2
    assert config1 != config3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

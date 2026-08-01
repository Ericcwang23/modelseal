"""Configuration management for ModelSeal.

Stores user settings in a JSON file at a platform-appropriate location.
On Windows: %APPDATA%/ModelSeal/config.json
Fallback: ~/.modelseal/config.json
"""

import json
import os
import sys
from pathlib import Path
from typing import Optional


def get_config_dir() -> Path:
    """Get the platform-appropriate config directory."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA", str(Path.home()))
        config_dir = Path(base) / "ModelSeal"
    else:
        config_dir = Path.home() / ".modelseal"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_config_path() -> Path:
    return get_config_dir() / "config.json"


def get_user_fingerprints_dir() -> Path:
    d = get_config_dir() / "fingerprints"
    d.mkdir(parents=True, exist_ok=True)
    return d


DEFAULT_CONFIG = {
    "theme": "default",
    "samples_per_cell": 30,
    "temperature": 1.0,
    "max_tokens": 16,
    "max_concurrent": 3,
    "max_retries": 3,
    "retry_base_delay": 1.0,
    "threshold": 0.15,
    "last_base_url": "",
    "last_model_name": "",
    "font_size": 13,
    "endpoints": [],
}


def load_config() -> dict:
    """Load config from disk, merging with defaults."""
    path = get_config_path()
    if path.exists():
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            return {**DEFAULT_CONFIG, **saved}
        except (json.JSONDecodeError, IOError):
            pass
    return DEFAULT_CONFIG.copy()


def save_config(config: dict) -> dict:
    """Save config to disk. Only saves non-default values."""
    path = get_config_path()
    # Merge with existing to not lose keys
    existing = load_config()
    existing.update(config)
    path.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    return existing


def get_data_directory() -> str:
    """Get the user data directory path (for UI display)."""
    return str(get_config_dir())

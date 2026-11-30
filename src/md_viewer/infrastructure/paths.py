"""Platform-specific configuration paths."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path

APP_DIR_NAME = "markdown-viewer"
SETTINGS_FILE = "settings.json"


def config_dir(
    environ: Mapping[str, str] | None = None,
    platform: str | None = None,
) -> Path:
    environment = os.environ if environ is None else environ
    current = sys.platform if platform is None else platform

    if current.startswith("win"):
        base = environment.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    elif current == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = environment.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / APP_DIR_NAME


def settings_path(
    environ: Mapping[str, str] | None = None,
    platform: str | None = None,
) -> Path:
    return config_dir(environ, platform) / SETTINGS_FILE

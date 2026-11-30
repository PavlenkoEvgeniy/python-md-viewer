"""Atomic JSON persistence for reader settings."""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path

from md_viewer.domain.settings import Settings
from md_viewer.infrastructure.paths import settings_path


class SettingsError(Exception):
    """Raised when settings cannot be written."""


class SettingsStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path is not None else settings_path()

    def load(self) -> Settings:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return Settings()
        return Settings.from_mapping(data)

    def save(self, settings: Settings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(f".{self.path.name}.tmp")
        payload = json.dumps(settings.to_mapping(), ensure_ascii=False, indent=2) + "\n"
        try:
            temporary.write_text(payload, encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError as exc:
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)
            raise SettingsError(f"Cannot write {self.path}: {exc}") from exc

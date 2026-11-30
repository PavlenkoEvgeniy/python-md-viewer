"""Validated, versioned reader preferences."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

SCHEMA_VERSION = 1
THEMES = ("system", "light", "dark")
LANGUAGES = ("ru", "en")
SIDEBAR_TABS = ("files", "outline")
DEFAULT_ZOOM = 100
MIN_ZOOM = 50
MAX_ZOOM = 300
DEFAULT_SIDEBAR_WIDTH = 330
RECENTS_LIMIT = 20
MAX_EXPANDED_FOLDERS = 200

_GEOMETRY = re.compile(r"^\d+x\d+(?:[+-]\d+[+-]\d+)?$")


def _as_int(value: Any, default: int, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value if low <= value <= high else default


def _as_float(value: Any, default: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    number = float(value)
    return number if 0.0 <= number <= 1.0 else default


def _as_string(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _as_string_list(value: Any, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            continue
        if item not in result:
            result.append(item)
        if len(result) >= limit:
            break
    return result


@dataclass
class Settings:
    schema_version: int = SCHEMA_VERSION
    theme: str = "system"
    zoom: int = DEFAULT_ZOOM
    language: str | None = None
    check_updates: bool = True
    window_geometry: str | None = None
    window_maximized: bool = False
    sidebar_width: int = DEFAULT_SIDEBAR_WIDTH
    sidebar_tab: str = "files"
    recent_documents: list[str] = field(default_factory=list)
    last_document: str | None = None
    last_folder_root: str | None = None
    expanded_folders: list[str] = field(default_factory=list)
    scroll_position: float = 0.0

    @classmethod
    def from_mapping(cls, data: Any) -> Settings:
        if not isinstance(data, dict):
            return cls()

        theme = data.get("theme")
        if theme not in THEMES:
            theme = "system"

        language = data.get("language")
        if language not in LANGUAGES:
            language = None

        tab = data.get("sidebar_tab")
        if tab not in SIDEBAR_TABS:
            tab = "files"

        geometry = data.get("window_geometry")
        if not isinstance(geometry, str) or not _GEOMETRY.match(geometry):
            geometry = None

        return cls(
            schema_version=SCHEMA_VERSION,
            theme=theme,
            zoom=_as_int(data.get("zoom"), DEFAULT_ZOOM, MIN_ZOOM, MAX_ZOOM),
            language=language,
            check_updates=(
                data.get("check_updates") if isinstance(data.get("check_updates"), bool) else True
            ),
            window_geometry=geometry,
            window_maximized=(
                data.get("window_maximized")
                if isinstance(data.get("window_maximized"), bool)
                else False
            ),
            sidebar_width=_as_int(data.get("sidebar_width"), DEFAULT_SIDEBAR_WIDTH, 200, 800),
            sidebar_tab=tab,
            recent_documents=_as_string_list(data.get("recent_documents"), RECENTS_LIMIT),
            last_document=_as_string(data.get("last_document")),
            last_folder_root=_as_string(data.get("last_folder_root")),
            expanded_folders=_as_string_list(data.get("expanded_folders"), MAX_EXPANDED_FOLDERS),
            scroll_position=_as_float(data.get("scroll_position"), 0.0),
        )

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "theme": self.theme,
            "zoom": self.zoom,
            "language": self.language,
            "check_updates": self.check_updates,
            "window_geometry": self.window_geometry,
            "window_maximized": self.window_maximized,
            "sidebar_width": self.sidebar_width,
            "sidebar_tab": self.sidebar_tab,
            "recent_documents": list(self.recent_documents),
            "last_document": self.last_document,
            "last_folder_root": self.last_folder_root,
            "expanded_folders": list(self.expanded_folders),
            "scroll_position": self.scroll_position,
        }

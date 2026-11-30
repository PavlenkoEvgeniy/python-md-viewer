from __future__ import annotations

from md_viewer.domain.settings import Settings


def test_defaults() -> None:
    settings = Settings()

    assert settings.schema_version == 1
    assert settings.theme == "system"
    assert settings.zoom == 100
    assert settings.language is None
    assert settings.check_updates is True
    assert settings.sidebar_width == 330
    assert settings.sidebar_tab == "files"
    assert settings.recent_documents == []
    assert settings.expanded_folders == []
    assert settings.scroll_position == 0.0


def test_non_mapping_returns_defaults() -> None:
    assert Settings.from_mapping(None) == Settings()
    assert Settings.from_mapping([]) == Settings()


def test_valid_mapping() -> None:
    settings = Settings.from_mapping(
        {
            "theme": "dark",
            "zoom": 150,
            "language": "ru",
            "window_geometry": "1200x800+100+50",
            "window_maximized": True,
            "sidebar_width": 400,
            "sidebar_tab": "outline",
            "recent_documents": ["/a.md", "/a.md", "/b.md"],
            "last_document": "/a.md",
            "last_folder_root": "/docs",
            "expanded_folders": ["/docs", "/docs", "/docs/sub"],
            "scroll_position": 0.5,
        }
    )

    assert settings.theme == "dark"
    assert settings.zoom == 150
    assert settings.language == "ru"
    assert settings.window_geometry == "1200x800+100+50"
    assert settings.window_maximized is True
    assert settings.sidebar_width == 400
    assert settings.sidebar_tab == "outline"
    assert settings.recent_documents == ["/a.md", "/b.md"]
    assert settings.expanded_folders == ["/docs", "/docs/sub"]
    assert settings.scroll_position == 0.5


def test_invalid_fields_fall_back_individually() -> None:
    settings = Settings.from_mapping(
        {
            "theme": "neon",
            "zoom": "large",
            "language": "de",
            "window_geometry": "bad",
            "sidebar_width": 10,
            "sidebar_tab": "search",
            "recent_documents": "not-a-list",
            "expanded_folders": [1, None, ""],
            "scroll_position": 2,
        }
    )

    assert settings.theme == "system"
    assert settings.zoom == 100
    assert settings.language is None
    assert settings.window_geometry is None
    assert settings.sidebar_width == 330
    assert settings.sidebar_tab == "files"
    assert settings.recent_documents == []
    assert settings.expanded_folders == []
    assert settings.scroll_position == 0.0


def test_bool_is_not_a_valid_integer() -> None:
    settings = Settings.from_mapping({"zoom": True, "sidebar_width": False})

    assert settings.zoom == 100
    assert settings.sidebar_width == 330


def test_window_maximized_must_be_a_boolean() -> None:
    assert Settings.from_mapping({"window_maximized": "false"}).window_maximized is False
    assert Settings.from_mapping({"window_maximized": True}).window_maximized is True


def test_check_updates_is_a_boolean_setting() -> None:
    assert Settings.from_mapping({}).check_updates is True
    assert Settings.from_mapping({"check_updates": False}).check_updates is False
    assert Settings.from_mapping({"check_updates": "no"}).check_updates is True


def test_zero_and_max_zoom_are_valid() -> None:
    assert Settings.from_mapping({"zoom": 50}).zoom == 50
    assert Settings.from_mapping({"zoom": 300}).zoom == 300


def test_recent_documents_are_limited() -> None:
    settings = Settings.from_mapping({"recent_documents": [f"/{index}.md" for index in range(25)]})

    assert len(settings.recent_documents) == 20
    assert settings.recent_documents[0] == "/0.md"


def test_expanded_folders_are_limited() -> None:
    settings = Settings.from_mapping({"expanded_folders": [f"/{index}" for index in range(250)]})

    assert len(settings.expanded_folders) == 200


def test_to_mapping_roundtrip() -> None:
    original = Settings(
        theme="light",
        zoom=125,
        language="en",
        check_updates=False,
        window_geometry="800x600",
        window_maximized=True,
        sidebar_width=280,
        sidebar_tab="outline",
        recent_documents=["/a.md"],
        last_document="/a.md",
        last_folder_root="/",
        expanded_folders=["/"],
        scroll_position=0.25,
    )

    restored = Settings.from_mapping(original.to_mapping())

    assert restored == original

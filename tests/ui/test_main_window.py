from __future__ import annotations

import base64
import contextlib
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote

import pytest

from md_viewer.domain.settings import Settings
from md_viewer.domain.update_checker import UpdateInfo
from md_viewer.infrastructure.image_loader import RemoteImageLoader

pytestmark = pytest.mark.skipif(
    sys.platform != "linux" or not os.environ.get("DISPLAY"),
    reason="Tk UI tests need an X display on Linux",
)

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAFgwJ/lK3Q6wAAAABJRU5ErkJggg=="
)


@pytest.fixture
def docs(tmp_path: Path) -> Path:
    root = tmp_path / "docs"
    root.mkdir()
    (root / "sub").mkdir()
    (root / "pic.png").write_bytes(PNG_1X1)
    (root / "index.md").write_text(
        "# Title\n\n## Features\n\n"
        "- [x] task\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n"
        "```python\nprint('hi')\n```\n\n"
        "[other](other.md) [web](https://example.com) [local](image.png)\n\n"
        "![local](pic.png) ![remote](https://example.com/x.png)\n",
        encoding="utf-8",
    )
    (root / "other.md").write_text("# Other\n\n[back](index.md#features)\n", encoding="utf-8")
    (root / "sub" / "deep.markdown").write_text("# Deep\n", encoding="utf-8")
    return root


@pytest.fixture
def window(tmp_path: Path):
    from md_viewer.infrastructure.settings_store import SettingsStore
    from md_viewer.ui.main_window import MainWindow

    store = SettingsStore(tmp_path / "settings.json")
    store.save(Settings(check_updates=False))
    try:
        win = MainWindow(settings_store=store)
    except Exception as exc:  # pragma: no cover - display-specific
        pytest.skip(f"Tk is unavailable: {exc}")
    win.withdraw()
    win.update()
    yield win, store
    with contextlib.suppress(Exception):  # pragma: no cover - already destroyed
        win.destroy()


def test_opens_document_and_builds_tree_and_outline(window, docs: Path) -> None:
    win, _ = window

    assert win.open_document(docs / "index.md") is True
    win.update()

    assert win.document is not None
    assert win.document.path == (docs / "index.md").resolve()
    assert [heading.slug for heading in win.rendered.headings] == ["title", "features"]
    assert win.file_tree.exists(str((docs / "index.md").resolve()))
    assert win.outline_tree.get_children("")


def test_open_folder_shows_welcome_and_keeps_recents(window, docs: Path) -> None:
    win, _ = window
    win.open_document(docs / "index.md")
    win.update()

    win.open_folder(docs)
    win.update()

    assert win.workspace is not None
    assert win.workspace.root == docs.resolve()
    assert win.document is not None


def test_recent_menu_lists_opened_documents(window, docs: Path) -> None:
    win, _ = window

    win.open_document(docs / "index.md")
    win.update()

    assert win.recent_menu.entrycget(0, "label") == "index.md"
    assert str(win.recent_menu.entrycget(0, "state")) != "disabled"


def test_welcome_page_contains_recent_links(window, docs: Path) -> None:
    win, _ = window
    win.open_document(docs / "index.md")
    win.update()

    win.show_welcome()
    win.update()

    assert win.document is None
    assert "mdv-open:" in win.html
    assert "mdv-action:open-file" in win.html


def test_search_reports_matches(window, docs: Path) -> None:
    win, _ = window
    win.open_document(docs / "index.md")
    win.update()

    win._open_search()
    win.search_entry.insert(0, "Title")
    win._run_search()

    assert win._search_matches >= 1
    assert "1" in win.search_count.cget("text")

    win.search_entry.delete(0, "end")
    win.search_entry.insert(0, "not-present")
    win._run_search()

    assert win.search_count.cget("text") == win.t("search.no_matches")
    win._close_search()


def test_language_switch_keeps_menubar(window, docs: Path) -> None:
    win, _ = window
    menubar = win.menubar

    win._set_language("ru")
    win.update()

    assert win.menubar is menubar
    assert win.menubar.entrycget(0, "label") == "Файл"
    assert win.file_menu.entrycget(0, "label") == "Открыть файл…"
    assert win.help_menu.entrycget(0, "label") == "Проверить обновления…"

    win._set_language("en")
    win.update()
    assert win.menubar is menubar
    assert win.menubar.entrycget(0, "label") == "File"


def _wait_for_update_check(win, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and win._update_check_running:
        win.update()
        time.sleep(0.02)
    win.update()


def test_manual_update_check_reports_latest_version(window, docs: Path, monkeypatch) -> None:
    win, _ = window
    calls: list[tuple] = []
    monkeypatch.setattr(
        "md_viewer.ui.main_window.messagebox.showinfo",
        lambda *args, **kwargs: calls.append(args),
    )
    win._update_checker = lambda: None

    win.check_updates_now()
    _wait_for_update_check(win)

    assert calls


def test_manual_update_check_shows_dialog(window, docs: Path, monkeypatch) -> None:
    win, _ = window
    info = UpdateInfo("9.0.0", "https://example.com/app.deb", "https://example.com/release")
    shown: list[UpdateInfo] = []
    monkeypatch.setattr(win, "_show_update_dialog", shown.append)
    win._update_checker = lambda: info

    win.check_updates_now()
    _wait_for_update_check(win)

    assert shown == [info]


def test_manual_update_check_reports_error(window, docs: Path, monkeypatch) -> None:
    win, _ = window
    errors: list[tuple] = []
    monkeypatch.setattr(
        "md_viewer.ui.main_window.messagebox.showerror",
        lambda *args, **kwargs: errors.append(args),
    )

    def fail():
        raise OSError("offline")

    win._update_checker = fail
    win.check_updates_now()
    _wait_for_update_check(win)

    assert errors
    assert win._update_check_running is False


def test_automatic_update_check_respects_setting(window, docs: Path) -> None:
    win, _ = window
    called: list[bool] = []
    win._update_checker = lambda: called.append(True) or None

    win.settings.check_updates = False
    win._maybe_check_updates()
    assert called == []

    win.settings.check_updates = True
    win._maybe_check_updates()
    _wait_for_update_check(win)
    assert called


def test_update_dialog_download_opens_browser(window, docs: Path, monkeypatch) -> None:
    win, _ = window
    info = UpdateInfo("9.0.0", "https://example.com/app.deb", "https://example.com/release")
    opened: list[str] = []
    monkeypatch.setattr(
        "md_viewer.ui.main_window.webbrowser.open",
        lambda url: opened.append(url) or True,
    )

    win._show_update_dialog(info)
    win.update()
    assert win._update_download_button is not None

    win._update_download_button.invoke()
    win.update()

    assert opened == ["https://example.com/app.deb"]


def test_theme_zoom_and_language(window, docs: Path) -> None:
    win, _ = window
    win.open_document(docs / "index.md")
    win.update()

    win._set_theme("dark")
    assert win._theme_is_dark is True

    win._zoom(50)
    assert win.settings.zoom == 150

    win._set_language("ru")
    win.update()
    assert win.translator.language == "ru"
    assert win.notebook.tab(0, "text") == "Файлы"

    win._set_language("en")
    win._set_theme("light")
    assert win._theme_is_dark is False


def test_external_and_internal_links(window, docs: Path, monkeypatch) -> None:
    win, _ = window
    win.open_document(docs / "index.md")
    win.update()
    opened: list[str] = []
    monkeypatch.setattr("md_viewer.ui.main_window.webbrowser.open", opened.append)

    win._on_link_click("https://example.com")
    assert opened == ["https://example.com"]

    win._on_link_click((docs / "other.md").resolve().as_uri())
    win.update()
    assert win.document.path == (docs / "other.md").resolve()

    win._on_link_click("ftp://example.com/x")
    assert win.status.get() == win.t("status.link_blocked")


def test_same_document_anchor_does_not_reopen(window, docs: Path) -> None:
    win, _ = window
    win.open_document(docs / "index.md")
    win.update()
    document = win.document

    win._on_link_click((docs / "index.md").resolve().as_uri() + "#features")
    win.update()

    assert win.document is document


def test_welcome_actions_and_recent_links(window, docs: Path, monkeypatch) -> None:
    win, _ = window
    win.open_document(docs / "index.md")
    win.update()
    picked: list[bool] = []
    monkeypatch.setattr(win, "_choose_file", lambda: picked.append(True))

    win._on_link_click("mdv-action:open-file")
    assert picked == [True]

    win.show_welcome()
    win.update()
    recent = win.recents.paths[0]
    win._on_link_click("mdv-open:" + quote(str(recent), safe=""))
    win.update()
    assert win.document is not None


def test_remote_image_loads_after_action(window, docs: Path) -> None:
    win, _ = window
    win.open_document(docs / "index.md")
    win.update()

    class FakeLoader(RemoteImageLoader):
        def fetch(self, url: str) -> Path:
            return (docs / "pic.png").resolve()

    win.image_loader = FakeLoader()
    url = "https://example.com/x.png"
    win._on_link_click("mdv-image:" + quote(url, safe=""))

    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and not win._image_cache:
        win.update()
        time.sleep(0.02)
    win.update()

    assert url in win._image_cache
    assert (docs / "pic.png").resolve().as_uri() in win.html


def test_tree_selection_opens_document(window, docs: Path) -> None:
    win, _ = window
    win.open_document(docs / "index.md")
    win.update()

    win.file_tree.selection_set(str((docs / "other.md").resolve()))
    win.update()

    assert win.document.path == (docs / "other.md").resolve()


def test_read_only_document_is_not_modified(window, docs: Path) -> None:
    win, _ = window
    path = docs / "index.md"
    before = (path.read_bytes(), path.stat().st_mtime_ns)

    win.open_document(path)
    win.update()
    win._open_search()
    win.search_entry.insert(0, "Title")
    win._run_search()
    win._close_search()
    win.update()

    after = (path.read_bytes(), path.stat().st_mtime_ns)
    assert after == before


def test_close_saves_settings(tmp_path: Path, docs: Path) -> None:
    from md_viewer.infrastructure.settings_store import SettingsStore
    from md_viewer.ui.main_window import MainWindow

    store = SettingsStore(tmp_path / "settings.json")
    store.save(Settings(check_updates=False))
    win = MainWindow(initial_path=str(docs / "index.md"), settings_store=store)
    win.withdraw()
    win.update()
    win._set_theme("dark")
    win._zoom(10)
    win._on_close()

    loaded = store.load()
    assert loaded.theme == "dark"
    assert loaded.zoom == 110
    assert loaded.last_document == str((docs / "index.md").resolve())

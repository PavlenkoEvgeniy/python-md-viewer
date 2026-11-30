from __future__ import annotations

import runpy

import pytest

from md_viewer import __version__, app


def test_version_option(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        app.main(["--version"])

    assert exc_info.value.code == 0
    output = capsys.readouterr().out
    assert "markdown-viewer" in output
    assert __version__ in output


def test_main_creates_and_runs_window(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, object] = {}

    class FakeWindow:
        def __init__(self, initial_path=None):
            calls["path"] = initial_path

        def run(self) -> None:
            calls["run"] = True

    monkeypatch.setattr("md_viewer.ui.main_window.MainWindow", FakeWindow)

    app.main(["doc.md"])

    assert calls == {"path": "doc.md", "run": True}


def test_main_module_calls_app_main(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, bool] = {}
    monkeypatch.setattr("md_viewer.app.main", lambda: calls.setdefault("main", True))

    runpy.run_module("md_viewer.__main__", run_name="__main__")

    assert calls["main"] is True

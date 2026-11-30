from __future__ import annotations

import sys
import types
from types import SimpleNamespace

import pytest

from md_viewer.domain import theme


def test_resolve_explicit_themes() -> None:
    assert theme.resolve_theme("light", system_dark=True) == "light"
    assert theme.resolve_theme("dark", system_dark=False) == "dark"


def test_resolve_system_theme() -> None:
    assert theme.resolve_theme("system", system_dark=True) == "dark"
    assert theme.resolve_theme("system", system_dark=False) == "light"
    assert theme.resolve_theme("unknown", system_dark=True) == "dark"


def test_resolve_unknown_uses_system(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(theme, "system_is_dark", lambda: True)

    assert theme.resolve_theme("unknown") == "dark"


def test_palette_for() -> None:
    assert theme.palette_for("light").background == "#ffffff"
    assert theme.palette_for("dark").background == "#14161c"


def test_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MD_VIEWER_SYSTEM_THEME", "dark")
    assert theme.system_is_dark() is True
    monkeypatch.setenv("MD_VIEWER_SYSTEM_THEME", "light")
    assert theme.system_is_dark() is False


def test_gtk_theme(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MD_VIEWER_SYSTEM_THEME", raising=False)
    monkeypatch.setattr(theme.sys, "platform", "linux")
    monkeypatch.setenv("GTK_THEME", "Adwaita:dark")
    assert theme.system_is_dark() is True
    monkeypatch.setenv("GTK_THEME", "Adwaita")
    assert theme.system_is_dark() is False


def test_macos_dark(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MD_VIEWER_SYSTEM_THEME", raising=False)
    monkeypatch.setattr(theme.sys, "platform", "darwin")
    monkeypatch.setattr(
        theme.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="Dark\n"),
    )
    assert theme.system_is_dark() is True


def test_macos_not_dark(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MD_VIEWER_SYSTEM_THEME", raising=False)
    monkeypatch.setattr(theme.sys, "platform", "darwin")
    monkeypatch.setattr(
        theme.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout=""),
    )
    assert theme.system_is_dark() is False


def test_macos_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MD_VIEWER_SYSTEM_THEME", raising=False)
    monkeypatch.setattr(theme.sys, "platform", "darwin")

    def fail(*args, **kwargs):
        raise OSError("no defaults")

    monkeypatch.setattr(theme.subprocess, "run", fail)
    assert theme.system_is_dark() is False


class _FakeKey:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _fake_winreg(value: int) -> types.SimpleNamespace:
    return types.SimpleNamespace(
        HKEY_CURRENT_USER=object(),
        OpenKey=lambda *args: _FakeKey(),
        QueryValueEx=lambda key, name: (value, 1),
    )


def test_windows_dark(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MD_VIEWER_SYSTEM_THEME", raising=False)
    monkeypatch.setattr(theme.sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "winreg", _fake_winreg(0))
    assert theme.system_is_dark() is True


def test_windows_light(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MD_VIEWER_SYSTEM_THEME", raising=False)
    monkeypatch.setattr(theme.sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "winreg", _fake_winreg(1))
    assert theme.system_is_dark() is False


def test_windows_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MD_VIEWER_SYSTEM_THEME", raising=False)
    monkeypatch.setattr(theme.sys, "platform", "win32")

    def fail(*args):
        raise OSError("no registry")

    monkeypatch.setitem(
        sys.modules,
        "winreg",
        types.SimpleNamespace(HKEY_CURRENT_USER=object(), OpenKey=fail),
    )
    assert theme.system_is_dark() is False


def test_document_css_uses_theme_and_zoom() -> None:
    light = theme.document_css("light", 100)
    dark = theme.document_css("dark", 200)

    assert "font-size: 16.00px" in light
    assert "font-size: 32.00px" in dark
    assert "#ffffff" in light
    assert "#14161c" in dark
    assert ".mdv-code" in light
    assert ".footnotes" in light


def test_pygments_css_has_highlight_selectors() -> None:
    css = theme.pygments_css("friendly")

    assert ".mdv-code" in css

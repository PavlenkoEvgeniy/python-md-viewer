from __future__ import annotations

from pathlib import Path

from md_viewer.infrastructure.paths import config_dir, settings_path


def test_linux_honours_xdg() -> None:
    result = config_dir({"XDG_CONFIG_HOME": "/tmp/config"}, "linux")

    assert result == Path("/tmp/config/markdown-viewer")


def test_linux_defaults_to_home_config() -> None:
    result = config_dir({}, "linux")

    assert result == Path.home() / ".config" / "markdown-viewer"


def test_macos() -> None:
    result = config_dir({}, "darwin")

    assert result == Path.home() / "Library" / "Application Support" / "markdown-viewer"


def test_windows_honours_appdata() -> None:
    result = config_dir({"APPDATA": r"C:\Users\me\AppData\Roaming"}, "win32")

    assert result == Path(r"C:\Users\me\AppData\Roaming") / "markdown-viewer"


def test_windows_defaults_without_appdata() -> None:
    result = config_dir({}, "win32")

    assert result == Path.home() / "AppData" / "Roaming" / "markdown-viewer"


def test_settings_path() -> None:
    result = settings_path({"XDG_CONFIG_HOME": "/tmp/config"}, "linux")

    assert result == Path("/tmp/config/markdown-viewer/settings.json")

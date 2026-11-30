from __future__ import annotations

import os
from pathlib import Path

import pytest

from md_viewer.domain.settings import Settings
from md_viewer.infrastructure import settings_store
from md_viewer.infrastructure.settings_store import SettingsError, SettingsStore


def test_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    settings = Settings(theme="dark", zoom=150, language="ru")

    store.save(settings)

    assert store.load() == settings
    assert not (tmp_path / ".settings.json.tmp").exists()


def test_corrupt_json_returns_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{not json", encoding="utf-8")

    assert SettingsStore(path).load() == Settings()


def test_non_dict_json_returns_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("[]", encoding="utf-8")

    assert SettingsStore(path).load() == Settings()


def test_invalid_utf8_returns_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_bytes(b"\xff\xfe")

    assert SettingsStore(path).load() == Settings()


def test_missing_file_returns_defaults(tmp_path: Path) -> None:
    assert SettingsStore(tmp_path / "missing.json").load() == Settings()


def test_directory_instead_of_file_returns_defaults(tmp_path: Path) -> None:
    assert SettingsStore(tmp_path).load() == Settings()


def test_creates_parent_directory(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b" / "settings.json"

    SettingsStore(path).save(Settings())

    assert path.is_file()


def test_write_failure_preserves_previous_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    store.save(Settings(theme="dark"))
    original = path.read_text(encoding="utf-8")

    def fail(source, destination):
        raise OSError("disk full")

    monkeypatch.setattr(settings_store.os, "replace", fail)

    with pytest.raises(SettingsError):
        store.save(Settings(theme="light"))

    assert path.read_text(encoding="utf-8") == original
    assert not (tmp_path / ".settings.json.tmp").exists()


def test_write_failure_can_ignore_unlink_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "settings.json"
    store = SettingsStore(path)

    monkeypatch.setattr(
        settings_store.os, "replace", lambda *args: (_ for _ in ()).throw(OSError("x"))
    )
    monkeypatch.setattr(os, "unlink", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("y")))

    with pytest.raises(SettingsError):
        store.save(Settings())

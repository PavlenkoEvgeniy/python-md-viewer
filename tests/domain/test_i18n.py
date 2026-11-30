from __future__ import annotations

from types import SimpleNamespace

import pytest

from md_viewer.domain import i18n
from md_viewer.domain.i18n import (
    SUPPORTED_LANGUAGES,
    Translator,
    detect_language,
    load_catalog,
)


@pytest.mark.parametrize(
    ("environ", "expected"),
    [
        ({"LC_ALL": "ru_RU.UTF-8"}, "ru"),
        ({"LC_ALL": "", "LC_MESSAGES": "ru_RU.UTF-8"}, "ru"),
        ({"LANG": "de_DE.UTF-8"}, "en"),
        ({}, "en"),
        ({"LC_ALL": "C"}, "en"),
    ],
)
def test_detect_language(environ: dict[str, str], expected: str) -> None:
    assert detect_language(environ) == expected


def test_translator_uses_selected_language() -> None:
    translator = Translator(
        "ru",
        catalogs={"en": {"hello": "Hello"}, "ru": {"hello": "Привет"}},
    )

    assert translator.t("hello") == "Привет"


def test_translator_falls_back_to_english() -> None:
    translator = Translator(
        "ru",
        catalogs={"en": {"hello": "Hello"}, "ru": {}},
    )

    assert translator.t("hello") == "Hello"


def test_translator_returns_key_when_missing_everywhere() -> None:
    translator = Translator("en", catalogs={"en": {}})

    assert translator.t("missing.key") == "missing.key"


def test_translator_formats_values() -> None:
    translator = Translator("en", catalogs={"en": {"greeting": "Hello, {name}!"}})

    assert translator.t("greeting", name="Ada") == "Hello, Ada!"


def test_translator_keeps_template_when_format_fails() -> None:
    translator = Translator("en", catalogs={"en": {"broken": "Hello, {name}!"}})

    assert translator.t("broken") == "Hello, {name}!"


def test_set_language_ignores_unknown() -> None:
    translator = Translator("en", catalogs={"en": {"a": "A"}, "ru": {"a": "Б"}})

    translator.set_language("de")
    assert translator.language == "en"

    translator.set_language("ru")
    assert translator.language == "ru"


def test_real_catalogs_have_same_keys_and_no_empty_values() -> None:
    catalogs = {language: load_catalog(language) for language in SUPPORTED_LANGUAGES}

    keys = set(catalogs["en"])
    assert keys == set(catalogs["ru"])
    for catalog in catalogs.values():
        assert all(value.strip() for value in catalog.values())
        assert all(key.strip() for key in catalog)


def test_translator_defaults_to_detected_language(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LC_ALL", "ru_RU.UTF-8")

    translator = Translator()

    assert translator.language == "ru"
    assert translator.t("menu.file") == "Файл"


def test_translator_handles_index_error() -> None:
    translator = Translator("en", catalogs={"en": {"broken": "{0}"}})

    assert translator.t("broken", name="Ada") == "{0}"


def test_load_catalog_rejects_non_dict(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResource:
        def read_text(self, encoding: str) -> str:
            return "[]"

    class FakeFiles:
        def joinpath(self, *parts: str) -> FakeResource:
            return FakeResource()

    monkeypatch.setattr(i18n, "resources", SimpleNamespace(files=lambda package: FakeFiles()))

    with pytest.raises(ValueError):
        load_catalog("en")

"""Interface language selection and translation catalogs."""

from __future__ import annotations

import os
from collections.abc import Mapping
from importlib import resources
from typing import Any

DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES = ("en", "ru")
_LOCALE_VARIABLES = ("LC_ALL", "LC_MESSAGES", "LANG")


def detect_language(environ: Mapping[str, str] | None = None) -> str:
    environment = os.environ if environ is None else environ
    for name in _LOCALE_VARIABLES:
        value = environment.get(name, "")
        if not value:
            continue
        return "ru" if value.lower().startswith("ru") else DEFAULT_LANGUAGE
    return DEFAULT_LANGUAGE


def load_catalog(language: str) -> dict[str, str]:
    resource = resources.files("md_viewer").joinpath("locales", f"{language}.json")
    import json

    data = json.loads(resource.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid translation catalog for {language}")
    return {str(key): str(value) for key, value in data.items()}


class Translator:
    def __init__(
        self,
        language: str | None = None,
        catalogs: Mapping[str, dict[str, str]] | None = None,
    ):
        if catalogs is None:
            catalogs = {code: load_catalog(code) for code in SUPPORTED_LANGUAGES}
        self._catalogs = {code: dict(catalog) for code, catalog in catalogs.items()}
        self.language = language if language in self._catalogs else detect_language()

    def set_language(self, language: str) -> None:
        if language in self._catalogs:
            self.language = language

    def t(self, key: str, **values: Any) -> str:
        catalog = self._catalogs.get(self.language, {})
        fallback = self._catalogs.get(DEFAULT_LANGUAGE, {})
        template = catalog.get(key) or fallback.get(key) or key
        if not values:
            return template
        try:
            return template.format(**values)
        except (KeyError, IndexError):
            return template

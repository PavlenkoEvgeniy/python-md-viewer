from __future__ import annotations

from pathlib import Path

import pytest

from md_viewer.domain.document import Document, DocumentError


def test_loads_utf8_document(tmp_path: Path) -> None:
    path = tmp_path / "doc.md"
    path.write_text("# Привет\n", encoding="utf-8", newline="\n")

    document = Document.load(path)

    assert document.path == path
    assert document.text == "# Привет\n"
    assert document.had_decoding_errors is False
    assert document.title == "doc.md"


def test_loads_empty_document(tmp_path: Path) -> None:
    path = tmp_path / "empty.md"
    path.write_bytes(b"")

    document = Document.load(path)

    assert document.text == ""
    assert document.had_decoding_errors is False


def test_replaces_invalid_utf8(tmp_path: Path) -> None:
    path = tmp_path / "bad.md"
    path.write_bytes(b"ok \xff bad")

    document = Document.load(path)

    assert document.had_decoding_errors is True
    assert "�" in document.text


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(DocumentError):
        Document.load(tmp_path / "missing.md")

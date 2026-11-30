from __future__ import annotations

from pathlib import Path

import pytest

from md_viewer.domain.links import (
    LinkKind,
    classify_link,
    is_markdown_path,
    is_within,
)


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    root = tmp_path / "docs"
    root.mkdir()
    (root / "other.md").write_text("# Other\n", encoding="utf-8")
    (root / "nested").mkdir()
    (root / "nested" / "deep.markdown").write_text("# Deep\n", encoding="utf-8")
    return root


@pytest.fixture
def document(folder: Path) -> Path:
    path = folder / "index.md"
    path.write_text("# Index\n", encoding="utf-8")
    return path


def test_empty_href_is_unsafe(document: Path, folder: Path) -> None:
    assert classify_link("  ", document, folder).kind is LinkKind.UNSAFE


@pytest.mark.parametrize("href", ["https://example.com", "http://x.y/a", "mailto:a@b.c"])
def test_external_links(href: str, document: Path, folder: Path) -> None:
    assert classify_link(href, document, folder).kind is LinkKind.EXTERNAL


def test_protocol_relative_is_external(document: Path, folder: Path) -> None:
    assert classify_link("//example.com/a", document, folder).kind is LinkKind.EXTERNAL


def test_anchor(document: Path, folder: Path) -> None:
    target = classify_link("#hello-world", document, folder)
    assert target.kind is LinkKind.ANCHOR
    assert target.anchor == "hello-world"


def test_internal_markdown_document(document: Path, folder: Path) -> None:
    target = classify_link("other.md", document, folder)
    assert target.kind is LinkKind.INTERNAL_DOCUMENT
    assert target.path == (folder / "other.md").resolve()


def test_internal_markdown_with_anchor(document: Path, folder: Path) -> None:
    target = classify_link("nested/deep.markdown#part", document, folder)
    assert target.kind is LinkKind.INTERNAL_DOCUMENT
    assert target.path == (folder / "nested" / "deep.markdown").resolve()
    assert target.anchor == "part"


def test_markdown_outside_root_is_other_local(document: Path, folder: Path) -> None:
    target = classify_link("../outside.md", document, folder)
    assert target.kind is LinkKind.OTHER_LOCAL
    assert target.path == (folder.parent / "outside.md").resolve()


def test_non_markdown_is_other_local(document: Path, folder: Path) -> None:
    assert classify_link("image.png", document, folder).kind is LinkKind.OTHER_LOCAL


def test_file_url(document: Path, folder: Path) -> None:
    target = classify_link((folder / "other.md").as_uri(), document, folder)
    assert target.kind is LinkKind.INTERNAL_DOCUMENT


@pytest.mark.parametrize("href", ["javascript:alert(1)", "data:text/html,x", "vbscript:x"])
def test_unsafe_schemes(href: str, document: Path, folder: Path) -> None:
    assert classify_link(href, document, folder).kind is LinkKind.UNSAFE


def test_unknown_scheme_is_unsafe(document: Path, folder: Path) -> None:
    assert classify_link("ftp://example.com/x", document, folder).kind is LinkKind.UNSAFE


def test_markdown_extension_check() -> None:
    assert is_markdown_path(Path("a.MD"))
    assert is_markdown_path(Path("a.markdown"))
    assert is_markdown_path(Path("a.mdown"))
    assert not is_markdown_path(Path("a.txt"))


def test_absolute_local_path(document: Path, folder: Path) -> None:
    target = classify_link("/tmp/absolute.md", document, folder)

    assert target.kind is LinkKind.OTHER_LOCAL
    assert target.path == Path("/tmp/absolute.md").resolve()


def test_windows_drive_path(document: Path, folder: Path) -> None:
    target = classify_link("C:\\docs\\a.md", document, folder)

    assert target.kind is LinkKind.OTHER_LOCAL


def test_resolve_error_is_unsafe(
    document: Path, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(self):
        raise OSError("cannot resolve")

    monkeypatch.setattr(Path, "resolve", fail)

    assert classify_link("a.md", document, folder).kind is LinkKind.UNSAFE


def test_is_within(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    inside = root / "a" / "b.md"
    inside.parent.mkdir()
    inside.write_text("x", encoding="utf-8")
    assert is_within(inside, root)
    assert not is_within(tmp_path / "other.md", root)

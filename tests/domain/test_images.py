from __future__ import annotations

from pathlib import Path

import pytest

from md_viewer.domain.images import ImageKind, classify_image


@pytest.fixture
def document(tmp_path: Path) -> Path:
    path = tmp_path / "doc.md"
    path.write_text("# Doc\n", encoding="utf-8")
    return path


def test_existing_local_image(document: Path) -> None:
    image = document.parent / "pic.png"
    image.write_bytes(b"png")

    target = classify_image("pic.png", document)

    assert target.kind is ImageKind.LOCAL
    assert target.path == image.resolve()
    assert target.url == image.resolve().as_uri()


def test_missing_local_image(document: Path) -> None:
    target = classify_image("missing.png", document)

    assert target.kind is ImageKind.MISSING
    assert target.path == (document.parent / "missing.png").resolve()


@pytest.mark.parametrize("src", ["https://example.com/a.png", "http://example.com/a.png"])
def test_remote_image(src: str, document: Path) -> None:
    target = classify_image(src, document)

    assert target.kind is ImageKind.REMOTE
    assert target.url == src


def test_protocol_relative_remote(document: Path) -> None:
    target = classify_image("//example.com/a.png", document)

    assert target.kind is ImageKind.REMOTE
    assert target.url == "https://example.com/a.png"


@pytest.mark.parametrize("src", ["data:image/png;base64,AAA", "javascript:alert(1)"])
def test_unsafe_image(src: str, document: Path) -> None:
    assert classify_image(src, document).kind is ImageKind.UNSAFE


def test_empty_image_is_missing(document: Path) -> None:
    assert classify_image(" ", document).kind is ImageKind.MISSING


def test_windows_drive_image(document: Path) -> None:
    target = classify_image("C:\\pics\\a.png", document)

    assert target.kind is ImageKind.MISSING


def test_resolve_error_is_missing(document: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(self):
        raise OSError("cannot resolve")

    monkeypatch.setattr(Path, "resolve", fail)

    assert classify_image("a.png", document).kind is ImageKind.MISSING


def test_file_url_image(document: Path) -> None:
    image = document.parent / "pic.png"
    image.write_bytes(b"png")

    target = classify_image(image.as_uri(), document)

    assert target.kind is ImageKind.LOCAL
    assert target.path == image.resolve()

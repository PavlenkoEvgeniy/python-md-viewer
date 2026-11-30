from __future__ import annotations

from pathlib import Path

import pytest

from md_viewer.infrastructure import image_loader
from md_viewer.infrastructure.image_loader import RemoteImageError, RemoteImageLoader


class FakeResponse:
    def __init__(self, payload: bytes, content_type: str = "image/png"):
        self.payload = payload
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size: int = -1) -> bytes:
        return self.payload


def opener_for(payload: bytes, content_type: str = "image/png"):
    def opener(request, timeout=None):
        return FakeResponse(payload, content_type)

    return opener


@pytest.fixture(autouse=True)
def use_tmp_uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(image_loader.tempfile, "gettempdir", lambda: str(tmp_path))


def test_fetch_writes_image() -> None:
    path = RemoteImageLoader(opener=opener_for(b"png")).fetch("https://example.com/a.png")

    assert path.is_file()
    assert path.read_bytes() == b"png"
    assert path.suffix == ".png"


def test_fetch_uses_extension_from_content_type() -> None:
    path = RemoteImageLoader(opener=opener_for(b"jpg", "image/jpeg")).fetch("https://example.com/a")

    assert path.suffix == ".jpg"


def test_fetch_unknown_content_type_uses_img_extension() -> None:
    path = RemoteImageLoader(opener=opener_for(b"x", "image/unknown")).fetch(
        "https://example.com/a"
    )

    assert path.suffix == ".img"


def test_rejects_non_image_response() -> None:
    loader = RemoteImageLoader(opener=opener_for(b"html", "text/html"))

    with pytest.raises(RemoteImageError):
        loader.fetch("https://example.com/a")


def test_rejects_too_large_image() -> None:
    loader = RemoteImageLoader(max_bytes=3, opener=opener_for(b"12345"))

    with pytest.raises(RemoteImageError):
        loader.fetch("https://example.com/a")


def test_rejects_non_http_url() -> None:
    with pytest.raises(RemoteImageError):
        RemoteImageLoader().fetch("file:///etc/passwd")


def test_wraps_download_error() -> None:
    def fail(request, timeout=None):
        raise OSError("network")

    with pytest.raises(RemoteImageError):
        RemoteImageLoader(opener=fail).fetch("https://example.com/a")


def test_wraps_store_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args):
        raise OSError("disk")

    monkeypatch.setattr(image_loader.os, "replace", fail)

    with pytest.raises(RemoteImageError):
        RemoteImageLoader(opener=opener_for(b"png")).fetch("https://example.com/a")


def test_store_error_ignores_unlink_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        image_loader.os,
        "replace",
        lambda *args: (_ for _ in ()).throw(OSError("disk")),
    )
    original = Path.unlink

    def unlink(self, missing_ok: bool = False):
        if self.name.endswith(".tmp"):
            raise OSError("cannot remove")
        return original(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink)

    with pytest.raises(RemoteImageError):
        RemoteImageLoader(opener=opener_for(b"png")).fetch("https://example.com/a")

"""Downloading remote images only after an explicit user action."""

from __future__ import annotations

import contextlib
import hashlib
import os
import tempfile
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

MAX_IMAGE_BYTES = 5_000_000
DEFAULT_TIMEOUT = 10
_USER_AGENT = "MarkdownViewer/0.1"


class RemoteImageError(Exception):
    """Raised when a remote image cannot be downloaded."""


def _extension_for(content_type: str) -> str:
    mapping = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/gif": ".gif",
        "image/webp": ".webp",
        "image/svg+xml": ".svg",
        "image/bmp": ".bmp",
    }
    return mapping.get(content_type.split(";", 1)[0].strip().lower(), ".img")


class RemoteImageLoader:
    def __init__(
        self,
        timeout: int = DEFAULT_TIMEOUT,
        max_bytes: int = MAX_IMAGE_BYTES,
        opener=urlopen,
    ):
        self.timeout = timeout
        self.max_bytes = max_bytes
        self._opener = opener

    def fetch(self, url: str) -> Path:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            raise RemoteImageError("Only http(s) images can be loaded")

        request = Request(url, headers={"User-Agent": _USER_AGENT})
        try:
            with self._opener(request, timeout=self.timeout) as response:
                content_type = response.headers.get("Content-Type", "")
                if not content_type.lower().startswith("image/"):
                    raise RemoteImageError("The response is not an image")
                payload = response.read(self.max_bytes + 1)
        except (URLError, OSError, ValueError) as exc:
            raise RemoteImageError(f"Cannot download {url}: {exc}") from exc

        if len(payload) > self.max_bytes:
            raise RemoteImageError("The image is too large")

        destination = Path(tempfile.gettempdir()) / "md_viewer_images"
        destination.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:20]
        target = destination / f"{digest}{_extension_for(content_type)}"
        temporary = target.with_name(f".{target.name}.tmp")
        try:
            temporary.write_bytes(payload)
            os.replace(temporary, target)
        except OSError as exc:
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)
            raise RemoteImageError(f"Cannot store the image: {exc}") from exc
        return target

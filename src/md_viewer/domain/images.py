"""Classification of images found in a Markdown document."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

_WINDOWS_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")


class ImageKind(StrEnum):
    LOCAL = "local"
    REMOTE = "remote"
    MISSING = "missing"
    UNSAFE = "unsafe"


@dataclass(frozen=True)
class ImageTarget:
    src: str
    kind: ImageKind
    path: Path | None = None
    url: str | None = None


def _local_path(src: str, document_path: Path) -> Path | None:
    if _WINDOWS_DRIVE.match(src) or src.startswith("/"):
        candidate = Path(src)
    else:
        candidate = document_path.parent / src
    try:
        return candidate.resolve()
    except OSError:
        return None


def classify_image(src: str, document_path: Path) -> ImageTarget:
    raw = src.strip()
    if not raw:
        return ImageTarget(src, ImageKind.MISSING)

    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()

    if scheme in {"http", "https"}:
        return ImageTarget(src, ImageKind.REMOTE, url=raw)
    if scheme and scheme != "file" and not _WINDOWS_DRIVE.match(raw):
        return ImageTarget(src, ImageKind.UNSAFE)
    if parsed.netloc and not scheme:
        return ImageTarget(src, ImageKind.REMOTE, url=f"https:{raw}")

    if scheme == "file":
        local = Path(url2pathname(parsed.path))
    else:
        local = _local_path(unquote(raw), document_path)

    if local is None or not local.is_file():
        return ImageTarget(src, ImageKind.MISSING, path=local)
    return ImageTarget(src, ImageKind.LOCAL, path=local, url=local.as_uri())

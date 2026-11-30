"""Classification of links found in a Markdown document."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

MARKDOWN_EXTENSIONS = frozenset({".md", ".markdown", ".mdown"})
_WINDOWS_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")
_SAFE_EXTERNAL_SCHEMES = frozenset({"http", "https", "mailto"})


class LinkKind(StrEnum):
    EXTERNAL = "external"
    INTERNAL_DOCUMENT = "internal-document"
    ANCHOR = "anchor"
    OTHER_LOCAL = "other-local"
    UNSAFE = "unsafe"


@dataclass(frozen=True)
class LinkTarget:
    href: str
    kind: LinkKind
    path: Path | None = None
    anchor: str | None = None


def is_markdown_path(path: Path) -> bool:
    return path.suffix.lower() in MARKDOWN_EXTENSIONS


def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    return True


def _local_path(href: str, document_path: Path) -> Path | None:
    if _WINDOWS_DRIVE.match(href) or href.startswith("/"):
        candidate = Path(href)
    else:
        candidate = document_path.parent / href
    try:
        return candidate.resolve()
    except OSError:
        return None


def classify_link(href: str, document_path: Path, folder_root: Path) -> LinkTarget:
    raw = href.strip()
    if not raw:
        return LinkTarget(href, LinkKind.UNSAFE)

    if raw.startswith("#"):
        return LinkTarget(href, LinkKind.ANCHOR, anchor=unquote(raw[1:]))

    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()

    if scheme in _SAFE_EXTERNAL_SCHEMES:
        return LinkTarget(href, LinkKind.EXTERNAL)
    if scheme in {"javascript", "data", "vbscript"}:
        return LinkTarget(href, LinkKind.UNSAFE)
    if scheme and scheme != "file" and not _WINDOWS_DRIVE.match(raw):
        return LinkTarget(href, LinkKind.UNSAFE)
    if parsed.netloc and not scheme:
        return LinkTarget(href, LinkKind.EXTERNAL)

    if _WINDOWS_DRIVE.match(raw):
        local = _local_path(raw, document_path)
    elif scheme == "file":
        local = Path(url2pathname(parsed.path))
    else:
        local = _local_path(unquote(parsed.path or raw.split("#", 1)[0]), document_path)

    if local is None:
        return LinkTarget(href, LinkKind.UNSAFE)

    anchor = unquote(parsed.fragment) if parsed.fragment else None
    if is_markdown_path(local) and is_within(local, folder_root):
        return LinkTarget(href, LinkKind.INTERNAL_DOCUMENT, path=local, anchor=anchor)
    return LinkTarget(href, LinkKind.OTHER_LOCAL, path=local, anchor=anchor)

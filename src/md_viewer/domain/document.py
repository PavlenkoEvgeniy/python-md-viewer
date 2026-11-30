"""Reading a Markdown document from disk."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class DocumentError(Exception):
    """Raised when a document cannot be read."""


@dataclass(frozen=True)
class Document:
    """A Markdown source opened for reading only."""

    path: Path
    text: str
    had_decoding_errors: bool = False

    @property
    def title(self) -> str:
        return self.path.name

    @classmethod
    def load(cls, path: str | Path) -> Document:
        source = Path(path)
        try:
            raw = source.read_bytes()
        except OSError as exc:
            raise DocumentError(f"Cannot read {source}: {exc}") from exc

        try:
            text = raw.decode("utf-8")
            had_errors = False
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="replace")
            had_errors = True
        return cls(path=source, text=text, had_decoding_errors=had_errors)

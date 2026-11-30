"""Folder tree scanning and Folder root resolution."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from md_viewer.domain.links import MARKDOWN_EXTENSIONS, is_within

DEFAULT_IGNORED_DIRS = frozenset({".git", "node_modules", "build", "dist", ".venv", "__pycache__"})


@dataclass(frozen=True)
class TreeEntry:
    path: Path
    name: str
    is_dir: bool


def folder_root_for(path: str | Path) -> Path:
    source = Path(path)
    return source.parent if source.is_file() else source


class Workspace:
    def __init__(self, root: str | Path, ignored: set[str] | frozenset[str] | None = None):
        self.root = Path(root).resolve()
        self.ignored = {name.lower() for name in (ignored or DEFAULT_IGNORED_DIRS)}

    @classmethod
    def for_document(cls, path: str | Path) -> Workspace:
        return cls(folder_root_for(path))

    def is_markdown(self, path: str | Path) -> bool:
        return Path(path).suffix.lower() in MARKDOWN_EXTENSIONS

    def children(self, folder: str | Path | None = None) -> list[TreeEntry]:
        current = self.root if folder is None else Path(folder)
        if not is_within(current, self.root):
            return []
        try:
            entries = list(current.iterdir())
        except OSError:
            return []

        result: list[TreeEntry] = []
        for entry in entries:
            name = entry.name
            if name.startswith("."):
                continue
            try:
                is_dir = entry.is_dir()
            except OSError:
                continue
            if is_dir:
                if name.lower() in self.ignored:
                    continue
                result.append(TreeEntry(path=entry, name=name, is_dir=True))
            elif entry.suffix.lower() in MARKDOWN_EXTENSIONS:
                result.append(TreeEntry(path=entry, name=name, is_dir=False))

        result.sort(key=lambda item: (not item.is_dir, item.name.casefold()))
        return result

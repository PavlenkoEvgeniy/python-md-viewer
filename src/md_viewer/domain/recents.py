"""Recently opened documents."""

from __future__ import annotations

from pathlib import Path

RECENTS_LIMIT = 20


class RecentDocuments:
    def __init__(self, paths: list[str] | tuple[str, ...] = (), limit: int = RECENTS_LIMIT):
        self.limit = limit
        self._paths: list[str] = []
        for path in paths:
            self.add(path)

    def add(self, path: str | Path) -> None:
        resolved = str(Path(path).resolve())
        self._paths = [item for item in self._paths if item != resolved]
        self._paths.insert(0, resolved)
        del self._paths[self.limit :]

    def remove(self, path: str | Path) -> None:
        resolved = str(Path(path).resolve())
        self._paths = [item for item in self._paths if item != resolved]

    def prune(self) -> list[Path]:
        missing = [Path(item) for item in self._paths if not Path(item).is_file()]
        self._paths = [item for item in self._paths if Path(item).is_file()]
        return missing

    @property
    def paths(self) -> tuple[Path, ...]:
        return tuple(Path(item) for item in self._paths)

    def as_strings(self) -> list[str]:
        return list(self._paths)

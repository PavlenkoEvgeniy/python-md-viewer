"""Text search inside a document."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SearchMatch:
    start: int
    end: int


def find_matches(text: str, query: str) -> list[SearchMatch]:
    if not query:
        return []
    pattern = re.compile(re.escape(query), re.IGNORECASE)
    return [SearchMatch(match.start(), match.end()) for match in pattern.finditer(text)]


def next_index(current: int, count: int, backwards: bool = False) -> int:
    if count <= 0:
        return -1
    if current < 0:
        return count - 1 if backwards else 0
    step = -1 if backwards else 1
    return (current + step) % count

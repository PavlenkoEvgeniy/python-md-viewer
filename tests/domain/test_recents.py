from __future__ import annotations

from pathlib import Path

from md_viewer.domain.recents import RecentDocuments


def test_order_and_deduplication(tmp_path: Path) -> None:
    first = tmp_path / "a.md"
    second = tmp_path / "b.md"
    recents = RecentDocuments()

    recents.add(first)
    recents.add(second)
    recents.add(first)

    assert recents.paths == (first.resolve(), second.resolve())


def test_limit(tmp_path: Path) -> None:
    recents = RecentDocuments(limit=2)

    for index in range(3):
        recents.add(tmp_path / f"{index}.md")

    assert [item.name for item in recents.paths] == ["2.md", "1.md"]


def test_remove(tmp_path: Path) -> None:
    path = tmp_path / "a.md"
    recents = RecentDocuments([str(path)])

    recents.remove(path)

    assert recents.paths == ()


def test_prune_missing(tmp_path: Path) -> None:
    existing = tmp_path / "existing.md"
    existing.write_text("# Existing\n", encoding="utf-8")
    missing = tmp_path / "missing.md"
    recents = RecentDocuments([str(existing), str(missing)])

    removed = recents.prune()

    assert removed == [missing.resolve()]
    assert recents.paths == (existing.resolve(),)


def test_as_strings(tmp_path: Path) -> None:
    path = tmp_path / "a.md"
    recents = RecentDocuments([str(path)])

    assert recents.as_strings() == [str(path.resolve())]

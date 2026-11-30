from __future__ import annotations

from pathlib import Path

import pytest

from md_viewer.domain.workspace import Workspace, folder_root_for


def build_tree(root: Path) -> None:
    (root / "a.md").write_text("# A\n", encoding="utf-8")
    (root / "b.txt").write_text("b", encoding="utf-8")
    (root / ".hidden.md").write_text("# Hidden\n", encoding="utf-8")
    (root / "sub").mkdir()
    (root / "sub" / "c.markdown").write_text("# C\n", encoding="utf-8")
    (root / "empty").mkdir()
    for ignored in (".git", "node_modules", "build", "dist", ".venv", "__pycache__"):
        folder = root / ignored
        folder.mkdir()
        (folder / "x.md").write_text("# X\n", encoding="utf-8")


def test_children_filters_and_sorts(tmp_path: Path) -> None:
    build_tree(tmp_path)

    entries = Workspace(tmp_path).children()

    assert [entry.name for entry in entries] == ["empty", "sub", "a.md"]
    assert entries[0].is_dir is True
    assert entries[-1].is_dir is False


def test_children_of_subfolder(tmp_path: Path) -> None:
    build_tree(tmp_path)

    entries = Workspace(tmp_path).children(tmp_path / "sub")

    assert [entry.name for entry in entries] == ["c.markdown"]


def test_children_outside_root_are_empty(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()

    assert Workspace(root).children(outside) == []


def test_children_of_missing_folder_are_empty(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path)

    assert workspace.children(tmp_path / "missing") == []


def test_for_document_uses_parent(tmp_path: Path) -> None:
    path = tmp_path / "doc.md"
    path.write_text("# Doc\n", encoding="utf-8")

    workspace = Workspace.for_document(path)

    assert workspace.root == tmp_path.resolve()


def test_folder_root_for_file_and_folder(tmp_path: Path) -> None:
    path = tmp_path / "doc.md"
    path.write_text("# Doc\n", encoding="utf-8")

    assert folder_root_for(path) == tmp_path
    assert folder_root_for(tmp_path) == tmp_path


def test_is_markdown(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path)

    assert workspace.is_markdown("a.md")
    assert workspace.is_markdown("a.MARKDOWN")
    assert workspace.is_markdown("a.mdown")
    assert not workspace.is_markdown("a.txt")


def test_is_dir_error_is_skipped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "good.md").write_text("# Good\n", encoding="utf-8")
    (tmp_path / "bad").mkdir()
    original = Path.is_dir

    def is_dir(self):
        if self.name == "bad":
            raise OSError("cannot stat")
        return original(self)

    monkeypatch.setattr(Path, "is_dir", is_dir)

    entries = Workspace(tmp_path).children()

    assert [entry.name for entry in entries] == ["good.md"]


def test_custom_ignored_dirs(tmp_path: Path) -> None:
    (tmp_path / "keep").mkdir()
    (tmp_path / "keep" / "a.md").write_text("# A\n", encoding="utf-8")

    entries = Workspace(tmp_path, ignored={"keep"}).children()

    assert entries == []

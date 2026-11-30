"""Application bootstrap and command-line entry point."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from md_viewer import __version__

PROGRAM = "markdown-viewer"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROGRAM,
        description="Read-only Markdown viewer with a file tree and outline.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "path",
        nargs="?",
        help="Markdown file or folder to open",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)

    from md_viewer.ui.main_window import MainWindow

    window = MainWindow(initial_path=args.path)
    window.run()

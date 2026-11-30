"""Generate README screenshots from the real Tkinter window (Linux/X11).

Run from the project root::

    python tools/screenshot.py
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"


def build_demo(folder: Path) -> Path:
    guides = folder / "guides"
    pictures = folder / "pictures"
    guides.mkdir(parents=True)
    pictures.mkdir(parents=True)

    picture = pictures / "banner.png"
    image = Image.new("RGB", (760, 220), "#eef2ff")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((18, 18, 742, 202), radius=20, fill="#4f46e5")
    draw.text((56, 88), "READ-ONLY MARKDOWN VIEWER", fill="white")
    image.save(picture)

    (folder / "index.md").write_text(
        """# Markdown Viewer

A small **read-only** reader for Markdown documentation. It opens a folder,
shows the file tree and the outline, and never writes to the source files.

## What you get

- CommonMark and GFM: tables, task lists, strikethrough, footnotes
- Fenced code with syntax highlighting
- Local images; remote images only after an explicit click
- Light and dark themes, zoom from 50% to 300%
- Russian and English interface

| Capability | Behaviour |
|---|---|
| Editing | never |
| Folder tree | lazy and filtered |
| Links | `.md` in the app, websites in the browser |

```python
def render(document: Document) -> str:
    return MarkdownRenderer().render(document).html
```

[Open another document](guides/install.md) ·
[Project website](https://example.com)

![Banner](pictures/banner.png)
""",
        encoding="utf-8",
    )
    (folder / "guides" / "install.md").write_text(
        "# Install\n\nUse the `.deb`, `.rpm`, `setup.exe` or `.dmg` package.\n",
        encoding="utf-8",
    )
    (folder / "guides" / "shortcuts.md").write_text(
        "# Shortcuts\n\n- `Ctrl+O` — open a file\n- `Ctrl+F` — find in the document\n",
        encoding="utf-8",
    )
    (folder / "notes.markdown").write_text("# Notes\n\nA scratch document.\n", encoding="utf-8")
    return folder / "index.md"


def capture(window, path: Path) -> None:
    from Xlib import X, display

    window.update()
    time.sleep(0.6)
    window.update()
    wid = window.winfo_id()
    connection = display.Display()
    inner = connection.create_resource_object("window", wid)
    parent = inner.query_tree().parent
    inner_geometry = inner.get_geometry()
    parent_geometry = parent.get_geometry()
    resource = (
        parent
        if parent_geometry.width >= inner_geometry.width
        and parent_geometry.height >= inner_geometry.height
        else inner
    )
    geometry = resource.get_geometry()
    raw = resource.get_image(0, 0, geometry.width, geometry.height, X.ZPixmap, 0xFFFFFFFF)
    mode = "BGRA" if raw.depth == 32 else "BGRX"
    image = Image.frombytes("RGB", (geometry.width, geometry.height), raw.data, "raw", mode)
    image.save(path)
    print(f"wrote {path} ({image.width}x{image.height})")


def main() -> None:
    if sys.platform != "linux":
        raise SystemExit("Screenshots are generated on Linux/X11 only")

    from md_viewer.domain.settings import Settings
    from md_viewer.infrastructure.settings_store import SettingsStore
    from md_viewer.ui.main_window import MainWindow

    ASSETS.mkdir(exist_ok=True)
    workspace = Path(tempfile.mkdtemp())
    document = build_demo(workspace / "docs")
    store = SettingsStore(workspace / "settings.json")
    store.save(
        Settings(
            theme="light",
            zoom=100,
            language="en",
            window_geometry="1280x860+70+50",
            sidebar_width=340,
            sidebar_tab="files",
        )
    )

    window = MainWindow(initial_path=str(document), settings_store=store)
    window.lift()
    window.attributes("-topmost", True)
    window.update()

    capture(window, ASSETS / "screenshot-light.png")

    window._set_theme("dark")
    window.update()
    capture(window, ASSETS / "screenshot-dark.png")

    window._set_theme("light")
    window._set_language("ru")
    window.update()
    capture(window, ASSETS / "screenshot-ru.png")

    window._set_language("en")
    window.show_welcome()
    window.update()
    capture(window, ASSETS / "screenshot-welcome.png")

    window.destroy()


if __name__ == "__main__":
    main()

<p align="center">
  <img src="assets/icon.png" alt="Markdown Viewer icon" width="128">
</p>

# 📖 Markdown Viewer

[![Build](https://github.com/PavlenkoEvgeniy/python-md-viewer/actions/workflows/build.yml/badge.svg)](https://github.com/PavlenkoEvgeniy/python-md-viewer/actions/workflows/build.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A **read-only** Markdown reader for local files and documentation folders. Open a file or a
folder, browse the file tree, jump through the outline, search the text, and never worry about
accidentally changing the source.

<p align="center">
  <img src="assets/screenshot-light.png" alt="Markdown Viewer with a file tree, outline tab and rendered Markdown" width="1000">
</p>

| Dark theme | Russian interface |
|---|---|
| <img src="assets/screenshot-dark.png" alt="Markdown Viewer in dark theme"> | <img src="assets/screenshot-ru.png" alt="Markdown Viewer with Russian interface"> |

<p align="center">
  <img src="assets/screenshot-welcome.png" alt="Welcome screen with recent documents" width="1000">
</p>

## ✨ Features

- 🔒 **Read-only by design** — no editing, saving, or writing to source files; text can still be
  selected and copied.
- 📚 **CommonMark + GFM** — tables, task lists, strikethrough, autolinks, footnotes, fenced code
  with Pygments highlighting, and local images.
- 🌲 **File tree** — rooted at the open document or at a folder you choose; Markdown files only,
  lazy loading, dotfiles and build directories hidden.
- 🧭 **Outline** — headings of the current document with nesting; click to jump.
- 🔎 **Find in document** — highlight every match, move forward and backward, see the match count.
- 🔗 **Links that behave** — relative `.md` links open in the app, `#anchor` links scroll,
  `http(s)` links open in the system browser.
- 🖼️ **Remote images on demand** — remote pictures are shown as a placeholder and loaded only
  after an explicit click; nothing is fetched while rendering.
- 🎨 **Light and dark themes** — follow the system by default, switch manually when needed.
- 🔠 **Zoom** — 50% to 300%, remembered between launches.
- 🌍 **Russian and English UI** — detected from the OS locale, switchable in the View menu.
- 💾 **Session restore** — the last document, folder, expanded tree nodes, scroll position, window
  size and panel layout come back on the next launch.
- 📦 **Installers** — `.deb` and `.rpm` for Linux, `setup.exe` for Windows, `.dmg` for macOS.

## 🔒 Read-only guarantees

- The application has no editor, no save action, and no code path that writes to a document.
- Source files are opened for reading only. Tests assert that content and modification time do
  not change after opening, searching, or copying.
- Raw HTML from Markdown is shown as text, not executed as markup.
- Only `http`, `https`, `mailto`, local files, and `#anchors` are treated as links; dangerous
  schemes are blocked.
- The only network requests are the ones you trigger by clicking an external link or a remote
  image. There is no telemetry and no update check.

## 📥 Install

Download the latest installer from the
[Releases](https://github.com/PavlenkoEvgeniy/python-md-viewer/releases) page.

### Linux

```bash
# Debian / Ubuntu
sudo apt install ./MarkdownViewer-0.1.0-linux-amd64.deb

# Fedora / RHEL
sudo rpm -i MarkdownViewer-0.1.0-linux-x86_64.rpm
```

The package installs `markdown-viewer`, a desktop entry and an icon. Markdown files are listed in
the “Open With” menu; the package does **not** take over the default `.md` handler.

### Windows

Run `MarkdownViewer-0.1.0-windows-setup.exe`. The installer creates Start menu entries, an
optional desktop shortcut, an uninstaller, and an “Open with” registration. It installs per user
and does not require administrator rights.

### macOS

Open `MarkdownViewer-0.1.0-macos.dmg`, drag **Markdown Viewer** to **Applications**, and launch it.
The disk image is built on macOS 14 for Apple Silicon (arm64). The build is not signed; macOS may
ask you to right-click → **Open** the first time.

### Open With, not “always open”

All installers register the application as an available Markdown handler without changing the
system default. Choose **Open with → Markdown Viewer** when you want to read a file.

## 🚀 Run from source

Requirements: Python 3.11+ with Tk 8.6, and the usual Tk libraries on Linux
(`python3-tk` on Debian/Ubuntu).

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"

python main.py path/to/document.md
# or
markdown-viewer path/to/document.md
# or
python -m md_viewer path/to/document.md
```

Without an argument the app restores the previous session or shows the welcome screen.

## ⌨️ Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+O` | Open a Markdown file |
| `Ctrl+Shift+O` | Open a folder |
| `Ctrl+F` | Find in the document |
| `Enter` / `Shift+Enter` | Next / previous match |
| `Esc` | Close the search bar |
| `F5` | Refresh the file tree |
| `Ctrl++` / `Ctrl+-` | Zoom in / out |
| `Ctrl+0` | Reset zoom |
| `Ctrl+Q` | Quit |

## ⚙️ Settings

Settings are stored in the platform configuration directory:

| OS | Path |
|---|---|
| Linux | `$XDG_CONFIG_HOME/markdown-viewer/settings.json` (default `~/.config/...`) |
| macOS | `~/Library/Application Support/markdown-viewer/settings.json` |
| Windows | `%APPDATA%\markdown-viewer\settings.json` |

The file is JSON with a schema version. A corrupt file is ignored and the app starts with
defaults; an invalid individual field falls back to its default without affecting the others.
Writes are atomic.

## 🧪 Tests

```bash
make test
# or
python -m pytest

# Headless Linux CI
xvfb-run -a python -m pytest
```

- Domain and infrastructure tests do not need a display.
- UI smoke tests run on Linux with an X display and are skipped elsewhere.
- The CI runs tests on Ubuntu, Windows and macOS. Coverage is measured on Linux; the core is at
  100%, and the project-wide threshold is 90%.
- Linting and formatting:

```bash
ruff check .
ruff format --check .
```

## 🔨 Build

Portable PyInstaller binary for the current platform:

```bash
make pyinstaller
```

Regenerate the icon variants (`PNG`, `ICO`, `ICNS`) with:

```bash
make icons
```

Installers are built by CI (`.github/workflows/build.yml`) on every `v*` tag:

| Platform | Packaging |
|---|---|
| Linux | `packaging/linux/build_packages.sh` builds `.deb` and `.rpm` |
| Windows | `packaging/windows/markdown-viewer.iss` (Inno Setup) builds `setup.exe` |
| macOS | `packaging/macos/build_dmg.sh` builds `.dmg` and declares document types |

The release job attaches all four installers to the GitHub release. A tag `v0.1.0` releases
version `0.1.0`; the version comes from `md_viewer.__version__`.

Screenshots in this README can be regenerated on Linux/X11 with:

```bash
python tools/screenshot.py
```

## 🏗️ Architecture

```
src/md_viewer/
  domain/          # document, rendering, links, images, search, workspace, settings, i18n
  infrastructure/  # file reading, config paths, atomic settings, remote image loader
  ui/              # Tkinter window, file tree, outline, search bar, menus
  locales/         # RU/EN message catalogs
  app.py           # CLI entry point
```

The domain layer is Tk-free: rendering returns HTML, navigation returns paths and headings, and
settings are plain validated objects. The UI layer only wires them to widgets. `tkinterweb`
displays the generated HTML; Pygments highlights code; `markdown-it-py` parses Markdown.

The project uses [OpenSpec](https://github.com/Fission-AI/OpenSpec) for change planning:

- `openspec/specs/` — current behavior contracts
- `openspec/changes/add-markdown-viewer/` — proposal, design, specs and tasks for the initial
  release
- `GLOSSARY.md` — project vocabulary (Document, Render, Folder root, Outline, …)

Validate the change with:

```bash
npx -y @fission-ai/openspec validate add-markdown-viewer --strict
```

## ℹ️ About

- **Version:** 0.1.0
- **License:** MIT
- **Author:** Pavlenko Evgeniy
- **Email:** [pavlenkoevgeniy85@gmail.com](mailto:pavlenkoevgeniy85@gmail.com)

Copyright © 2026

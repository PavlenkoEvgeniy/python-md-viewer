"""Color palettes and document CSS for light and dark themes."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass

from pygments.formatters import HtmlFormatter

THEMES = ("system", "light", "dark")


@dataclass(frozen=True)
class Palette:
    name: str
    background: str
    surface: str
    foreground: str
    muted: str
    border: str
    accent: str
    link: str
    code_background: str
    selection: str
    table_header: str


LIGHT = Palette(
    name="light",
    background="#ffffff",
    surface="#f6f7fb",
    foreground="#1f2430",
    muted="#5b6474",
    border="#d9dee8",
    accent="#4f46e5",
    link="#4338ca",
    code_background="#f3f4f6",
    selection="#dbeafe",
    table_header="#f1f3f8",
)

DARK = Palette(
    name="dark",
    background="#14161c",
    surface="#1c1f27",
    foreground="#e6e8ee",
    muted="#a0a7b5",
    border="#303645",
    accent="#8b8cf0",
    link="#a5b4fc",
    code_background="#1e222b",
    selection="#2b3550",
    table_header="#1e222b",
)

PALETTES = {"light": LIGHT, "dark": DARK}


def system_is_dark() -> bool:
    override = os.environ.get("MD_VIEWER_SYSTEM_THEME", "").lower()
    if override in {"light", "dark"}:
        return override == "dark"

    if sys.platform == "darwin":
        try:
            result = subprocess.run(
                ["defaults", "read", "-g", "AppleInterfaceStyle"],
                capture_output=True,
                text=True,
                timeout=1,
                check=False,
            )
            return result.returncode == 0 and "dark" in result.stdout.lower()
        except (OSError, subprocess.SubprocessError):
            return False

    if sys.platform.startswith("win"):
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            with key:
                value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return value == 0
        except OSError:
            return False

    return "dark" in os.environ.get("GTK_THEME", "").lower()


def resolve_theme(theme: str, system_dark: bool | None = None) -> str:
    if theme in PALETTES:
        return theme
    if system_dark is None:
        system_dark = system_is_dark()
    return "dark" if system_dark else "light"


def palette_for(theme: str, system_dark: bool | None = None) -> Palette:
    return PALETTES[resolve_theme(theme, system_dark)]


def pygments_css(style: str) -> str:
    return HtmlFormatter(style=style).get_style_defs(".mdv-code")


def document_css(theme: str, zoom: int = 100, system_dark: bool | None = None) -> str:
    palette = palette_for(theme, system_dark)
    font_size = 16 * zoom / 100
    code_style = "monokai" if palette.name == "dark" else "friendly"
    return f"""
html, body {{
  margin: 0;
  padding: 0;
  background: {palette.background};
  color: {palette.foreground};
  font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
  font-size: {font_size:.2f}px;
  line-height: 1.58;
}}
body {{ padding: 30px 44px 56px 44px; }}
a {{ color: {palette.link}; text-decoration: none; }}
a:hover {{ text-decoration: underline; }}
.mdv-link-blocked {{ color: {palette.muted}; text-decoration: line-through; }}
h1, h2, h3, h4, h5, h6 {{
  color: {palette.foreground};
  line-height: 1.25;
  margin: 1.5em 0 0.55em 0;
  font-weight: 650;
}}
h1 {{ font-size: 2.0em; border-bottom: 1px solid {palette.border}; padding-bottom: 0.25em; }}
h2 {{ font-size: 1.55em; }}
h3 {{ font-size: 1.28em; }}
h4 {{ font-size: 1.1em; }}
p, ul, ol, table, blockquote, pre {{ margin: 0.75em 0; }}
ul, ol {{ padding-left: 1.6em; }}
li {{ margin: 0.22em 0; }}
code {{
  background: {palette.code_background};
  color: {palette.foreground};
  border-radius: 4px;
  padding: 0.1em 0.32em;
  font-family: "SFMono-Regular", Consolas, "Liberation Mono", monospace;
  font-size: 0.92em;
}}
pre.mdv-code {{
  background: {palette.code_background};
  border: 1px solid {palette.border};
  border-radius: 8px;
  padding: 14px 16px;
  overflow-x: auto;
}}
pre.mdv-code code {{ background: transparent; padding: 0; font-size: 0.92em; }}
table {{ border-collapse: collapse; width: auto; max-width: 100%; }}
th, td {{ border: 1px solid {palette.border}; padding: 7px 12px; text-align: left; }}
th {{ background: {palette.table_header}; font-weight: 650; }}
blockquote {{
  border-left: 4px solid {palette.accent};
  color: {palette.muted};
  margin-left: 0;
  padding: 0.2em 1em;
}}
hr {{ border: none; border-top: 1px solid {palette.border}; margin: 1.6em 0; }}
img {{ max-width: 100%; height: auto; border-radius: 6px; }}
.mdv-image-missing, .mdv-image-blocked, .mdv-remote-image {{
  display: inline-block;
  border: 1px dashed {palette.border};
  border-radius: 8px;
  color: {palette.muted};
  padding: 9px 12px;
  margin: 4px 0;
}}
.mdv-remote-image {{ border-style: solid; color: {palette.link}; }}
.footnotes {{ color: {palette.muted}; font-size: 0.92em; }}
.contains-task-list {{ padding-left: 1.1em; }}
.task-list-item {{ list-style: none; }}
::selection {{ background: {palette.selection}; }}
.welcome {{ max-width: 720px; margin: 0 auto; }}
.welcome h1 {{ border-bottom: none; }}
.recent-list {{ list-style: none; padding-left: 0; }}
.recent-list li {{ margin: 0.4em 0; }}
.muted {{ color: {palette.muted}; }}
.mdv-action {{ color: {palette.link}; font-weight: 600; }}
{pygments_css(code_style)}
""".strip()

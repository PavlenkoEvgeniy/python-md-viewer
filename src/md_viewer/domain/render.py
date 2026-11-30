"""Markdown to HTML rendering with GFM, anchors, links and images."""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.tasklists import tasklists_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

from md_viewer.domain.document import Document
from md_viewer.domain.images import ImageKind, classify_image
from md_viewer.domain.links import LinkKind, classify_link
from md_viewer.domain.theme import document_css

_SLUG_PUNCTUATION = re.compile(r"[^\w\s-]", re.UNICODE)
_SLUG_SPACES = re.compile(r"[-\s]+")


@dataclass(frozen=True)
class Heading:
    level: int
    text: str
    slug: str


@dataclass(frozen=True)
class RenderedDocument:
    html: str
    headings: tuple[Heading, ...]


def slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).strip().lower()
    normalized = _SLUG_PUNCTUATION.sub("", normalized)
    normalized = _SLUG_SPACES.sub("-", normalized).strip("-")
    return normalized or "section"


def _inline_text(token: Token | None) -> str:
    if token is None or token.type != "inline":
        return ""
    parts: list[str] = []
    for child in token.children or []:
        if child.type in {"text", "code_inline"}:
            parts.append(child.content)
        elif child.type == "image":
            parts.append(child.content or child.attrGet("alt") or "")
        elif child.type == "html_inline":
            parts.append(child.content)
    return " ".join("".join(parts).split())


def _unique_slug(base: str, used: set[str]) -> str:
    if base not in used:
        used.add(base)
        return base
    suffix = 1
    while f"{base}-{suffix}" in used:
        suffix += 1
    result = f"{base}-{suffix}"
    used.add(result)
    return result


def _prepare_headings(tokens: list[Token]) -> tuple[Heading, ...]:
    headings: list[Heading] = []
    used: set[str] = set()
    for index, token in enumerate(tokens):
        if token.type != "heading_open":
            continue
        inline = tokens[index + 1] if index + 1 < len(tokens) else None
        text = _inline_text(inline)
        slug = _unique_slug(slugify(text), used)
        token.attrSet("id", slug)
        level = int(token.tag[1]) if token.tag.startswith("h") else 1
        headings.append(Heading(level=level, text=text, slug=slug))
    return tuple(headings)


def _rewrite_link(token: Token, document: Document, folder_root: Path) -> None:
    href = token.attrGet("href") or ""
    target = classify_link(href, document.path, folder_root)
    token.attrSet("data-mdv-kind", target.kind.value)

    if target.kind is LinkKind.EXTERNAL:
        token.attrSet("rel", "noopener noreferrer")
        token.attrSet("class", "mdv-external")
    elif target.kind is LinkKind.INTERNAL_DOCUMENT:
        token.attrSet("class", "mdv-internal")
    elif target.kind is LinkKind.ANCHOR:
        token.attrSet("class", "mdv-anchor")
    elif target.kind is LinkKind.OTHER_LOCAL:
        token.attrSet("class", "mdv-other-local")
    else:
        token.attrs.pop("href", None)
        token.attrSet("class", "mdv-link-blocked")


def _replace_with_html(token: Token, markup: str) -> None:
    token.type = "html_inline"
    token.content = markup
    token.children = None
    token.attrs = {}


def _rewrite_image(token: Token, document: Document, env: dict) -> None:
    labels = env.get("labels", {})
    cache = env.get("image_cache", {})
    src = token.attrGet("src") or ""
    target = classify_image(src, document.path)

    if target.kind is ImageKind.LOCAL and target.url:
        token.attrSet("src", target.url)
        token.attrSet("class", "mdv-image")
        return

    if target.kind is ImageKind.REMOTE:
        cached = cache.get(target.url or src)
        if cached is not None and Path(cached).is_file():
            token.attrSet("src", Path(cached).as_uri())
            token.attrSet("class", "mdv-image")
            return
        label = labels.get("remote_load", "Load image")
        encoded = quote(target.url or src, safe="")
        markup = (
            f'<a class="mdv-remote-image" href="mdv-image:{encoded}">'
            f"{html.escape(label)}: <code>{html.escape(target.url or src)}</code></a>"
        )
        _replace_with_html(token, markup)
        return

    if target.kind is ImageKind.MISSING:
        label = labels.get("missing", "Missing image")
        path = str(target.path) if target.path else src
        _replace_with_html(
            token,
            f'<span class="mdv-image-missing">{html.escape(label)}: '
            f"<code>{html.escape(path)}</code></span>",
        )
        return

    label = labels.get("blocked", "Image blocked")
    _replace_with_html(
        token,
        f'<span class="mdv-image-blocked">{html.escape(label)}: '
        f"<code>{html.escape(src)}</code></span>",
    )


def _rewrite_inline_tokens(
    tokens: list[Token], document: Document, folder_root: Path, env: dict
) -> None:
    for token in tokens:
        if token.type != "inline" or not token.children:
            continue
        for child in token.children:
            if child.type == "link_open":
                _rewrite_link(child, document, folder_root)
            elif child.type == "image":
                _rewrite_image(child, document, env)


def _render_fence(tokens: list[Token], index: int, options: dict, env: dict) -> str:
    token = tokens[index]
    info = token.info.strip().split()[0] if token.info.strip() else ""
    lexer = None
    if info:
        try:
            lexer = get_lexer_by_name(info)
        except ClassNotFound:
            lexer = None
    if lexer is not None:
        body = highlight(token.content, lexer, HtmlFormatter(nowrap=True))
    else:
        body = html.escape(token.content)
    language = f' class="language-{html.escape(info)}"' if info else ""
    return f'<pre class="mdv-code"><code{language}>{body}</code></pre>\n'


def html_page(body: str, css: str, language: str) -> str:
    return (
        '<!DOCTYPE html>\n<html lang="'
        + html.escape(language)
        + '"><head><meta charset="utf-8"><style>'
        + css
        + "</style></head><body>"
        + body
        + "</body></html>"
    )


class MarkdownRenderer:
    def __init__(self) -> None:
        markdown = MarkdownIt(
            "gfm-like",
            {"html": False, "linkify": True, "typographer": False},
        )
        markdown.use(footnote_plugin).use(tasklists_plugin)
        markdown.renderer.rules["fence"] = _render_fence
        self._markdown = markdown

    def render(
        self,
        document: Document,
        folder_root: Path,
        theme: str = "light",
        zoom: int = 100,
        image_cache: dict[str, Path] | None = None,
        labels: dict[str, str] | None = None,
        language: str = "en",
        system_dark: bool | None = None,
    ) -> RenderedDocument:
        env = {"image_cache": image_cache or {}, "labels": labels or {}}
        tokens = self._markdown.parse(document.text)
        headings = _prepare_headings(tokens)
        _rewrite_inline_tokens(tokens, document, folder_root, env)
        body = self._markdown.renderer.render(tokens, self._markdown.options, env)
        css = document_css(theme, zoom, system_dark)
        return RenderedDocument(html=html_page(body, css, language), headings=headings)

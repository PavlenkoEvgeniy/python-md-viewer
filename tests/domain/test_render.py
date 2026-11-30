from __future__ import annotations

from pathlib import Path

import pytest
from markdown_it.token import Token

from md_viewer.domain.document import Document
from md_viewer.domain.render import (
    MarkdownRenderer,
    _inline_text,
    _rewrite_link,
    slugify,
)


@pytest.fixture
def document(tmp_path: Path) -> Document:
    path = tmp_path / "doc.md"
    path.write_text("", encoding="utf-8")
    return Document(path=path, text="")


def render(text: str, tmp_path: Path, **kwargs):
    path = tmp_path / "doc.md"
    path.write_text(text, encoding="utf-8")
    document = Document(path=path, text=text)
    return MarkdownRenderer().render(document, tmp_path, **kwargs)


def test_slugify_keeps_cyrillic_and_strips_punctuation() -> None:
    assert slugify("Привет, мир!") == "привет-мир"
    assert slugify("  Hello   World  ") == "hello-world"
    assert slugify("!!!") == "section"


def test_render_headings_and_anchors(tmp_path: Path) -> None:
    result = render("# Title\n\n## Title\n\n### Часть 1\n", tmp_path)

    assert [heading.level for heading in result.headings] == [1, 2, 3]
    assert [heading.slug for heading in result.headings] == ["title", "title-1", "часть-1"]
    assert 'id="title"' in result.html
    assert 'id="title-1"' in result.html


def test_three_duplicate_headings(tmp_path: Path) -> None:
    result = render("# Title\n\n# Title\n\n# Title\n", tmp_path)

    assert [heading.slug for heading in result.headings] == ["title", "title-1", "title-2"]


def test_inline_text_handles_all_child_types() -> None:
    assert _inline_text(None) == ""
    assert _inline_text(Token("paragraph_open", "p", 1)) == ""

    inline = Token("inline", "", 0)
    inline.children = [
        Token("text", "", 0, content="Hello"),
        Token("code_inline", "code", 0, content="code"),
        Token("image", "img", 0, content="alt"),
        Token("html_inline", "", 0, content="html"),
    ]

    assert _inline_text(inline) == "Hellocodealthtml"

    inline.children.extend(
        [
            Token("softbreak", "br", 0),
            Token("text", "", 0, content="!"),
        ]
    )
    assert _inline_text(inline) == "Hellocodealthtml!"


def test_rewrite_link_without_attrs_marks_it_blocked(tmp_path: Path) -> None:
    token = Token("link_open", "a", 1)
    document = Document(path=tmp_path / "doc.md", text="")

    _rewrite_link(token, document, tmp_path)

    assert token.attrGet("class") == "mdv-link-blocked"


def test_render_gfm_elements(tmp_path: Path) -> None:
    result = render(
        "| a | b |\n|---|---|\n| 1 | 2 |\n\n- [x] done\n- [ ] todo\n\n~~old~~\n\nhttps://example.com\n",
        tmp_path,
    )

    assert "<table>" in result.html
    assert "task-list-item" in result.html
    assert "<s>old</s>" in result.html
    assert 'href="https://example.com"' in result.html


def test_render_footnotes(tmp_path: Path) -> None:
    result = render("Text[^1]\n\n[^1]: Note\n", tmp_path)

    assert "footnote" in result.html
    assert "Note" in result.html


def test_raw_html_is_shown_as_text(tmp_path: Path) -> None:
    result = render("<script>alert(1)</script>\n", tmp_path)

    assert "<script>" not in result.html
    assert "&lt;script&gt;" in result.html


def test_fenced_code_is_highlighted(tmp_path: Path) -> None:
    result = render("```python\nprint('hi')\n```\n", tmp_path)

    assert 'class="language-python"' in result.html
    assert "mdv-code" in result.html
    assert "print" in result.html


def test_fenced_code_without_language_is_escaped(tmp_path: Path) -> None:
    result = render("```\n<a>\n```\n", tmp_path)

    assert "&lt;a&gt;" in result.html


def test_fenced_code_with_unknown_language_is_escaped(tmp_path: Path) -> None:
    result = render("```nonsense\n<a>\n```\n", tmp_path)

    assert "&lt;a&gt;" in result.html


def test_link_classification_in_html(tmp_path: Path) -> None:
    (tmp_path / "other.md").write_text("# Other\n", encoding="utf-8")
    result = render(
        "[inner](other.md) [web](https://example.com) [anchor](#x) "
        "[local](image.png) [bad](ftp://example.com/x)\n",
        tmp_path,
    )

    assert 'class="mdv-internal"' in result.html
    assert 'class="mdv-external"' in result.html
    assert 'rel="noopener noreferrer"' in result.html
    assert 'class="mdv-anchor"' in result.html
    assert 'class="mdv-other-local"' in result.html
    assert 'class="mdv-link-blocked"' in result.html
    assert "ftp://example.com/x" not in result.html


def test_local_image(tmp_path: Path) -> None:
    image = tmp_path / "pic.png"
    image.write_bytes(b"png")

    result = render("![alt](pic.png)\n", tmp_path)

    assert image.resolve().as_uri() in result.html
    assert 'class="mdv-image"' in result.html


def test_missing_image(tmp_path: Path) -> None:
    result = render("![alt](missing.png)\n", tmp_path)

    assert "mdv-image-missing" in result.html
    assert "missing.png" in result.html


def test_remote_image_is_a_placeholder(tmp_path: Path) -> None:
    result = render("![alt](https://example.com/a.png)\n", tmp_path)

    assert "mdv-remote-image" in result.html
    assert "mdv-image:" in result.html
    assert "<img" not in result.html


def test_cached_remote_image_is_rendered(tmp_path: Path) -> None:
    image = tmp_path / "cached.png"
    image.write_bytes(b"png")

    result = render(
        "![alt](https://example.com/a.png)\n",
        tmp_path,
        image_cache={"https://example.com/a.png": image},
    )

    assert image.resolve().as_uri() in result.html


def test_unsafe_image_is_blocked(tmp_path: Path) -> None:
    result = render("![alt](data:image/png;base64,AAA)\n", tmp_path)

    assert "mdv-image-blocked" in result.html


def test_image_labels_are_translated(tmp_path: Path) -> None:
    result = render(
        "![alt](missing.png) ![alt](https://example.com/a.png)\n",
        tmp_path,
        labels={"missing": "Нет", "remote_load": "Загрузить", "blocked": "Блок"},
    )

    assert "Нет" in result.html
    assert "Загрузить" in result.html


def test_page_language_and_zoom(tmp_path: Path) -> None:
    result = render("# Hi\n", tmp_path, language="ru", zoom=150)

    assert '<html lang="ru">' in result.html
    assert "font-size: 24.00px" in result.html


def test_empty_document(tmp_path: Path) -> None:
    result = render("", tmp_path)

    assert result.headings == ()
    assert "<body></body>" in result.html

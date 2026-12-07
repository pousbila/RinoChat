"""Rendu Markdown léger sécurisé anti-XSS (markdown-it-py + nh3) pour les messages."""

import nh3
from markdown_it import MarkdownIt

_md = MarkdownIt("commonmark", {"breaks": True, "linkify": False, "html": False}).enable("strikethrough")

_ALLOWED_TAGS = {"p", "br", "strong", "em", "s", "del", "code", "pre", "blockquote", "ul", "ol", "li", "a"}
_ALLOWED_ATTRS = {"a": {"href", "title"}}


def render_message_markdown(text: str | None) -> str:
    """Convertit un texte Markdown léger en HTML strictement assaini (zéro XSS)."""
    if not text:
        return ""
    raw_html = _md.render(text)
    cleaned = nh3.clean(
        raw_html,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRS,
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer nofollow",
    )
    return cleaned.strip()

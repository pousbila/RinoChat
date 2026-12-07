"""Filtres template RinoChat : Markdown sécurisé anti-XSS."""

from django import template
from django.utils.safestring import mark_safe

from core.services.markdown import render_message_markdown

register = template.Library()


@register.filter(name="render_md")
def render_md(value: str | None) -> str:
    """Rend le Markdown léger d'un message en HTML strictement assaini via nh3."""
    return mark_safe(render_message_markdown(value))

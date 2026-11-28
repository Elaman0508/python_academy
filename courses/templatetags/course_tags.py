from django import template
from django.utils.safestring import mark_safe

from ..utils import localized, render_markup

register = template.Library()


@register.simple_tag
def localized_text(obj, field, lang="ru"):
    return localized(obj, field, lang)


@register.filter
def markup(text):
    return mark_safe(render_markup(text))


@register.filter
def get_key(mapping, key):
    if isinstance(mapping, dict):
        return mapping.get(str(key), "")
    return ""

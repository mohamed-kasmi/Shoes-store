"""Custom template helpers for the storefront."""
from django import template

from store.colors import color_hex

register = template.Library()


@register.filter
def swatch_color(value):
    """Return a CSS color for a color name (used by the swatch dots)."""
    return color_hex(value)


@register.filter
def divide(value, arg):
    """Simple division helper for templates."""
    try:
        return float(value) / float(arg)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0


@register.filter
def multiply(value, arg):
    """Simple multiplication helper for templates."""
    try:
        return float(value) * float(arg)
    except (TypeError, ValueError):
        return 0

from django import template

from core.format_numbers import format_de_decimal, format_de_int

register = template.Library()


@register.filter(name='de_int')
def de_int_filter(value) -> str:
    return format_de_int(value)


@register.filter(name='de_decimal')
def de_decimal_filter(value, decimal_places=1) -> str:
    try:
        places = int(decimal_places)
    except (TypeError, ValueError):
        places = 1
    return format_de_decimal(value, decimal_places=places)
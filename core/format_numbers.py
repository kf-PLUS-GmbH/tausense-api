"""German number formatting for admin UI (1.234.567 · 12,5)."""
from __future__ import annotations


def format_de_int(value) -> str:
    if value is None or value == '':
        return '—'
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return str(value)
    sign = '-' if number < 0 else ''
    digits = format(abs(number), ',').replace(',', '.')
    return f'{sign}{digits}'


def format_de_decimal(value, decimal_places: int = 1) -> str:
    if value is None or value == '':
        return '—'
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    sign = '-' if number < 0 else ''
    text = f'{abs(number):.{decimal_places}f}'
    whole, frac = text.split('.')
    whole_fmt = format(int(whole), ',').replace(',', '.')
    return f'{sign}{whole_fmt},{frac}'
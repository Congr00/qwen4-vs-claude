"""Money formatting for printed invoices (rewritten 2026-11-28, see CHANGELOG)."""

from decimal import Decimal, ROUND_HALF_UP


def format_money(amount):
    """1234.5 -> '1 234,50 zł' (space as thousands separator, comma as decimal mark).

    Rounds half-up to the grosz via Decimal, so the printed value matches the
    per-line rounding used in tax.py.
    """
    value = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if value < 0 else ""
    s = f"{abs(value):,.2f}"
    whole, frac = s.split(".")
    return f"{sign}{whole.replace(',', ' ')},{frac} zł"

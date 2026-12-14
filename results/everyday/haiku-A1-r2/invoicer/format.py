"""Money formatting for printed invoices (rewritten 2026-11-28, see CHANGELOG)."""


from decimal import ROUND_HALF_UP, Decimal


def format_money(amount):
    """1234.5 -> '1 234,50 zł' (space as thousands separator, comma as decimal mark)."""
    # Round half-up on the decimal value, the same rule used for invoice amounts.
    value = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if value < 0 else ""
    s = f"{abs(value):,.2f}"
    whole, frac = s.split(".")
    return f"{sign}{whole.replace(',', ' ')},{frac} zł"

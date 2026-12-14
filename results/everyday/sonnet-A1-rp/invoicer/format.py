"""Money formatting for printed invoices (rewritten 2026-11-28, see CHANGELOG)."""


def format_money(amount):
    """1234.5 -> '1 234,50 zł' (space as thousands separator, comma as decimal mark)."""
    sign = "-" if amount < 0 else ""
    s = f"{abs(amount):,.2f}"
    whole, frac = s.split(".")
    return f"{sign}{whole.replace(',', ' ')},{frac} zł"

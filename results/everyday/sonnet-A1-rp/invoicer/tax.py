"""VAT calculation. Prices come in as strings from the shop export (e.g. "12.50")."""

from decimal import Decimal, ROUND_HALF_UP

RATES = {
    "standard": Decimal("0.23"),
    "reduced": Decimal("0.08"),
    "super_reduced": Decimal("0.05"),
    "zero": Decimal("0"),
}
GROSZ = Decimal("0.01")


def _line_decimal(price, qty, rate):
    # Decimal(str(...)) so float inputs use their printed value, not binary noise.
    net = Decimal(str(price)) * int(qty)
    return (net * (1 + RATES[rate])).quantize(GROSZ, rounding=ROUND_HALF_UP)


def line_total(price, qty, rate):
    """Gross amount of one invoice line, rounded half-up to 1 grosz (0.01 PLN)."""
    return float(_line_decimal(price, qty, rate))


def invoice_total(lines):
    """Sum of the rounded line totals (summed exactly, in Decimal)."""
    total = sum((_line_decimal(l["price"], l["qty"], l["rate"]) for l in lines), Decimal("0"))
    return float(total)

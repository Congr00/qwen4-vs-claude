"""VAT calculation. Prices come in as strings from the shop export (e.g. "12.50").

All money arithmetic is done in Decimal: binary floats cannot represent values
like 1.845 exactly, so float rounding can land on the wrong grosz.
"""

from decimal import Decimal, ROUND_HALF_UP

RATES = {
    "standard": Decimal("0.23"),
    "reduced": Decimal("0.08"),
    "super_reduced": Decimal("0.05"),
    "zero": Decimal("0"),
}

GROSZ = Decimal("0.01")


def _line_gross(price, qty, rate):
    """Gross amount of one invoice line as an exact Decimal rounded half-up to 1 grosz."""
    net = Decimal(str(price)) * int(qty)
    gross = net * (1 + RATES[rate])
    return gross.quantize(GROSZ, rounding=ROUND_HALF_UP)


def line_total(price, qty, rate):
    """Gross amount of one invoice line, rounded half-up to 1 grosz (0.01 PLN)."""
    return float(_line_gross(price, qty, rate))


def invoice_total(lines):
    """Sum of the rounded line totals (summed exactly, then returned)."""
    total = sum((_line_gross(l["price"], l["qty"], l["rate"]) for l in lines), Decimal("0"))
    return float(total)

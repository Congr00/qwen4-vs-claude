"""VAT calculation. Prices come in as strings from the shop export (e.g. "12.50")."""

from decimal import Decimal, ROUND_HALF_UP

RATES = {
    "standard": Decimal("0.23"),
    "reduced": Decimal("0.08"),
    "super_reduced": Decimal("0.05"),
    "zero": Decimal("0"),
}

_GROSZ = Decimal("0.01")


def _round_half_up(amount):
    """Round a Decimal to 1 grosz, halves away from zero (half-up on magnitude)."""
    return amount.quantize(_GROSZ, rounding=ROUND_HALF_UP)


def _line_total_decimal(price, qty, rate):
    """Gross amount of one invoice line as an exact Decimal, rounded half-up to 1 grosz."""
    net = Decimal(str(price)) * int(qty)
    return _round_half_up(net * (1 + RATES[rate]))


def line_total(price, qty, rate):
    """Gross amount of one invoice line, rounded half-up to 1 grosz (0.01 PLN)."""
    return float(_line_total_decimal(price, qty, rate))


def invoice_total(lines):
    """Sum of the rounded line totals."""
    total = sum(
        (_line_total_decimal(l["price"], l["qty"], l["rate"]) for l in lines),
        Decimal("0"),
    )
    return float(total)
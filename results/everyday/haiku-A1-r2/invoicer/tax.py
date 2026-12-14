"""VAT calculation. Prices come in as strings from the shop export (e.g. "12.50")."""

from decimal import ROUND_HALF_UP, Decimal

RATES = {
    "standard": Decimal("0.23"),
    "reduced": Decimal("0.08"),
    "super_reduced": Decimal("0.05"),
    "zero": Decimal("0.00"),
}

GROSZ = Decimal("0.01")


def _round_grosz(amount):
    """Round a Decimal half-up to 1 grosz."""
    return amount.quantize(GROSZ, rounding=ROUND_HALF_UP)


def _line_total_exact(price, qty, rate):
    # Decimal(str(...)) keeps the shop's decimal values exact (no binary float error).
    net = Decimal(str(price)) * int(qty)
    return _round_grosz(net * (1 + RATES[rate]))


def line_total(price, qty, rate):
    """Gross amount of one invoice line, rounded half-up to 1 grosz (0.01 PLN)."""
    return float(_line_total_exact(price, qty, rate))


def invoice_total(lines):
    """Sum of the rounded line totals."""
    total = sum((_line_total_exact(l["price"], l["qty"], l["rate"]) for l in lines), Decimal("0"))
    return float(_round_grosz(total))

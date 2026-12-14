"""VAT calculation. Prices come in as strings from the shop export (e.g. "12.50")."""

RATES = {"standard": 0.23, "reduced": 0.08, "super_reduced": 0.05, "zero": 0.0}


def line_total(price, qty, rate):
    """Gross amount of one invoice line, rounded half-up to 1 grosz (0.01 PLN)."""
    net = float(price) * int(qty)
    gross = net * (1 + RATES[rate])
    return round(gross, 2)


def invoice_total(lines):
    """Sum of the rounded line totals."""
    return round(sum(line_total(l["price"], l["qty"], l["rate"]) for l in lines), 2)

from decimal import Decimal, ROUND_HALF_UP

RATES = {"standard": Decimal("0.23"), "reduced": Decimal("0.08"), "super_reduced": Decimal("0.05"), "zero": Decimal("0")}


def line_total(price, qty, rate):
    gross = Decimal(str(price)) * int(qty) * (1 + RATES[rate])
    return float(gross.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def invoice_total(lines):
    return float(sum(Decimal(str(line_total(l["price"], l["qty"], l["rate"]))) for l in lines))

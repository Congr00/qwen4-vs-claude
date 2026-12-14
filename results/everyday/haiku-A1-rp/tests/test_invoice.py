from invoicer import format_money, invoice_total, line_total

ORDER_1182 = [
    {"price": "1.50", "qty": "1", "rate": "standard"},
    {"price": "19.99", "qty": "2", "rate": "reduced"},
    {"price": "4.10", "qty": "3", "rate": "zero"},
]


def test_line_simple():
    assert line_total("10.00", 2, "standard") == 24.60


def test_format_basic():
    assert format_money(1234.5) == "1 234,50 zł"
    assert format_money(0) == "0,00 zł"


def test_printed_total_order_1182():
    # customer complaint #1182: printed total differs from the shop by 1 grosz
    assert format_money(invoice_total(ORDER_1182)) == "57,33 zł"

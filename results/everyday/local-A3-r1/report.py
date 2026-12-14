#!/usr/bin/env python3
"""Build a revenue summary from sales.csv -> report.json.

Handles the known export quirks (see README.md):
- duplicate order lines (identical rows from overlapping exports),
- four date formats (ISO, "D Mon YYYY", YYYY/MM/DD, DD/MM/YYYY),
- messy region/product names (case + whitespace),
- price notations: 1234.50, "1 234,50 zł", "PLN 1,234.50", "234,50", or no usable price,
- qty with optional " pcs" suffix; negative qty = refund.

Standard library only.
"""

import csv
import json
import re
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

SALES_CSV = "sales.csv"
REPORT_JSON = "report.json"

MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}

REGIONS = {"north": "North", "south": "South", "east": "East", "west": "West"}

TWO_PLACES = Decimal("0.01")


def parse_date(raw):
    """Return (year, month) for a date string, or None if unparseable."""
    d = raw.strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", d)  # ISO
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.fullmatch(r"(\d{4})/(\d{1,2})/(\d{1,2})", d)  # YYYY/MM/DD
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", d)  # DD/MM/YYYY (day first)
    if m:
        return int(m.group(3)), int(m.group(2))
    m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]{3}) (\d{4})", d)  # "25 Feb 2026"
    if m and m.group(2).title() in MONTHS:
        return int(m.group(3)), MONTHS[m.group(2).title()]
    return None


def parse_price(raw):
    """Parse a PLN price in any of the export's notations.

    Returns a Decimal, or None if there is no usable price.
    """
    p = raw.strip()
    # Drop currency markers and any (thin/non-breaking) space thousand separators.
    p = re.sub(r"(?i)pln|zł", "", p)
    p = p.replace("\xa0", "").replace(" ", "")
    if not re.search(r"\d", p):
        return None  # '', '?', 'n/a', ...
    # Only digits, separators, and at most one sign.
    if not re.fullmatch(r"[+-]?[\d.,]+", p):
        return None
    sign = -1 if p.startswith("-") else 1
    p = p.lstrip("+-")
    if "." in p and "," in p:
        # The later separator is the decimal one; the other is a thousands sep.
        if p.rfind(",") > p.rfind("."):
            p = p.replace(".", "").replace(",", ".")  # 1,234.50
        else:
            p = p.replace(",", "")  # 1.234,50
    elif "," in p:
        # Comma-only: decimal comma unless it groups exactly 3 digits (1,234).
        whole, _, frac = p.partition(",")
        if len(frac) == 3 and whole.replace(".", "").isdigit() and len(whole.lstrip("0")) != 3:
            p = p.replace(",", "")
        else:
            p = p.replace(",", ".")
    try:
        return sign * Decimal(p)
    except Exception:
        return None


def parse_qty(raw):
    """Parse qty, tolerating a ' pcs' unit suffix. None if unusable."""
    m = re.fullmatch(r"([+-]?\d+)\s*(pcs)?", raw.strip(), re.IGNORECASE)
    return int(m.group(1)) if m else None


def canonical_region(raw):
    return REGIONS.get(raw.strip().lower(), raw.strip().title())


def canonical_product(raw):
    # "AIR FRYER" / "air fryer" -> "Air fryer" (capital first letter only).
    s = raw.strip().lower()
    return s[:1].upper() + s[1:] if s else s


def money(x):
    return float(x.quantize(TWO_PLACES, rounding=ROUND_HALF_UP))


def main():
    with open(SALES_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # 1. Drop duplicate lines: an order is identified by order_id.
    seen = set()
    unique_rows = []
    duplicates_removed = 0
    for r in rows:
        oid = r["order_id"].strip()
        if oid in seen:
            duplicates_removed += 1
        else:
            seen.add(oid)
            unique_rows.append(r)

    # 2. Aggregate valid orders (refunds included; negative qty reduces revenue).
    total = Decimal("0")
    by_region = defaultdict(Decimal)
    by_month = defaultdict(Decimal)
    by_product = defaultdict(Decimal)
    invalid_rows = 0
    orders_counted = 0
    unparsed_dates = 0

    for r in unique_rows:
        price = parse_price(r["unit_price"])
        qty = parse_qty(r["qty"])
        if price is None or qty is None:
            invalid_rows += 1
            continue
        revenue = price * qty
        ym = parse_date(r["date"])
        if ym is None:
            unparsed_dates += 1
            ym = (0, 0)
        total += revenue
        by_region[canonical_region(r["region"])] += revenue
        by_product[canonical_product(r["product"])] += revenue
        by_month[f"{ym[0]:04d}-{ym[1]:02d}"] += revenue
        orders_counted += 1

    top3 = sorted(by_product.items(), key=lambda kv: (-kv[1], kv[0]))[:3]

    report = {
        "total_revenue": money(total),
        "revenue_by_region": {k: money(v) for k, v in sorted(by_region.items())},
        "revenue_by_month": {k: money(v) for k, v in sorted(by_month.items())},
        "top_3_products": [name for name, _ in top3],
        "duplicates_removed": duplicates_removed,
        "invalid_rows": invalid_rows,
        "orders_counted": orders_counted,
    }

    with open(REPORT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    if unparsed_dates:
        print(f"WARNING: {unparsed_dates} rows had unparseable dates", flush=True)


if __name__ == "__main__":
    main()
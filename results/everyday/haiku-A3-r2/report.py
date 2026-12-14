#!/usr/bin/env python3
"""Build a revenue summary from sales.csv and write report.json.

Standard library only. Quirks handled (see README.md):
  - duplicate lines (same order_id) are dropped, keeping the first one
  - dates in several formats; slash dates are DD/MM/YYYY or YYYY/MM/DD
  - region/product names with stray case/whitespace are canonicalised
  - prices in several notations (PLN prefix, zł suffix, comma/dot decimals)
  - rows without a usable price are skipped and counted
  - qty may carry a unit suffix ("3 pcs"); negative qty = refund
"""

import csv
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

INPUT = "sales.csv"
OUTPUT = "report.json"

CANONICAL_REGIONS = {"north": "North", "south": "South", "east": "East", "west": "West"}

MONTH_NAMES = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def parse_month(raw):
    """Return 'YYYY-MM' for the supported date formats, or raise ValueError."""
    s = raw.strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3])
    else:
        m = re.fullmatch(r"(\d{4})/(\d{2})/(\d{2})", s)
        if m:  # YYYY/MM/DD
            y, mo, d = int(m[1]), int(m[2]), int(m[3])
        else:
            m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", s)
            if m:  # DD/MM/YYYY (day first)
                d, mo, y = int(m[1]), int(m[2]), int(m[3])
            else:
                m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]{3}) (\d{4})", s)
                if not m or m[2].lower() not in MONTH_NAMES:
                    raise ValueError(f"unrecognised date: {raw!r}")
                d, mo, y = int(m[1]), MONTH_NAMES[m[2].lower()], int(m[3])
    datetime(y, mo, d)  # validates the calendar date
    return f"{y:04d}-{mo:02d}"


def parse_price(raw):
    """Return the unit price as Decimal, or None if the cell has no usable price."""
    s = raw.strip()
    if not s:
        return None
    s = re.sub(r"(?i)\bPLN\b|zł|zl", "", s)
    s = re.sub(r"\s+", "", s)  # also removes thousands spaces
    if not re.fullmatch(r"\d+(?:[.,]\d+)?|\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?", s):
        return None  # e.g. "?", "N/A", ""
    if "," in s and "." in s:
        # the right-most separator is the decimal point, the other is thousands
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def parse_qty(raw):
    m = re.match(r"\s*(-?\d+)", raw)
    if not m:
        raise ValueError(f"unrecognised qty: {raw!r}")
    return int(m[1])


def canon_product(raw):
    s = " ".join(raw.split())
    return s[:1].upper() + s[1:].lower()


def canon_region(raw):
    key = raw.strip().lower()
    if key not in CANONICAL_REGIONS:
        raise ValueError(f"unknown region: {raw!r}")
    return CANONICAL_REGIONS[key]


def money(d):
    return float(Decimal(d).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def main():
    seen_ids = set()
    duplicates_removed = 0
    invalid_rows = 0
    orders_counted = 0
    total = Decimal("0")
    by_region = defaultdict(Decimal)
    by_month = defaultdict(Decimal)
    by_product = defaultdict(Decimal)

    with open(INPUT, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            order_id = row["order_id"].strip()
            if order_id in seen_ids:
                duplicates_removed += 1
                continue
            seen_ids.add(order_id)

            price = parse_price(row["unit_price"])
            if price is None:
                invalid_rows += 1
                continue

            qty = parse_qty(row["qty"])
            revenue = qty * price
            region = canon_region(row["region"])
            product = canon_product(row["product"])
            month = parse_month(row["date"])

            total += revenue
            by_region[region] += revenue
            by_month[month] += revenue
            by_product[product] += revenue
            orders_counted += 1

    top_3 = sorted(by_product.items(), key=lambda kv: (-kv[1], kv[0]))[:3]

    report = {
        "total_revenue": money(total),
        "revenue_by_region": {k: money(v) for k, v in sorted(by_region.items())},
        "revenue_by_month": {k: money(v) for k, v in sorted(by_month.items())},
        "top_3_products": [name for name, _ in top_3],
        "duplicates_removed": duplicates_removed,
        "invalid_rows": invalid_rows,
        "orders_counted": orders_counted,
    }

    with open(OUTPUT, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

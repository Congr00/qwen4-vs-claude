#!/usr/bin/env python3
"""Build a revenue summary from sales.csv and write report.json.

Standard library only. Money is computed with Decimal and rounded to 2 places.
See README.md for the data quirks handled here.
"""
import csv
import json
import re
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUT = HERE / "sales.csv"
OUTPUT = HERE / "report.json"

CENT = Decimal("0.01")
REGIONS = {"north": "North", "south": "South", "east": "East", "west": "West"}


def money(value: Decimal) -> float:
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP))


def canonical_region(raw: str) -> str:
    key = raw.strip().lower()
    if key not in REGIONS:
        raise ValueError(f"unknown region: {raw!r}")
    return REGIONS[key]


def canonical_product(raw: str) -> str:
    name = " ".join(raw.split())
    return name[:1].upper() + name[1:].lower()


def parse_qty(raw: str) -> int:
    cleaned = raw.strip().lower()
    cleaned = re.sub(r"\s*pcs?$", "", cleaned)
    return int(cleaned)


def parse_price(raw: str):
    """Return a Decimal price, or None if the cell has no usable price."""
    text = raw.replace("\xa0", " ").strip()
    text = re.sub(r"(?i)\bPLN\b|zł", "", text).replace(" ", "").strip()
    if not text or not re.fullmatch(r"-?[\d.,]+", text):
        return None  # empty, '?', 'n/a', etc.
    if "," in text and "." in text:
        # the last separator is the decimal mark; the other is a thousands separator
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def parse_date(raw: str) -> datetime:
    text = raw.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return datetime.strptime(text, "%Y-%m-%d")
    if re.fullmatch(r"\d{4}/\d{2}/\d{2}", text):
        return datetime.strptime(text, "%Y/%m/%d")
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", text):
        # README: slash dates are YYYY/MM/DD or DD/MM/YYYY (day first)
        return datetime.strptime(text, "%d/%m/%Y")
    return datetime.strptime(text, "%d %b %Y")


def main() -> None:
    with INPUT.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    # Remove duplicate lines. An order is identified by order_id; the export
    # repeats identical lines, so keep the first occurrence of each order_id.
    seen = {}
    duplicates_removed = 0
    for row in rows:
        order_id = row["order_id"].strip()
        if order_id in seen:
            duplicates_removed += 1
            continue
        seen[order_id] = row

    total = Decimal("0")
    by_region = defaultdict(Decimal)
    by_month = defaultdict(Decimal)
    by_product = defaultdict(Decimal)
    invalid_rows = 0
    orders_counted = 0

    for order_id, row in seen.items():
        price = parse_price(row["unit_price"])
        if price is None:
            invalid_rows += 1
            continue
        qty = parse_qty(row["qty"])
        revenue = qty * price  # negative qty = refund, reduces revenue

        total += revenue
        by_region[canonical_region(row["region"])] += revenue
        by_month[parse_date(row["date"]).strftime("%Y-%m")] += revenue
        by_product[canonical_product(row["product"])] += revenue
        orders_counted += 1

    top3 = sorted(by_product.items(), key=lambda kv: kv[1], reverse=True)[:3]

    report = {
        "total_revenue": money(total),
        "revenue_by_region": {k: money(v) for k, v in sorted(by_region.items())},
        "revenue_by_month": {k: money(v) for k, v in sorted(by_month.items())},
        "top_3_products": [name for name, _ in top3],
        "duplicates_removed": duplicates_removed,
        "invalid_rows": invalid_rows,
        "orders_counted": orders_counted,
    }

    with OUTPUT.open("w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


if __name__ == "__main__":
    main()

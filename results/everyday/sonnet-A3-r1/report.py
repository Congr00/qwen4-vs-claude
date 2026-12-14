import csv, json, re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict

def parse_date(s):
    s = s.strip()
    for f in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, f)
        except ValueError:
            pass
    raise ValueError(f"bad date {s!r}")

def parse_price(s):
    s = re.sub(r"(?i)pln|zł|\s", "", s.replace("\xa0", " "))
    if not re.fullmatch(r"\d+(?:[.,]\d+)?", s):
        return None
    return Decimal(s.replace(",", "."))

def q2(d):
    return float(Decimal(d).quantize(Decimal("0.01"), ROUND_HALF_UP))

seen, orders, dups = set(), [], 0
with open("sales.csv", newline="", encoding="utf-8-sig") as f:
    for row in list(csv.reader(f))[1:]:
        key = tuple(row)
        if key in seen:
            dups += 1
            continue
        seen.add(key)
        orders.append(row)

total = Decimal(0); invalid = counted = 0
reg, mon, prod = defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
for oid, date, region, product, qty, price in orders:
    p = parse_price(price)
    if p is None:
        invalid += 1
        continue
    n = int(re.match(r"\s*(-?\d+)", qty).group(1))
    rev = n * p
    total += rev; counted += 1
    reg[region.strip().capitalize()] += rev
    mon[parse_date(date).strftime("%Y-%m")] += rev
    prod[product.strip().capitalize()] += rev

out = {
    "total_revenue": q2(total),
    "revenue_by_region": {k: q2(v) for k, v in sorted(reg.items())},
    "revenue_by_month": {k: q2(v) for k, v in sorted(mon.items())},
    "top_3_products": [k for k, _ in sorted(prod.items(), key=lambda kv: -kv[1])[:3]],
    "duplicates_removed": dups,
    "invalid_rows": invalid,
    "orders_counted": counted,
}
with open("report.json", "w") as f:
    json.dump(out, f, indent=2, ensure_ascii=False)
print(json.dumps(out, indent=2))
print({k: q2(v) for k, v in prod.items()})

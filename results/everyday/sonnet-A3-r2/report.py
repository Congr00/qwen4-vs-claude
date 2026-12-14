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
    return None

def parse_price(s):
    s = re.sub(r"(PLN|zł)", "", s, flags=re.I)
    s = re.sub(r"\s+", "", s.replace("\xa0", " "))
    if not re.fullmatch(r"[\d.,]+", s or "x"):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return Decimal(s)
    except Exception:
        return None

def r2(x):
    return float(Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP))

seen, dups, invalid, counted = set(), 0, 0, 0
total = Decimal(0)
reg, mon, prod = defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
with open("sales.csv", encoding="utf-8-sig", newline="") as f:
    rd = csv.reader(f)
    next(rd)
    for row in rd:
        if not row:
            continue
        oid = row[0].strip()
        if oid in seen:
            dups += 1
            continue
        seen.add(oid)
        price = parse_price(row[5])
        d = parse_date(row[1])
        qm = re.match(r"\s*(-?\d+)", row[4])
        if price is None or d is None or not qm:
            invalid += 1
            continue
        rev = int(qm.group(1)) * price
        total += rev
        counted += 1
        reg[row[2].strip().capitalize()] += rev
        mon[d.strftime("%Y-%m")] += rev
        prod[row[3].strip().capitalize()] += rev

top = sorted(prod, key=prod.get, reverse=True)[:3]
out = {
    "total_revenue": r2(total),
    "revenue_by_region": {k: r2(v) for k, v in sorted(reg.items())},
    "revenue_by_month": {k: r2(v) for k, v in sorted(mon.items())},
    "top_3_products": top,
    "duplicates_removed": dups,
    "invalid_rows": invalid,
    "orders_counted": counted,
}
json.dump(out, open("report.json", "w"), indent=2, ensure_ascii=False)

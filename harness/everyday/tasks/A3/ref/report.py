import csv, json, re, datetime as dt
from decimal import Decimal, ROUND_HALF_UP
def price(s):
    s = s.strip().replace("zł", "").replace("PLN", "").strip()
    if not s or not re.search(r"\d", s): return None
    if "," in s and "." in s: s = s.replace(",", "")
    elif "," in s: s = s.replace(" ", "").replace(",", ".")
    s = s.replace(" ", "")
    try: return Decimal(s)
    except Exception: return None
def date(s):
    s = s.strip()
    for f in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d %b %Y"):
        try: return dt.datetime.strptime(s, f).date()
        except ValueError: pass
    raise ValueError(s)
rows = list(csv.DictReader(open("sales.csv"))); seen = {}; dup = 0
for r in rows:
    if r["order_id"] in seen: dup += 1
    else: seen[r["order_id"]] = r
inv = 0; tot = Decimal(0); R = {}; M = {}; P = {}; n = 0
for r in seen.values():
    p = price(r["unit_price"])
    if p is None: inv += 1; continue
    q = int(re.match(r"-?\d+", r["qty"].strip()).group()); v = p * q; n += 1
    reg = r["region"].strip().title(); prod = r["product"].strip().capitalize(); m = date(r["date"]).strftime("%Y-%m")
    tot += v; R[reg] = R.get(reg, 0) + v; M[m] = M.get(m, 0) + v; P[prod] = P.get(prod, 0) + v
q2 = lambda x: float(Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP))
json.dump({"total_revenue": q2(tot), "revenue_by_region": {k: q2(v) for k, v in R.items()}, "revenue_by_month": {k: q2(v) for k, v in M.items()},
           "top_3_products": [k for k, _ in sorted(P.items(), key=lambda x: -x[1])[:3]], "duplicates_removed": dup, "invalid_rows": inv, "orders_counted": n}, open("report.json", "w"))

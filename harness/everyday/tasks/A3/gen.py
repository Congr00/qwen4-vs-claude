"""Generates repo/sales.csv (dirty) and hidden/expected.json (truth). Seeded, deterministic."""
import random, json, csv, datetime as dt
from decimal import Decimal, ROUND_HALF_UP
rnd = random.Random(20261210)
REG = {"North": ["North", "north", " NORTH", "North "], "South": ["South", "south", "SOUTH "], "East": ["East", " east"], "West": ["West", "west", "WEST"]}
PROD = {"Kettle": 89, "Toaster": 129, "Blender": 249, "Mixer": 399, "Coffee grinder": 179, "Air fryer": 459, "Scale": 59}
def fmt_date(d):
    k = rnd.randrange(4)
    return [d.isoformat(), d.strftime("%d/%m/%Y"), f"{d.day} {d.strftime('%b')} {d.year}", d.strftime("%Y/%m/%d")][k]
def fmt_price(p):
    k = rnd.randrange(4); s = f"{p:.2f}"; w, f = s.split(".")
    wg = f"{int(w):,}"
    return [s, f"{wg.replace(',', ' ')},{f} zł", f"PLN {wg},{''}".rstrip(",") + f".{f}" if False else f"PLN {wg}.{f}", f"{w},{f}"][k]
def fmt_qty(q):
    return str(q) if rnd.random() < 0.8 else f"{q} pcs"
rows, truth = [], []
oid = 50000
for i in range(2400):
    oid += rnd.randint(1, 3)
    d = dt.date(2026, 1, 1) + dt.timedelta(days=rnd.randrange(334))
    reg = rnd.choice(list(REG)); prod = rnd.choice(list(PROD))
    price = Decimal(PROD[prod]) - Decimal(rnd.choice([0, 0, 0, 5, 10])) + Decimal(rnd.choice(["0.00", "0.99", "0.49"]))
    q = rnd.randint(1, 6)
    if rnd.random() < 0.04: q = -rnd.randint(1, 2)  # refund
    r = {"order_id": str(oid), "date": fmt_date(d), "region": rnd.choice(REG[reg]), "product": prod if rnd.random() < 0.9 else f" {prod.lower()}",
         "qty": fmt_qty(q) if q > 0 else str(q), "unit_price": fmt_price(price)}
    valid = True
    if rnd.random() < 0.025: r["unit_price"] = rnd.choice(["", "n/a", "?"]); valid = False
    rows.append(r)
    if valid: truth.append((oid, d, reg, prod, q, price))
    if rnd.random() < 0.05:  # exact duplicate export line
        rows.append(dict(r))
# shuffle a bit (exports are not sorted)
rnd.shuffle(rows)
with open("repo/sales.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
q2 = lambda x: float(Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP))
tot = Decimal(0); byr = {}; bym = {}; byp = {}
for oid, d, reg, prod, q, price in truth:
    v = price * q; tot += v
    byr[reg] = byr.get(reg, 0) + v; m = d.strftime("%Y-%m"); bym[m] = bym.get(m, 0) + v; byp[prod] = byp.get(prod, 0) + v
n_rows = len(rows); n_dup = n_rows - len({r["order_id"] for r in rows})
n_invalid = sum(1 for r in {r["order_id"]: r for r in rows}.values() if r["unit_price"] in ("", "n/a", "?"))
exp = {"total_revenue": q2(tot), "revenue_by_region": {k: q2(v) for k, v in sorted(byr.items())},
       "revenue_by_month": {k: q2(v) for k, v in sorted(bym.items())},
       "top_3_products": [k for k, _ in sorted(byp.items(), key=lambda x: -x[1])[:3]],
       "duplicates_removed": n_dup, "invalid_rows": n_invalid, "orders_counted": len(truth)}
json.dump(exp, open("hidden/expected.json", "w"), indent=2)
print(json.dumps(exp)[:600]); print(rows[:4])

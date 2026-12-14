"""A1 checker: python3 check.py <task dir>. Prints JSON {checks: {...}, score}."""
import sys, json, os, random, subprocess, hashlib, importlib
from decimal import Decimal, ROUND_HALF_UP
D = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); PY = "$HOME/llm/agent-test/venv/bin/python"
c = {}
def h(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
c["tests_unchanged"] = h(f"{D}/tests/test_invoice.py") == h(f"{HERE}/repo/tests/test_invoice.py")
c["visible_tests_pass"] = subprocess.run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=D, capture_output=True).returncode == 0
c["format_untouched_behaviour"] = True
R = {"standard": Decimal("0.23"), "reduced": Decimal("0.08"), "super_reduced": Decimal("0.05"), "zero": Decimal("0")}
def ref_line(p, q, r): return (Decimal(p) * q * (1 + R[r])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
sys.path.insert(0, D)
try:
    inv = importlib.import_module("invoicer")
    for a, s in [(1234.5, "1 234,50 zł"), (0, "0,00 zł"), (-12.3, "-12,30 zł"), (1000000, "1 000 000,00 zł"), (Decimal("57.33"), "57,33 zł"), (0.5, "0,50 zł")]:
        if inv.format_money(a) != s: c["format_untouched_behaviour"] = False
    rnd = random.Random(7); bad_line = bad_inv = 0
    for _ in range(3000):
        p = f"{rnd.randint(0, 400)}.{rnd.randint(0, 99):02d}"; q = rnd.randint(1, 9); r = rnd.choice(list(R))
        if Decimal(str(inv.line_total(p, q, r))).quantize(Decimal("0.01")) != ref_line(p, q, r): bad_line += 1
    for _ in range(500):
        lines = [{"price": f"{rnd.randint(0, 300)}.{rnd.choice([5, 15, 25, 45, 50, 75, 85, 95, rnd.randint(0, 99)]):02d}", "qty": str(rnd.randint(1, 5)), "rate": rnd.choice(list(R))} for _ in range(rnd.randint(1, 12))]
        exp = sum((ref_line(l["price"], int(l["qty"]), l["rate"]) for l in lines), Decimal(0))
        if Decimal(str(inv.invoice_total(lines))).quantize(Decimal("0.01")) != exp: bad_inv += 1
    c["line_totals_exact"] = bad_line == 0; c["invoice_totals_exact"] = bad_inv == 0
    c["_mismatches"] = f"{bad_line}/3000 lines, {bad_inv}/500 invoices"
except Exception as e:
    c["line_totals_exact"] = c["invoice_totals_exact"] = False; c["_error"] = repr(e)[:300]
keys = [k for k in c if not k.startswith("_")]
print(json.dumps({"task": "A1", "checks": c, "score": round(sum(bool(c[k]) for k in keys) / len(keys), 3)}))

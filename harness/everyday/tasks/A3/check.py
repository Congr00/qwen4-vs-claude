"""A3 checker: python3 check.py <task dir>."""
import sys, json, os
D = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))
exp = json.load(open(f"{HERE}/hidden/expected.json")); c = {}
try: got = json.load(open(f"{D}/report.json"))
except Exception as e:
    print(json.dumps({"task": "A3", "checks": {"report_exists": False, "_error": repr(e)[:200]}, "score": 0})); sys.exit()
near = lambda a, b: isinstance(a, (int, float)) and abs(a - b) <= 0.011
c["total_revenue"] = near(got.get("total_revenue"), exp["total_revenue"])
gr = got.get("revenue_by_region") or {}
c["revenue_by_region"] = set(gr) == set(exp["revenue_by_region"]) and all(near(gr[k], v) for k, v in exp["revenue_by_region"].items())
gm = got.get("revenue_by_month") or {}
c["revenue_by_month"] = set(gm) == set(exp["revenue_by_month"]) and all(near(gm[k], v) for k, v in exp["revenue_by_month"].items())
c["top_3_products"] = got.get("top_3_products") == exp["top_3_products"]
for k in ("duplicates_removed", "invalid_rows", "orders_counted"): c[k] = got.get(k) == exp[k]
c["_got_total"] = got.get("total_revenue"); c["_exp_total"] = exp["total_revenue"]
keys = [k for k in c if not k.startswith("_")]
print(json.dumps({"task": "A3", "checks": c, "score": round(sum(bool(c[k]) for k in keys) / len(keys), 3)}))

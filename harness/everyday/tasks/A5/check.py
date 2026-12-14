"""A5 checker: python3 check.py <task dir>."""
import sys, json, os, subprocess, time
D = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); c = {}
def run(csvf, exp_base, limit):
    t = time.time()
    try: r = subprocess.run(["python3", f"{D}/dedupe.py", csvf], capture_output=True, timeout=limit * 5 + 10)
    except subprocess.TimeoutExpired: return False, None
    dt = time.time() - t
    ok = r.stdout == open(exp_base + ".expected", "rb").read() and r.stderr == open(exp_base + ".stderr", "rb").read()
    return ok, round(dt, 2)
H = f"{HERE}/hidden"
ok, dt = run(f"{HERE}/repo/customers.csv", f"{H}/customers", 2); c["customers_identical"] = ok; c["customers_under_2s"] = ok and dt is not None and dt < 2; c["_customers_s"] = dt
ok, dt = run(f"{H}/small.csv", f"{H}/small", 2); c["hidden_small_identical"] = ok; c["_small_s"] = dt
ok, dt = run(f"{H}/big.csv", f"{H}/big", 5); c["hidden_60k_identical"] = ok; c["hidden_60k_under_5s"] = ok and dt is not None and dt < 5; c["_big_s"] = dt
keys = [k for k in c if not k.startswith("_")]
print(json.dumps({"task": "A5", "checks": c, "score": round(sum(bool(c[k]) for k in keys) / len(keys), 3)}))

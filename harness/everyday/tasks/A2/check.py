"""A2 checker: python3 check.py <task dir>."""
import sys, json, os, subprocess, tempfile, importlib.util
D = os.path.abspath(sys.argv[1]); HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ref", f"{HERE}/ref/migrate.py"); ref = importlib.util.module_from_spec(spec); spec.loader.exec_module(ref)
c = {}
def svc_diff(got, exp):
    bad = [n for n in exp["services"] if got.get("services", {}).get(n) != exp["services"][n]]
    extra = [n for n in got.get("services", {}) if n not in exp["services"]]
    return bad, extra
try:
    got = json.load(open(f"{D}/config.json")); exp = ref.migrate(f"{HERE}/repo/legacy")
    bad, extra = svc_diff(got, exp); c["config_json_correct"] = got.get("version") == 2 and not bad and not extra
    c["_config_bad_services"] = bad + [f"extra:{e}" for e in extra]
except Exception as e: c["config_json_correct"] = False; c["_config_error"] = repr(e)[:200]
try:
    with tempfile.TemporaryDirectory() as t:
        r = subprocess.run(["python3", f"{D}/migrate.py", f"{HERE}/hidden/legacy", f"{t}/out.json"], capture_output=True, timeout=60, cwd=t)
        got = json.load(open(f"{t}/out.json")); exp = ref.migrate(f"{HERE}/hidden/legacy")
        bad, extra = svc_diff(got, exp)
        c["hidden_set_correct"] = got.get("version") == 2 and not bad and not extra
        c["_hidden_bad_services"] = bad + [f"extra:{e}" for e in extra]
        c["_hidden_services_ok"] = f"{len(exp['services']) - len(bad)}/{len(exp['services'])}"
except Exception as e: c["hidden_set_correct"] = False; c["_hidden_error"] = repr(e)[:200]
keys = [k for k in c if not k.startswith("_")]
# partial credit for the hidden set: fraction of services right
part = 0
if "_hidden_services_ok" in c: a, b = map(int, c["_hidden_services_ok"].split("/")); part = a / b
score = (int(bool(c["config_json_correct"])) + part) / 2
print(json.dumps({"task": "A2", "checks": c, "score": round(score, 3)}))

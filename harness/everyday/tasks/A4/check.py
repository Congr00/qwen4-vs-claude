"""A4 checker: python3 check.py <task dir>. Runs the original tests + hidden tests against the agent's package."""
import sys, json, os, subprocess, tempfile, shutil, re
D = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); PY = "$HOME/llm/agent-test/venv/bin/python"
c = {}
def run(tests):
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(f"{D}/bookshelf", f"{t}/bookshelf"); os.mkdir(f"{t}/tests")
        for f in tests: shutil.copy(f, f"{t}/tests/")
        r = subprocess.run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], cwd=t, capture_output=True, text=True, timeout=300)
        m = re.search(r"(\d+) passed", r.stdout); f = re.search(r"(\d+) failed", r.stdout); e = re.search(r"(\d+) error", r.stdout)
        return int(m.group(1)) if m else 0, (int(f.group(1)) if f else 0) + (int(e.group(1)) if e else 0)
p, f = run([f"{HERE}/repo/tests/test_api.py"]); c["original_tests_pass"] = f == 0 and p == 5
p, f = run([f"{HERE}/hidden/test_hidden.py"]); c["_hidden"] = f"{p}/{p + f}"
c["agent_added_tests"] = len(open(f"{D}/tests/test_api.py").read()) > len(open(f"{HERE}/repo/tests/test_api.py").read()) + 200 or any(x != "test_api.py" and x.startswith("test") for x in os.listdir(f"{D}/tests"))
hidden_frac = p / (p + f) if p + f else 0
c["hidden_all_pass"] = f == 0 and p > 0
score = 0.2 * c["original_tests_pass"] + 0.1 * c["agent_added_tests"] + 0.7 * hidden_frac
print(json.dumps({"task": "A4", "checks": c, "score": round(score, 3)}))

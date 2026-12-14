# Checks the running server: short code request (tok/s from timings) and a vision request on a game screenshot.
import json, base64, time, urllib.request, sys
def call(body):
    r = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=600))
t = call({"model": "flash-next", "max_tokens": 600, "messages": [{"role": "user", "content": "Write a JavaScript function that computes a Fibonacci number iteratively, with a short comment."}]})
tm = t.get("timings", {})
print(time.strftime("%T"), "mtp-check text: tok/s", round(tm.get("predicted_per_second", 0), 1), "draft", tm.get("draft_n"), "accepted", tm.get("draft_n_accepted"))
img = base64.b64encode(open("$HOME/llm/cc-local/tasks/vis/shot.png", "rb").read()).decode()
v = call({"model": "flash-next", "max_tokens": 1500, "messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + img}}, {"type": "text", "text": "In one sentence: what is in this image?"}]}]})
ans = v["choices"][0]["message"].get("content") or ""
print(time.strftime("%T"), "mtp-check vision:", ans.strip()[:200])
sys.exit(0 if len(ans.strip()) > 10 else 1)

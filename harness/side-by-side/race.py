#!/usr/bin/env python3
# race.py out.json : same prompt streamed at once to Sonnet 5.5 (API) and local Qwen4 (:8080), records each text delta with its time
import json, sys, time, threading, urllib.request
PROMPT = ("Napisz w Pythonie funkcję parse_duration(s), która zamienia napisy typu '1h30m', '45s', '2h5m10s' na liczbę sekund, "
          "z obsługą błędów, a pod nią krótkie wyjaśnienie i trzy testy pytest. Odpowiedz zwięźle.")
KEY = open('$HOME/llm/swe/keys/anthropic.key').read().strip()
T0 = None; res = {}
def run(name, url, headers, model):
    body = json.dumps({"model": model, "max_tokens": 1500, "stream": True,
                       "messages": [{"role": "user", "content": PROMPT}]}).encode()
    req = urllib.request.Request(url, body, {"content-type": "application/json", "anthropic-version": "2023-06-01", **headers})
    ev = []; usage = {}
    with urllib.request.urlopen(req, timeout=600) as r:
        for line in r:
            line = line.decode().strip()
            if not line.startswith("data:"): continue
            d = json.loads(line[5:])
            if d.get("type") == "content_block_delta" and d["delta"].get("type") == "text_delta":
                ev.append([round(time.time() - T0, 3), d["delta"]["text"]])
            if d.get("type") == "message_delta": usage.update(d.get("usage", {}))
            if d.get("type") == "message_start": usage.update(d["message"].get("usage", {}))
    res[name] = {"events": ev, "usage": usage, "end": round(time.time() - T0, 3)}
jobs = [("sonnet", "https://api.anthropic.com/v1/messages", {"x-api-key": KEY}, "claude-sonnet-5-5"),
        ("qwen", "http://127.0.0.1:8080/v1/messages", {"x-api-key": "local"}, "flash-next")]
T0 = time.time()
th = [threading.Thread(target=run, args=j) for j in jobs]; [t.start() for t in th]; [t.join() for t in th]
res["prompt"] = PROMPT
json.dump(res, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
for n in ("sonnet", "qwen"):
    r = res[n]; print(n, "first", r["events"][0][0] if r["events"] else None, "end", r["end"], "out_tokens", r["usage"].get("output_tokens"))

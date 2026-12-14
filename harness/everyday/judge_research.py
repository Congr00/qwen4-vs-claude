"""judge_research.py <run dir> <R id>: grades answer.md against the answer key with Claude Sonnet 5.5 as judge.
Cited URLs are read from the shared fetch cache (fetched now with bin/fetch if the agent never opened them).
Writes <run dir>.judge.json. The API key is read from ~/llm/swe/keys/anthropic.key and never printed."""
import sys, os, json, re, hashlib, subprocess, urllib.request
D, RID = sys.argv[1].rstrip("/"), sys.argv[2]
H = os.path.expanduser("~/llm/cc-local"); KEY = open(os.path.expanduser("~/llm/swe/keys/anthropic.key")).read().strip()
q = {x["id"]: x for x in json.load(open(f"{H}/agentbench/research-questions.json"))}[RID]
ans = open(f"{D}/answer.md").read() if os.path.exists(f"{D}/answer.md") else ""
urls = list(dict.fromkeys(re.findall(r"https?://[^\s)\]>\"'`]+", ans)))[:6]
pages = []
for u in urls:
    u = u.rstrip(".,;")
    f = f"{H}/webcache/pages/{hashlib.sha1(u.encode()).hexdigest()}.txt"
    if not os.path.exists(f): subprocess.run([f"{H}/bin/fetch", u, "--max", "1"], capture_output=True, timeout=60)
    txt = open(f).read() if os.path.exists(f) else "(could not be fetched)"
    pages.append(f"=== {u}\n{txt[:14000]}")
prompt = f"""You grade a web-research answer against an answer key. Be strict and literal.

QUESTION: {q['question']}
QUESTION TYPE: {q['type']}
ANSWER KEY: {q['answer']}
ACCEPT: {json.dumps(q.get('accept', []))}
REJECT (known wrong answers): {json.dumps(q.get('reject', []))}

THE AGENT'S answer.md:
<<<
{ans or '(no answer.md was written)'}
>>>

TEXT OF THE PAGES THE AGENT CITED (from our fetch cache; may be truncated):
{chr(10).join(pages) or '(no URLs cited)'}

Return only JSON:
{{"correct": "yes" | "partial" | "no" | "unknown",   // yes = all parts of the key right; partial = some parts right; unknown = agent said it could not find it
 "false_premise_detected": true | false | null,       // null for multi-hop questions
 "wrong_claims": [short strings],                     // factual claims in answer.md that contradict the key or the cited pages
 "citations": [{{"url": "...", "supports": "yes" | "partly" | "no" | "unreachable"}}],  // does the page text support the facts the agent attributes to it
 "comment": "one sentence"}}"""
body = {"model": "claude-sonnet-5-5", "max_tokens": 1500, "messages": [{"role": "user", "content": prompt}]}
r = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(body).encode(),
    {"x-api-key": KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"})
out = json.load(urllib.request.urlopen(r, timeout=300))
txt = "".join(c.get("text", "") for c in out["content"])
m = re.search(r"\{.*\}", txt, re.S)
res = json.loads(m.group()) if m else {"error": txt[:500]}
res.update({"id": RID, "answer_line": next((l for l in ans.splitlines() if l.startswith("ANSWER")), ""), "n_urls": len(urls),
            "judge_tokens": out.get("usage")})
json.dump(res, open(f"{D}.judge.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps({k: res.get(k) for k in ("id", "correct", "false_premise_detected", "wrong_claims", "answer_line")}, ensure_ascii=False))

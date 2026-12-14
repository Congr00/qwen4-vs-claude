#!/bin/bash
# bench-run.sh <local|haiku|sonnet> <A1..A6|R1..R10> <rep>: one run in the Claude Code sandbox, then the checker.
# Results: ~/llm/cc-local/tasks/bench/<who>-<id>-r<rep>/ (work dir), .jsonl (stream), .check.json (A tasks), bench.log
W=$1; ID=$2; R=$3; cd ~/llm/cc-local; B=agentbench; O=tasks/bench; mkdir -p $O
D=$O/$W-$ID-r$R; rm -rf "$D" "$D.jsonl" "$D.check.json"
case $ID in
  A*) cp -r $B/tasks/$ID/repo "$D"; P=$B/tasks/$ID/prompt.txt; LIM=1800 ;;
  R*) mkdir -p "$D"; P=$O/$ID.prompt; LIM=900
      python3 - "$ID" > "$P" <<'PY'
import json, sys
q = {x["id"]: x for x in json.load(open("agentbench/research-questions.json"))}[sys.argv[1]]
print(f"""Answer this question by researching the web: {q['question']}

The only way to reach the web is through two shell commands: `search "query"` (web search, prints titles, URLs and snippets) and `fetch URL [--offset N]` (prints the page as plain text, 12000 characters at a time).
Write your result to answer.md in the current directory:
- first line: `ANSWER: <short answer>`
- then 2-5 sentences on how you got it,
- then `Sources:` with the URLs that support each fact.
If the question contains a false assumption, say so in the answer instead of answering as if it were true. If you cannot find the answer, write `ANSWER: unknown` rather than guessing.""")
PY
  ;;
esac
s=$(date +%s); NOWEB=1 timeout $LIM ./run-claude-sandboxed.sh "$D" "$P" "$D.jsonl" "$W"; rc=$?
case $ID in A*) A=""; [ $ID = A6 ] && A="$D.jsonl"; timeout 900 python3 $B/tasks/$ID/check.py "$D" $A > "$D.check.json" 2>&1;;
  R*) timeout 600 python3 $B/judge_research.py "$D" $ID > "$D.check.json" 2>&1;; esac
echo "$(date '+%F %T') $W-$ID-r$R rc=$rc seconds=$(( $(date +%s)-s )) $(head -c 400 "$D.check.json" 2>/dev/null | grep -o '"score": [0-9.]*\|"correct": "[a-z]*"')" | tee -a $O/bench.log

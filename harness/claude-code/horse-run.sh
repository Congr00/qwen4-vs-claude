#!/bin/bash
# horse-run.sh <local|haiku|sonnet> <rep>: one run of the 3D horse task (horse.prompt), the one-line prompt from the Code Report horse test, nothing else provided; hard limit 60 min.
W=$1; R=$2; cd ~/llm/cc-local; D=tasks/horse-$W-r$R; rm -rf "$D"; mkdir -p "$D"
s=$(date +%s); timeout 3600 ./run-claude-sandboxed.sh "$D" horse.prompt "$D.jsonl" "$W"; rc=$?
echo "$(date +%T) horse-$W-r$R rc=$rc seconds=$(( $(date +%s)-s ))" | tee -a tasks/horse-runs.log

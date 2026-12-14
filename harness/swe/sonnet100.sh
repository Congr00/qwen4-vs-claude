#!/bin/bash
# sonnet100.sh <ids file> <out root> [batch size] [workers]: mini-SWE-agent with Sonnet 5.5 in batches; each batch is graded
# right away (swe_eval.sh) and its Docker images are removed afterwards (root disk has ~65 GB free).
set -u
IDS=$1; OUT=$2; BS=${3:-20}; W=${4:-4}
cd ~/llm/swe; mkdir -p "$OUT"
export ANTHROPIC_API_KEY=$(cat keys/anthropic.key) MSWEA_GLOBAL_COST_LIMIT=${COST_CAP:-15}
mapfile -t ALL < "$IDS"; n=${#ALL[@]}; b=0
for ((i=0; i<n; i+=BS)); do
  until [ $(df --output=avail -BG / | tail -1 | tr -dc 0-9) -ge 30 ]; do echo "$(date +%T) disk < 30 GB, waiting"; sleep 120; done   # shared with the Qwen run
  b=$((b+1)); d="$OUT/b$(printf %02d $b)"; mkdir -p "$d"
  batch=("${ALL[@]:i:BS}"); flt="^($(IFS="|"; echo "${batch[*]}"))$"
  echo "$(date +%T) batch $b: ${#batch[@]} tasks"
  venv/bin/mini-extra swebench --subset verified --split test --filter "$flt" -o "$d" -w "$W" \
    -c swebench.yaml -c sonnet.yaml --environment-class docker > "$d/run.log" 2>&1
  docker ps -aq --filter name=minisweagent- | xargs -r docker rm -f >/dev/null
  echo "$(date +%T) batch $b agent done, grading"
  sh ~/llm/scripts/swe_eval.sh "$d" | tail -1
  for id in "${batch[@]}"; do
    grep -qx "$id" ids25.txt && continue   # keep the pilot images
    docker rmi -f "swebench/sweb.eval.x86_64.${id//__/_1776_}:latest" >/dev/null 2>&1
  done
  docker image prune -f >/dev/null; df -h / | tail -1
done
echo "$(date +%T) all done"

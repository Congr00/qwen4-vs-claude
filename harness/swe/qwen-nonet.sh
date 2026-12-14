#!/bin/bash
# qwen-nonet.sh <ids file> <out root> [batch size] [workers]: like qwen100.sh, but task containers run with --network none (local128-nonet.yaml) and the server takes EXTRA flags (MTP).
# on SWE-bench Verified, same settings as the pilot (local128.yaml: 128k per task, step 150, 3600 s, temp 0.6).
# - GPU under ~/llm/gpu.lock (Pearl miner yields), memory waited for under the lock (gpuwait.sh).
# - Quiet hours 00:00-09:00: no new batch starts after LAST_HOUR:00; the server stops and the lock is released until 09:00.
# - Each batch is graded in the background (CPU) and its Docker images removed afterwards, except the pilot ids (ids25.txt).
# - Batches with a finished eval/ report are skipped, so the script can simply be started again after a stop.
set -u
IDS=$1; OUT=$(realpath -m "$2"); BS=${3:-10}; W=${4:-2}
LAST_HOUR=${LAST_HOUR:-23}; NCMOE=${NCMOE:-36}; KV=${KV:-}   # KV="-ctk q8_0 -ctv q8_0" if f16 does not fit
M=/mnt/SSD1/models/llm/qwen4-35b-a3b; BIN=~/llm/llama.cpp-qwen4/build/bin
CTX=$((131072 * W))
cd ~/llm/swe; mkdir -p "$OUT"
export PATH=/opt/cuda/bin:$PATH MSWEA_COST_TRACKING=ignore_errors
mapfile -t ALL < "$IDS"; n=${#ALL[@]}
SRV=

health() { curl -s -m 3 http://127.0.0.1:8080/health | grep -q '"ok"'; }
stop_server() { [ -n "$SRV" ] && kill "$SRV" 2>/dev/null && wait "$SRV" 2>/dev/null; SRV=; sleep 4; }
start_server() {
  health && { echo "port 8080 busy (someone else's server), not touching it"; exit 1; }
  $BIN/llama-server -m $M/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf \
    --ple $M/engram/Qwen4-35B-A3B-engram-IQ4_NL.gguf_file -lzm on -ot per_layer_token_embd=CPU \
    -ngl 99 --n-cpu-moe $NCMOE -ub 512 $KV ${EXTRA:-} --jinja -fa on -t 12 -c $CTX -np $W -lm mmap \
    --host 127.0.0.1 --port 8080 --alias flash-next >> "$OUT/server.log" 2>&1 &
  SRV=$!
  local k; for k in $(seq 300); do health && { nvidia-smi --query-gpu=memory.used --format=csv,noheader | sed 's/^/vram /'; return 0; }
    kill -0 $SRV 2>/dev/null || { echo "server died (see server.log)"; SRV=; return 1; }; sleep 3; done
  echo "server not up in 900 s"; stop_server; return 1
}
grade() {  # background: score one batch, then drop its images
  local d=$1; shift
  sh ~/llm/scripts/swe_eval.sh "$d" | tail -1 | sed "s|^|$(basename $d) |"
  for id in "$@"; do grep -qx "$id" ids25.txt && continue
    docker rmi -f "swebench/sweb.eval.x86_64.${id//__/_1776_}:latest" >/dev/null 2>&1; done
  docker image prune -f >/dev/null
}
trap 'stop_server; exit 1' INT TERM

i=0; b=0
while (( i < n )); do
  h=$((10#$(date +%H)))
  if [ "${QUIET:-0}" = 1 ] && (( h < 9 || h >= LAST_HOUR )); then   # quiet hours (off by default since 2026-12-09, QUIET=1 turns them on)
    stop_server; flock -u 9 2>/dev/null; exec 9>&-
    echo "$(date '+%F %T') quiet hours, waiting until 09:00"
    until (( 10#$(date +%H) >= 9 && 10#$(date +%H) < LAST_HOUR )); do sleep 300; done
  fi
  if [ -z "$SRV" ]; then
    exec 9>~/llm/gpu.lock; echo "$(date +%T) waiting for gpu.lock"; flock 9
    ~/llm/tts/gpuwait.sh ${NEED:-9500} true || { sleep 60; continue; }
    start_server || exit 1
  fi
  b=$((b+1)); d="$OUT/b$(printf %02d $b)"; batch=("${ALL[@]:i:BS}"); i=$((i+BS))
  if ls "$d"/eval/*.json 2>/dev/null | grep -qv fixed_ids; then echo "batch $b already graded, skipping"; continue; fi
  mkdir -p "$d"; flt="^($(IFS="|"; echo "${batch[*]}"))$"
  echo "$(date +%T) batch $b: ${#batch[@]} tasks"
  venv/bin/mini-extra swebench --subset verified --split test --filter "$flt" -o "$d" -w "$W" \
    -c swebench.yaml -c local128.yaml -c local128-nonet.yaml --environment-class docker > "$d/run.log" 2>&1
  docker ps -aq --filter name=minisweagent- | xargs -r docker rm -f >/dev/null
  echo "$(date +%T) batch $b agent done, grading in background; $(df -h / | tail -1 | awk '{print $4}') free"
  grade "$d" "${batch[@]}" &
done
stop_server; flock -u 9 2>/dev/null
wait; echo "$(date '+%F %T') all done"

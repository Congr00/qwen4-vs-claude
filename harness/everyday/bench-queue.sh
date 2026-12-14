#!/bin/bash
# horse-mtp.sh: API horses (Haiku, Sonnet) start now; after game-all.sh ends, our Qwen4 server is restarted with MTP
# (built-in nextn layer, --spec-type draft-mtp --spec-draft-n-max 1), checked (speed + vision), then Qwen horses x2,
# then our server is stopped so the miner resumes. Falls back to the plain server if MTP does not load.
cd ~/llm/cc-local
log(){ echo "$(date +%T) $*" | tee -a tasks/bench/bench.log; }
ours(){ for p in $(pgrep -x llama-server); do ps -o args= -p $p | grep -q "alias flash-next" && ps -o args= -p $p | grep -q qwen4-35b-a3b/UD && echo $p; done; }
stop_ours(){ P=$(ours); [ -n "$P" ] && kill $P; for i in $(seq 60); do [ -z "$(ours)" ] && return; sleep 2; done; }
start(){ # $1 ncmoe, $2 extra args
  log "starting server ncmoe=$1 extra='$2'"
  NCMOE=$1 EXTRA="$2" setsid nohup ./serve-qwen4.sh >/dev/null 2>&1 < /dev/null &
  for i in $(seq 200); do sleep 3
    curl -sf http://127.0.0.1:8080/health >/dev/null && { log "server up after $((i*3)) s"; return 0; }
    [ $i -gt 10 ] && [ -z "$(ours)" ] && ! pgrep -f "^/bin/bash ./serve-qwen4.sh" >/dev/null && { log "server died: $(tail -2 server.log | tr '\n' ' ' | cut -c1-200)"; return 1; }
  done; return 1; }
# bench-queue.sh "<items>" "<reps>": API models run alongside (each model in sequence), Qwen4 (MTP, ncmoe 41) runs its
# items in sequence on the local server; the server is stopped at the end so the miner resumes.
ITEMS=$1; REPS=$2; mkdir -p tasks/bench
PIDS=(); for M in ${MODELS-haiku sonnet}; do ( for r in $REPS; do for i in $ITEMS; do ./bench-run.sh $M $i $r; done; done ) & PIDS+=($!); done
log "bench queue: items '$ITEMS' reps '$REPS'"
stop_ours
if start 41 "--spec-type draft-mtp --spec-draft-n-max 1" && python3 mtp-check.py >> tasks/bench/bench.log 2>&1; then log "MTP on"; else log "MTP failed, plain"; stop_ours; start 39 ""; fi
for r in $REPS; do for i in $ITEMS; do ./bench-run.sh local $i $r; done; done
wait "${PIDS[@]}"; stop_ours; log "bench queue done, Qwen4 server stopped"

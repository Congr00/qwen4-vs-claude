#!/bin/bash
# horse-mtp.sh: API horses (Haiku, Sonnet) start now; after game-all.sh ends, our Qwen4 server is restarted with MTP
# (built-in nextn layer, --spec-type draft-mtp --spec-draft-n-max 1), checked (speed + vision), then Qwen horses x2,
# then our server is stopped so the miner resumes. Falls back to the plain server if MTP does not load.
cd ~/llm/cc-local
log(){ echo "$(date +%T) $*" | tee -a tasks/horse-runs.log; }
ours(){ for p in $(pgrep -x llama-server); do ps -o args= -p $p | grep -q "alias flash-next" && ps -o args= -p $p | grep -q qwen4-35b-a3b/UD && echo $p; done; }
stop_ours(){ P=$(ours); [ -n "$P" ] && kill $P; for i in $(seq 60); do [ -z "$(ours)" ] && return; sleep 2; done; }
start(){ # $1 ncmoe, $2 extra args
  log "starting server ncmoe=$1 extra='$2'"
  NCMOE=$1 EXTRA="$2" setsid nohup ./serve-qwen4.sh >/dev/null 2>&1 < /dev/null &
  for i in $(seq 200); do sleep 3
    curl -sf http://127.0.0.1:8080/health >/dev/null && { log "server up after $((i*3)) s"; return 0; }
    [ $i -gt 10 ] && [ -z "$(ours)" ] && ! pgrep -f "^/bin/bash ./serve-qwen4.sh" >/dev/null && { log "server died: $(tail -2 server.log | tr '\n' ' ' | cut -c1-200)"; return 1; }
  done; return 1; }
# horse-mtp2.sh (11:05 fix): the first run's vision check used a deleted screenshot; MTP itself worked at ncmoe 41.
log "restart for Qwen horses with MTP (ncmoe 41)"
stop_ours
MTP="--spec-type draft-mtp --spec-draft-n-max 1"
if start 41 "$MTP" && python3 mtp-check.py >> tasks/horse-runs.log 2>&1; then log "MTP on"; else log "MTP check failed, plain server"; stop_ours; start 39 ""; fi
./horse-run.sh local 1; ./horse-run.sh local 2
log "all horse runs done"; stop_ours; log "Qwen4 server stopped"

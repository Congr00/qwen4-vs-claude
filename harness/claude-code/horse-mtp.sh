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

(./horse-run.sh haiku 1; ./horse-run.sh haiku 2) &
(./horse-run.sh sonnet 1; ./horse-run.sh sonnet 2) &
while pgrep -f "^/bin/bash ./game-all.sh" >/dev/null; do sleep 20; done
log "game runs finished, restarting Qwen4 with MTP"
stop_ours
MTP="--spec-type draft-mtp --spec-draft-n-max 1"; ok=0
for n in 39 41 43; do start $n "$MTP" && python3 mtp-check.py >> tasks/horse-runs.log 2>&1 && { ok=1; break; }; stop_ours; done
[ $ok = 1 ] || { log "MTP failed, plain server"; stop_ours; start 39 ""; }
./horse-run.sh local 1; ./horse-run.sh local 2
wait; log "all horse runs done"
stop_ours; log "Qwen4 server stopped"

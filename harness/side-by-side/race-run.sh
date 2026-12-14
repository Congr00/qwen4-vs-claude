#!/bin/bash
# race-run.sh: start Qwen4 (MTP, ncmoe 41; fallback plain 39), warm it, run race.py twice, stop the server
cd ~/llm/cc-local; source <(sed -n '/^log()/,/^  done; return 1; }/p' horse-mtp2.sh); sed -i 's/x/x/' /dev/null
log(){ echo "$(date +%T) $*" | tee -a tasks/race.log; }
stop_ours
if start 41 "--spec-type draft-mtp --spec-draft-n-max 1"; then log "MTP server"; else stop_ours; start 39 "" || { log "no server"; exit 1; }; fi
curl -s http://127.0.0.1:8080/v1/messages -H 'content-type: application/json' -d '{"model":"flash-next","max_tokens":20,"messages":[{"role":"user","content":"hi"}]}' >/dev/null
python3 race.py tasks/race1.json 2>&1 | tee -a tasks/race.log
python3 race.py tasks/race2.json 2>&1 | tee -a tasks/race.log
stop_ours; log "server stopped"

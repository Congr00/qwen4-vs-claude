#!/bin/bash
# qwen-handover.sh <old pid>: wait until the old qwen100.sh (loop counter bug: server start overwrote $i) reaches quiet hours,
# stop it, and start the fixed qwen100.sh on the ids that have no prediction yet (it waits for 09:00 by itself).
set -u
P=$1; cd ~/llm/swe
until grep -q "quiet hours" runs-qwen100.log || ! kill -0 $P 2>/dev/null; do sleep 60; done
kill $P 2>/dev/null; sleep 5
pkill -f "llama-server.*--alias flash-next.*--port 8080" 2>/dev/null   # only our own server, if the old script left it
sleep 600   # let the last background grading finish
python3 - <<'PY'
import json, glob
done = set()
for f in glob.glob("runs-qwen100/b*/preds.json"): done |= set(json.load(open(f)))
ids = [i for i in open("ids100.txt").read().split() if i not in done]
open("ids100-rest.txt", "w").write("\n".join(ids) + "\n"); print(len(ids), "left:", ids)
PY
echo "$(date '+%F %T') handover: fixed script on ids100-rest.txt" >> runs-qwen100.log
NCMOE=39 exec ./qwen100.sh ids100-rest.txt runs-qwen100/rest 10 2 >> runs-qwen100.log 2>&1

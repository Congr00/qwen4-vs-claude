#!/bin/bash
# agent_cmp.sh <backend: strata|basalt> <ids file> <out dir> [probe]
# Serwer modelu w bwrap bez sieci (most unix-socket), logujacy proxy na 127.0.0.1:8080, mini-SWE-agent (1 worker) w Dockerze --network none. Pod gpu.lock.
set -u
BK=$1; IDS=$2; OUT=$(realpath -m "$3"); MODE=${4:-run}
A=/mnt/SSD1/agentcmp; SOCK=$A/sock/s.sock; mkdir -p $A/sock $OUT; rm -f $SOCK
export PATH=/opt/cuda/bin:$PATH MSWEA_COST_TRACKING=ignore_errors
exec 9>~/llm/gpu.lock; echo "$(date +%T) czekam na gpu.lock"; flock 9
for i in $(seq 90); do
  other=$(nvidia-smi --query-compute-apps=name --format=csv,noheader | grep -v krig-miner)
  [ -n "$other" ] && { echo "INNY PROGRAM NA GPU: $other"; exit 3; }
  [ -z "$(nvidia-smi --query-compute-apps=name --format=csv,noheader)" ] && break; sleep 2
done
case $BK in
 strata) T=/mnt/SSD1/strata-test
   INNER="cd $T; socat UNIX-LISTEN:$SOCK,fork TCP:127.0.0.1:8080 & strata launch --family qwen4-35b-a3b --model compact --context ${CTXK:-128k} --vision off --tune skip --access local --port 8080 --no-tui --yes --drafting dflash2 --thinking ${THINK:-on} > $OUT/server.log 2>&1; sleep 86400"
   ENVX="--setenv STRATA_COMPONENTS_DIR $T/components --setenv PATH $T/ctl/bin:/opt/cuda/bin:/usr/bin:/bin --setenv STRATA_BIND 127.0.0.1 --setenv HOME $T/home";;
 basalt) T=/mnt/SSD1/basalt-test; B=$T/engine/basalt-rtx40-v0.3.6-linux-x64
   INNER="socat UNIX-LISTEN:$SOCK,fork TCP:127.0.0.1:8080 & basalt serve ${PACK:-$T/pack/Qwen4-35B-A3B-NVFP4.basalt} --host 127.0.0.1 --port 8080 --max-context ${CTXN:-131072} --max-running 1 > $OUT/server.log 2>&1"
   ENVX="--setenv PYTHONPATH $T/pydeps --setenv LD_LIBRARY_PATH /opt/cuda/lib64 --setenv PATH $B/bin:/opt/cuda/bin:/usr/bin:/bin --setenv HOME $T/home";;
esac
bwrap --ro-bind / / --dev-bind /dev /dev --proc /proc --tmpfs /home --tmpfs /tmp --bind $T $T --bind $A $A \
  --unshare-net --unshare-pid --unshare-ipc --unshare-uts --die-with-parent $ENVX --chdir $T bash -c "$INNER" &
SP=$!
python3 -I ~/llm/swe/llm_proxy.py $SOCK $OUT/proxy.jsonl 8080 > $OUT/proxy.log 2>&1 &
PP=$!
cleanup() { kill $PP 2>/dev/null; kill $SP 2>/dev/null; sleep 12; docker ps -aq --filter name=minisweagent- | xargs -r docker rm -f >/dev/null 2>&1; echo "$(date +%T) sprzatniete, GPU: $(nvidia-smi --query-gpu=memory.used --format=csv,noheader)"; }
trap cleanup EXIT
for i in $(seq 400); do curl -s -m 3 127.0.0.1:8080/v1/models | grep -q '"id"' && break; kill -0 $SP 2>/dev/null || { echo "serwer padl"; tail -5 $OUT/server.log; exit 1; }; sleep 3; done
echo "$(date +%T) serwer gotowy ($BK), VRAM $(nvidia-smi --query-gpu=memory.used --format=csv,noheader)"
if [ "$MODE" = probe ]; then
  curl -s -m 300 127.0.0.1:8080/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"x","max_tokens":600,"temperature":0.6,"messages":[{"role":"user","content":"List the files in the current directory using the bash tool."}],"tools":[{"type":"function","function":{"name":"bash","description":"Run a bash command","parameters":{"type":"object","properties":{"command":{"type":"string"}},"required":["command"]}}}]}' | python3 -c "
import sys,json; d=json.load(sys.stdin); m=d['choices'][0]['message']; print('finish', d['choices'][0]['finish_reason']); print('tool_calls', json.dumps(m.get('tool_calls'))[:300]); print('content', repr((m.get('content') or '')[:200])); print('reasoning', repr(str(m.get('reasoning_content') or m.get('reasoning') or '')[:120])); print('usage', d.get('usage'))"
  exit 0
fi
cd ~/llm/swe
mapfile -t ALL < "$IDS"; flt="^($(IFS="|"; echo "${ALL[*]}"))$"
echo "$(date +%T) agent: ${#ALL[@]} zadan"; T0=$(date +%s)
venv/bin/mini-extra swebench --subset verified --split test --filter "$flt" -o "$OUT" -w 1 \
  -c swebench.yaml -c local128.yaml -c local128-nonet.yaml --environment-class docker > "$OUT/run.log" 2>&1
echo "$(date +%T) agent koniec po $(( $(date +%s)-T0 )) s; ocena"
sh ~/llm/scripts/swe_eval.sh "$OUT" | tail -1

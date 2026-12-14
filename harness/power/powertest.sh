#!/bin/bash
# powertest.sh: GPU (nvidia-smi) and CPU package (RAPL, sudo) power with Qwen4 served exactly as in the 100-task SWE run
# (-np 2, 2 x 128k, n-cpu-moe 39). Phases: idle with the model loaded, then 2 parallel clients (long prompt + 400 tokens out).
set -u
M=/mnt/SSD1/models/llm/qwen4-35b-a3b; BIN=~/llm/llama.cpp-qwen4/build/bin; O=~/llm/swe/power; mkdir -p $O
export PATH=/opt/cuda/bin:$PATH
exec 9>~/llm/gpu.lock; flock 9; ~/llm/tts/gpuwait.sh 9500 true || exit 1
$BIN/llama-server -m $M/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf \
  --ple $M/engram/Qwen4-35B-A3B-engram-IQ4_NL.gguf_file -lzm on -ot per_layer_token_embd=CPU \
  -ngl 99 --n-cpu-moe 39 -ub 512 --jinja -fa on -t 12 -c 262144 -np 2 -lm mmap \
  --host 127.0.0.1 --port 8080 --alias flash-next > $O/server.log 2>&1 &
S=$!
until curl -s -m 3 127.0.0.1:8080/health | grep -q ok; do kill -0 $S || exit 1; sleep 3; done
sample() {  # sample <phase> <seconds>: one line per second: phase gpu_W cpu_W
  local e0 e1; e0=$(sudo cat /sys/class/powercap/intel-rapl:0/energy_uj)
  for s in $(seq $2); do sleep 1; e1=$(sudo cat /sys/class/powercap/intel-rapl:0/energy_uj)
    echo "$1 $(nvidia-smi --query-gpu=power.draw --format=csv,noheader,nounits) $(( (e1-e0)/1000000 ))"; e0=$e1; done; }
sample idle 40 > $O/samples.txt
python3 - > $O/prompt.json <<'PY'
import json, glob
src = "".join(open(f).read() for f in sorted(glob.glob("$HOME/llm/swe/venv/lib/python3*/site-packages/minisweagent/**/*.py", recursive=True)))[:24000]
print(json.dumps({"model": "flash-next", "max_tokens": 400, "temperature": 0.6, "cache_prompt": False,
  "messages": [{"role": "user", "content": "Review this code and list the three most serious bugs with fixes:\n" + src}]}))
PY
client() { while [ ! -e $O/stop ]; do curl -s -m 600 127.0.0.1:8080/v1/chat/completions -H 'Content-Type: application/json' -d @$O/prompt.json > /dev/null; done; }
rm -f $O/stop; client & C1=$!; client & C2=$!
sample load 240 >> $O/samples.txt
touch $O/stop; wait $C1 $C2; kill $S; wait $S
python3 - $O/samples.txt <<'PY'
import sys, collections
d = collections.defaultdict(list)
for l in open(sys.argv[1]):
    p, g, c = l.split(); d[p].append((float(g), float(c)))
for p, v in d.items():
    v = v[5:] if p == "load" else v
    print(p, "gpu %.0f W, cpu package %.0f W (n=%d)" % (sum(x[0] for x in v)/len(v), sum(x[1] for x in v)/len(v), len(v)))
PY
grep -E "eval time" $O/server.log | tail -4

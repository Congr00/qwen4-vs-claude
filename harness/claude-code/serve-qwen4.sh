#!/bin/bash
# serve-qwen4.sh [ctx] [slots]: Qwen4 35B-A3B on :8080 (alias flash-next) for Claude Code, held under ~/llm/gpu.lock
# (Pearl miner yields) until this script is killed. Default 256k, n-cpu-moe 39, f16 KV (pilot was 128k, 36). Log: ~/llm/cc-local/server.log
# Vision: official mmproj (BF16) on the CPU (--no-mmproj-offload), VRAM is sized for the model alone.
set -u
CTX=${1:-262144}; NP=${2:-1}; NCMOE=${NCMOE:-39}   # 256k (2026-12-10): f16 KV 1280 MiB, needs n-cpu-moe 39 (36 runs out of VRAM)
M=/mnt/SSD1/models/llm/qwen4-35b-a3b; BIN=~/llm/llama.cpp-qwen4/build/bin
export PATH=/opt/cuda/bin:$PATH
exec 9>~/llm/gpu.lock; flock 9; ~/llm/tts/gpuwait.sh 9500 true || exit 1
exec $BIN/llama-server -m $M/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf \
  --ple $M/engram/Qwen4-35B-A3B-engram-IQ4_NL.gguf_file -lzm on -ot per_layer_token_embd=CPU \
  --mmproj /mnt/SSD1/models/llm/qwen4-35b-a3b/mmproj/mmproj-BF16.gguf --no-mmproj-offload \
  -ngl 99 --n-cpu-moe $NCMOE -ub 512 --jinja -fa on -t 12 -c $CTX -np $NP -lm mmap \
  --host 127.0.0.1 --port 8080 --alias flash-next ${EXTRA:-} > ~/llm/cc-local/server.log 2>&1

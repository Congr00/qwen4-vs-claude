# Electricity estimate: Qwen4 35B-A3B on 100 SWE-bench Verified tasks (test PC, 2026-12-10)

Measured (powertest.sh, same server flags as the run: -np 2, 2 x 128k, n-cpu-moe 39; samples.txt):
- idle with model loaded: GPU 20 W, CPU package 44 W
- load (2 parallel clients): GPU 70 W, CPU package 69 W. The GPU is far from its 285 W limit: the MoE experts of 39 layers run on the CPU.

Run (server.log): 9.88 h + 0.86 h = 10.74 h wall, the server was busy 96% of it (10.28 h).

Estimated (not measured; no wall meter):
- rest of the PC (board, 64 GB RAM, SSDs, fans) ~40 W, PSU efficiency ~90%
- at the wall: ~200 W under load, ~115 W idle
- whole PC for the run: 10.28 h x 200 W + 0.46 h x 115 W = ~2.1 kWh
- only the extra over an idle PC: 10.28 h x 85 W = ~0.9 kWh

Cost at 1.10 PLN/kWh (assumed Polish G11 all-in price) and 3.8 PLN/USD (assumed):
- whole PC: ~2.3 PLN = ~0.61 USD; extra only: ~1.0 PLN = ~0.25 USD

| model | resolved | cost | cost per resolved task | time |
|---|---|---|---|---|
| Sonnet 5.5 (API) | 91 | 3.42 USD | 3.8 cents | ~1.5 h |
| Qwen4 (local) | 87 | ~0.25-0.61 USD of electricity | 0.3-0.7 cents | ~10.7 h |
| Haiku 5.5 (API) | 82 | 0.33 USD | 0.4 cents | ~40 min |

Not counted: hardware cost and wear, the Pearl miner's lost earnings during the run, Docker test CPU on top of the measured load.
API costs are litellm list prices, not checked in the Anthropic console.

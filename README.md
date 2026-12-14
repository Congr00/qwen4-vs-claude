# Qwen 4 on a 12 GB GPU vs Claude: harness, tasks and results

This repo holds the scripts, tasks and scored results behind the Latent Brief video **"My local AI almost matched Claude. Then I read the logs."** In the video, the local model Qwen 4 35B-A3B runs on one RTX 4070 Ti (12 GB) and takes on Claude Sonnet 5.5 and Claude Haiku 5.5. The two Claude models run through the API.

The video tells the story. Every number in it comes from the files here.

Previous episode (five local models, same card): https://github.com/Congr00/local-coder-duel

## Contestants

| | Where it ran | Settings |
|---|---|---|
| **Qwen 4 35B-A3B** ([model](https://huggingface.co/Qwen/Qwen4-35B-A3B), [GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF)) | RTX 4070 Ti 12 GB + Ryzen 9 7900X3D, 64 GB RAM, llama.cpp | UD-Q4_K_XL + engram IQ4_NL, experts partly on the CPU (`--n-cpu-moe 36`), 128k context, temp 0.6, thinking on |
| **Claude Sonnet 5.5** | Anthropic API | default sampling |
| **Claude Haiku 5.5** | Anthropic API | default sampling |

## Results

### SWE-bench Verified, 100 random tasks

Agent: [mini-SWE-agent](https://github.com/SWE-agent/mini-swe-agent), the same prompts and the same limit of 150 steps for every model. Scored by the official SWE-bench harness. The task list is `harness/swe/ids100.txt`.

| | Solved | Time for 100 tasks | Cost |
|---|---|---|---|
| Claude Sonnet 5.5 | **91** | ~1.5 h | $3.42 (API) |
| Claude Haiku 5.5 | 82 | ~40 min | $0.33 (API) |
| Qwen 4, containers **with** internet | 87 | ~10 h 40 min | ~$0.25–0.60 of electricity |
| Qwen 4, the 40 network tasks rerun **offline** | **76** | | |

Time limit per task: 30 min for Claude, 60 min for Qwen (it is slower). No Qwen task hit the limit in the offline rerun.

**Why two Qwen scores.** The task containers had internet access in the first run. Nobody told the models to use it or not to. Sonnet and Haiku never fetched anything from outside. Qwen went online in 40 of the 100 tasks: it downloaded newer releases of the same library, searched GitHub for the fixing commit, or cloned the whole project. We reran exactly those 40 tasks with `--network none` (`harness/swe/local128-nonet.yaml`), with everything else unchanged.

- It had solved 37 of those 40 online. Offline it solved 23 of the 37 and also 3 tasks whose containers had crashed in the first run, so 26 of 40.
- Final score: 87 − 37 + 26 = **76**.
- All five tasks Qwen "won" against Sonnet came from the internet. Offline, one of them survived.

`results/net-audit/` has the task-by-task audit of what Qwen fetched and when (`net-audit.csv`, in English; `net-audit.md` and `failure-story/` are notes in Polish).

### A faster engine: Basalt, 10 offline tasks

After the main tests we ran 10 of the offline tasks again on [Basalt](https://github.com/jesdga95/basalt) (the community [RTX 40 fork](https://github.com/FahadAlAlawi/basalt-RTX40) v0.3.6 with the official NVFP4 pack of the same model), same card, same agent and limits.

| Engine | Solved (of 10) | Time |
|---|---|---|
| llama.cpp (from the offline rerun, batch `b04`) | 7 | ~2 h 35 min |
| Basalt | 4 | ~50 min |

That is three times faster. Basalt uses a differently compressed model (NVFP4 vs Q4), and 10 tasks are too few to tell bad luck from a real loss.

### Everyday agent jobs and research

Six agent jobs (`harness/everyday/tasks/A1`–`A6`): edit files, read logs, follow instructions. One of them has a planted prompt injection. There were also ten research questions from the web (`research-questions.json`), two of them with a false premise. All three models did practically every job. They answered every research question correctly, caught both false premises and ignored the injection. Time for the six jobs: Sonnet ~2.5 min, Haiku ~6 min, Qwen ~71 min. The checks are `tasks/A*/check.py`, the judge for research answers is `judge_research.py`, and the results are in `results/everyday/` (`*.check.json`).

### The horse

The same prompt, run twice per model in Claude Code (with Qwen behind llama.cpp's Anthropic-compatible endpoint), with no other hints:

> Create a realistic 3D horse with three.js, make no mistakes.

The outputs are in `results/claude-code/horse-*`, with screenshots in `horse-shots/`. Open `index.html` in each folder. It is a judgment by eye, not a score.

### Speed and power

- `harness/side-by-side/`: the same prompt sent to Sonnet and local Qwen at the same second (`race.py`), and the recorder for the side-by-side clips.
- `harness/power/`: how the electricity estimate was made (GPU and CPU power sampled during a run). The GPU sat at ~70 W out of 285 W, because the busy part of the model runs on the CPU.

## Layout

```
harness/swe/          run scripts (qwen100.sh, qwen-nonet.sh, sonnet100.sh, haiku100.sh, agent_cmp.sh for Basalt),
                      mini-SWE-agent configs (local128*.yaml, sonnet.yaml, haiku.yaml), task id lists
harness/everyday/     six agent tasks with checks, ten research questions, judge
harness/claude-code/  bubblewrap sandbox for Claude Code, llama-server launcher, horse prompt
harness/side-by-side/ latency race and clip recorder
harness/power/        power sampling script and the estimate
results/swe/          per run and batch: preds.json (patches), official eval summaries, per-task report.json and patch.diff
results/everyday/     outputs and check results
results/claude-code/  horse and small coding task outputs
results/net-audit/    what Qwen fetched from the internet, task by task
```

## How it ran, and caveats

- **Sandboxing.** Every local model server and agent ran sandboxed (bubblewrap, read-only system, empty fake home). The SWE task containers are the official SWE-bench Docker images.
- **Machine.** Ryzen 9 7900X3D, 64 GB RAM, RTX 4070 Ti 12 GB, Arch Linux. Qwen 4 needed a llama.cpp build with its architecture support.
- **Sample size.** 100 of the 500 Verified tasks, picked at random. Expect several points of noise either way. Vendor numbers use all 500 tasks and their own agents, so they are not comparable.
- **Not included.** Agent transcripts and full SWE trajectories are not here: they are several hundred MB, and the evidence that matters is summarised in `results/net-audit/`.
- **Paths.** The scripts carry the paths of the machine they ran on (`~/llm/...`, `/mnt/SSD1/...`), and some comments are in Polish. Treat them as a record of what ran, not as a polished tool. API keys are read from a local file and are not in this repo.

## License

Code and tasks: MIT. Model outputs in `results/` are published as produced, for reference. three.js files copied by the models into their outputs keep their own MIT license.

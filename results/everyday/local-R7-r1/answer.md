ANSWER: DeepSeek released the DeepSeek-V4 Preview on April 24, 2026; per its Hugging Face model card, DeepSeek-V4-Flash (284B total parameters) has 13B activated parameters.

I first located the official `deepseek-ai/DeepSeek-V4-Flash` repo via the Hugging Face API (the generic `search` tool returned no results, so I used `fetch` against HF endpoints directly), and its model card states the preview release includes "DeepSeek-V4-Pro with 1.6T parameters (49B activated) and DeepSeek-V4-Flash with 284B parameters (13B activated)", with the download table listing V4-Flash at 284B total / 13B activated. For the release date, DeepSeek's API docs changelog has a "Date: 2026-04-24 — DeepSeek-V4" entry, and the official announcement page ("DeepSeek-V4 Preview Release 2026-04-24") confirms "DeepSeek-V4 Preview is officially live & open-sourced" that day with V4-Flash at 284B total / 13B active params. (The Hugging Face weight repos were uploaded slightly earlier, on April 22, 2026, but DeepSeek's official release date for the V4 Preview is April 24, 2026.)

Sources:
- https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash/raw/main/README.md (284B total / 13B activated params for DeepSeek-V4-Flash)
- https://api-docs.deepseek.com/news/news260424 (DeepSeek-V4 Preview Release, 2026-04-24; V4-Flash 284B total / 13B active)
- https://api-docs.deepseek.com/updates (changelog entry "Date: 2026-04-24 — DeepSeek-V4")
- https://huggingface.co/api/models?author=deepseek-ai&search=V4 (HF repo creation dates, 2026-04-22)
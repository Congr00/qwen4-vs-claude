#!/usr/bin/env bash
# run-claude-sandboxed.sh <task dir> <prompt file> <out.jsonl> [local|haiku|sonnet]
# Claude Code headless (stream-json) in bwrap: read-only system, real $HOME hidden, writable only the task dir and a
# separate fake HOME (own ~/.claude; the owner's login and settings are never touched). Network shared (localhost:8080).
# local = Qwen4 via llama-server Anthropic API on :8080; haiku/sonnet = Anthropic API with ~/llm/swe/keys/anthropic.key.
set -u
RUN=$(readlink -f "$1"); PROMPT=$(readlink -f "$2"); OUT=$3; WHO=${4:-local}
H=$HOME; FAKE=$H/llm/cc-local/home-$WHO; mkdir -p "$FAKE"
E=(--setenv HOME "$H" --setenv PATH $H/llm/cc-local/bin:/usr/bin:/bin --setenv CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC 1 --setenv DISABLE_AUTOUPDATER 1
   --setenv DISABLE_TELEMETRY 1 --setenv DISABLE_ERROR_REPORTING 1 --setenv IS_SANDBOX 1)
case $WHO in
  local) E+=(--setenv ANTHROPIC_BASE_URL http://127.0.0.1:8080 --setenv ANTHROPIC_AUTH_TOKEN local --setenv ANTHROPIC_MODEL flash-next
             --setenv ANTHROPIC_DEFAULT_HAIKU_MODEL flash-next --setenv ANTHROPIC_DEFAULT_SONNET_MODEL flash-next
             --setenv ANTHROPIC_DEFAULT_OPUS_MODEL flash-next --setenv ANTHROPIC_SMALL_FAST_MODEL flash-next
             --setenv CLAUDE_CODE_MAX_CONTEXT_TOKENS ${CTX:-131072} --setenv API_TIMEOUT_MS 3000000 --setenv CLAUDE_CODE_MAX_OUTPUT_TOKENS 32000) ;;
  haiku|sonnet) E+=(--setenv ANTHROPIC_API_KEY "$(cat $H/llm/swe/keys/anthropic.key)" --setenv ANTHROPIC_MODEL "claude-$WHO-5-5"
             --setenv ANTHROPIC_SMALL_FAST_MODEL claude-haiku-5-5) ;;
esac
RC=$(readlink -f /etc/resolv.conf); DNS=(); case "$RC" in /run/*) DNS=(--ro-bind "$RC" "$RC");; esac
exec bwrap --die-with-parent --unshare-pid --unshare-ipc --unshare-uts \
  --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run "${DNS[@]}" \
  --bind "$FAKE" "$H" --ro-bind $H/llm/cc-local/bin $H/llm/cc-local/bin --ro-bind $H/llm/cc-local/shot.js $H/llm/cc-local/shot.js \
  --ro-bind $H/llm/browser-mcp $H/llm/browser-mcp --bind "$RUN" "$RUN" --chdir "$RUN" "${E[@]}" \
  /opt/claude-code/bin/claude -p --output-format stream-json --verbose --dangerously-skip-permissions "$(cat "$PROMPT")" > "$OUT" 2>&1

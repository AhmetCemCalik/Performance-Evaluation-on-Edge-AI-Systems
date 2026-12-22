#!/bin/sh
# Run from the repository root or from the runtime image.
set -eu
. "$(dirname "$0")/profile.sh"
if [ -n "${LLM_PROFILE:-}" ] && [ -n "${LLM_SHA256:-}" ] && [ "$LLM_SHA256" != "$digest" ]; then
    echo "LLM_SHA256 conflicts with the selected profile" >&2
    exit 1
fi
model=${LLM_MODEL_PATH:-${LLM_MODEL_DIR:-llm/models}/$filename}
sha=${LLM_SHA256:-$digest}
threads=${LLM_THREADS:-2}
context=${LLM_CONTEXT:-2048}
slots=${LLM_SLOTS:-1}
port=${LLM_PORT:-18081}
server=${LLM_BINARY:-llama-server}
for value in "$threads" "$context" "$slots" "$port"; do
    case "$value" in ''|0*|*[!0-9]*) echo "Expected a positive integer" >&2; exit 1;; esac
done
[ "$context" -le 131072 ] && [ "$slots" -le 16 ] && [ "$threads" -le 256 ] &&
    [ "$port" -le 65535 ] && [ "$((context % (256 * slots)))" -eq 0 ] || {
    echo "Invalid size, slot count, threads or port. Use a multiple of 256 tokens per slot." >&2
    exit 1
}
verify() {
    [ -s "$1" ] || { echo "Missing GGUF at $1" >&2; exit 1; }
    if command -v sha256sum >/dev/null; then
        actual=$(sha256sum "$1")
    else
        actual=$(shasum -a 256 "$1")
    fi
    [ "${actual%% *}" = "$2" ] || { echo "GGUF SHA-256 mismatch: $1" >&2; exit 1; }
}
verify "$model" "$sha"
if [ -n "$second" ]; then
    # llama.cpp discovers the adjacent shard from the canonical first filename.
    [ "${model##*/}" = "$filename" ] || { echo "Expected $filename" >&2; exit 1; }
    verify "$(dirname "$model")/$second" "$second_digest"
fi
env -i PATH="$PATH" HOME="${HOME:-/tmp}" "$server" --version 2>&1 |
    grep -Eq 'd81235049|build 11429([^0-9]|$)|version: 11429([^0-9]|$)' || {
    echo "Expected llama.cpp b11429" >&2; exit 1;
}
# Only pass explicit settings. In particular, ignore inherited LLAMA_ARG_*.
exec env -i PATH="$PATH" HOME="${HOME:-/tmp}" "$server" \
    --host "${LLM_BIND:-127.0.0.1}" --port "$port" --offline \
    --model "$model" --alias "sha-$sha-t$threads-c$context-p$slots" \
    --device none --gpu-layers 0 --no-op-offload --no-kv-offload \
    --threads "$threads" --threads-batch "$threads" --parallel "$slots" \
    --ctx-size "$context" --batch-size 512 --ubatch-size 256 \
    --metrics --no-webui --no-slots --no-context-shift --no-cache-prompt --cache-ram 0

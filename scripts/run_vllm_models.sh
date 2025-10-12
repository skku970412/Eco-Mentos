#!/usr/bin/env bash
set -euo pipefail

# Launch multiple vLLM OpenAI-compatible servers.
# Expects MODEL_TARGETS environment variable:
#   alias:model_dir@http://host:port[/v1]
# Example:
#   export MODEL_TARGETS="eco:rbln-Llama-3-8B-Instruct@http://localhost:8000/v1,firm:rbln-Llama-3.1-8B@http://localhost:8001,house:rbln-Llama-3-8B-Guard@http://localhost:8002"
# Optional environment variables:
#   MODEL_ROOT                # base directory prefixed to model_dir when relative
#   VLLM_DEVICE               # default: rbln
#   VLLM_BIND_HOST            # bind host for vLLM servers (default: host parsed from MODEL_TARGETS or 0.0.0.0)
#   VLLM_MAX_NUM_SEQS         # default: 4
#   VLLM_MAX_BATCHED_TOKENS   # default: 8192
#   VLLM_MAX_MODEL_LEN        # default: 8192
#   VLLM_BLOCK_SIZE           # default: VLLM_MAX_MODEL_LEN
#   VLLM_API_KEY              # optional API key enforcement
#   VLLM_EXTRA_ARGS           # extra args appended to python -m vllm ... command

if [[ -z "${MODEL_TARGETS:-}" ]]; then
  cat <<'EOF' >&2
[run_vllm_models] MODEL_TARGETS environment variable is required.
Format: alias:model_dir@http://host:port[/v1]
Example:
  export MODEL_TARGETS="eco:rbln-Llama-3-8B-Instruct@http://localhost:8000,viz:rbln-Llama-3.1-8B@http://localhost:8001"
EOF
  exit 1
fi

MODEL_ROOT="${MODEL_ROOT:-}"
DEVICE="${VLLM_DEVICE:-rbln}"
BIND_HOST_DEFAULT="${VLLM_BIND_HOST:-}"
MAX_NUM_SEQS="${VLLM_MAX_NUM_SEQS:-4}"
MAX_BATCHED_TOKENS="${VLLM_MAX_BATCHED_TOKENS:-8192}"
MAX_MODEL_LEN="${VLLM_MAX_MODEL_LEN:-8192}"
BLOCK_SIZE="${VLLM_BLOCK_SIZE:-$MAX_MODEL_LEN}"
API_KEY="${VLLM_API_KEY:-}"
EXTRA_ARGS_STR="${VLLM_EXTRA_ARGS:-}"

declare -A BASE_TO_MODEL
declare -a PIDS=()

cleanup() {
  for pid in "${PIDS[@]:-}"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
}

trap cleanup INT TERM EXIT

IFS=',' read -ra TARGET_ITEMS <<<"$MODEL_TARGETS"
for item in "${TARGET_ITEMS[@]}"; do
  item="${item//[$'\r\n\t ']/}"
  [[ -z "$item" ]] && continue

  if [[ "$item" != *":"* ]]; then
    echo "[run_vllm_models] Skipping malformed target: $item" >&2
    continue
  fi

  alias="${item%%:*}"
  rest="${item#*:}"
  [[ -z "$rest" ]] && { echo "[run] Missing model/base for $alias"; continue; }

  if [[ "$rest" == *"@"* ]]; then
    model="${rest%%@*}"
    base="${rest#*@}"
  else
    model="$rest"
    base="http://localhost:8000/v1"
  fi

  [[ -z "$model" ]] && model="${MODEL_ID:-}"
  [[ -z "$base" ]] && base="http://localhost:8000/v1"

  # Normalize base url
  base_no_slash="${base%/}"
  [[ "$base_no_slash" != *"/v1" ]] && base_no_slash="${base_no_slash}/v1"

  if [[ -n "${BASE_TO_MODEL[$base_no_slash]:-}" && "${BASE_TO_MODEL[$base_no_slash]}" != "$model" ]]; then
    echo "[run_vllm_models] Conflicting models assigned to ${base_no_slash}: ${BASE_TO_MODEL[$base_no_slash]} vs $model" >&2
    exit 1
  fi
  BASE_TO_MODEL["$base_no_slash"]="$model"
done

for base in "${!BASE_TO_MODEL[@]}"; do
  model="${BASE_TO_MODEL[$base]}"

  proto_trim="${base#http://}"
  proto_trim="${proto_trim#https://}"
  hostport="${proto_trim%%/*}"
  host="${hostport%%:*}"
  port="${hostport##*:}"
  if [[ "$port" == "$host" ]]; then
    if [[ "$base" == https://* ]]; then
      port=443
    else
      port=80
    fi
  fi

  bind_host="${BIND_HOST_DEFAULT:-}"
  if [[ -z "$bind_host" ]]; then
    bind_host="${host:-0.0.0.0}"
  fi

  if [[ -n "$MODEL_ROOT" && "${model#/}" == "$model" ]]; then
    model="${MODEL_ROOT%/}/${model}"
  fi

  if [[ ! -d "$model" && ! -f "$model" ]]; then
    echo "[run_vllm_models] Warning: model path '$model' not found (continuing)." >&2
  fi

  cmd=(
    python -m vllm.entrypoints.openai.api_server
    --model "$model"
    --device "$DEVICE"
    --host "$bind_host"
    --port "$port"
    --max-num-seqs "$MAX_NUM_SEQS"
    --max-num-batched-tokens "$MAX_BATCHED_TOKENS"
    --max-model-len "$MAX_MODEL_LEN"
    --block-size "$BLOCK_SIZE"
  )

  if [[ -n "$API_KEY" ]]; then
    cmd+=(--api-key "$API_KEY")
  fi

  if [[ -n "$EXTRA_ARGS_STR" ]]; then
    # shellcheck disable=SC2206
    extra_args=($EXTRA_ARGS_STR)
    cmd+=("${extra_args[@]}")
  fi

  echo "[run_vllm_models] Launching ${model} on ${bind_host}:${port}"
  "${cmd[@]}" &
  PIDS+=("$!")
done

if [[ "${#PIDS[@]}" -eq 0 ]]; then
  echo "[run_vllm_models] No processes launched. Check MODEL_TARGETS." >&2
  exit 1
fi

echo "[run_vllm_models] All model servers launched (PIDs: ${PIDS[*]}). Waiting..."
wait

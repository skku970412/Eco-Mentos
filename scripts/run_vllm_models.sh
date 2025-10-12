#!/usr/bin/env bash
set -euo pipefail

# Launch three vLLM OpenAI-compatible servers on ports 8001, 8002, 8003.
# Required environment variables:
#   MODEL_1  # path or identifier for model 1 (port 8001)
#   MODEL_2  # path or identifier for model 2 (port 8002)
#   MODEL_3  # path or identifier for model 3 (port 8003)
#
# Optional environment variables:
#   MODEL_ROOT              # prefix applied when MODEL_X is relative
#   VLLM_DEVICE             # default: rbln
#   VLLM_HOST               # bind host (default: 0.0.0.0)
#   VLLM_MAX_NUM_SEQS       # default: 4
#   VLLM_MAX_BATCHED_TOKENS # default: 8192
#   VLLM_MAX_MODEL_LEN      # default: 8192
#   VLLM_BLOCK_SIZE         # default: VLLM_MAX_MODEL_LEN
#   VLLM_API_KEY            # optional API key enforcement
#   VLLM_EXTRA_ARGS         # extra args appended to python -m vllm ... command

MODELS=("${MODEL_1:-}" "${MODEL_2:-}" "${MODEL_3:-}")
PORTS=(8001 8002 8003)

for idx in {0..2}; do
  if [[ -z "${MODELS[$idx]}" ]]; then
    echo "[run_vllm_models] MODEL_$((idx+1)) is required." >&2
    exit 1
  fi
done

MODEL_ROOT="${MODEL_ROOT:-}"
DEVICE="${VLLM_DEVICE:-rbln}"
BIND_HOST="${VLLM_HOST:-0.0.0.0}"
MAX_NUM_SEQS="${VLLM_MAX_NUM_SEQS:-4}"
MAX_BATCHED_TOKENS="${VLLM_MAX_BATCHED_TOKENS:-8192}"
MAX_MODEL_LEN="${VLLM_MAX_MODEL_LEN:-8192}"
BLOCK_SIZE="${VLLM_BLOCK_SIZE:-$MAX_MODEL_LEN}"
API_KEY="${VLLM_API_KEY:-}"
EXTRA_ARGS_STR="${VLLM_EXTRA_ARGS:-}"

declare -a PIDS=()

cleanup() {
  for pid in "${PIDS[@]:-}"; do
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
}

trap cleanup INT TERM EXIT

for idx in {0..2}; do
  model="${MODELS[$idx]}"
  port="${PORTS[$idx]}"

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
    --host "$BIND_HOST"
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

  echo "[run_vllm_models] Launching model_$((idx+1)) -> ${model} on ${BIND_HOST}:${port}"
  "${cmd[@]}" &
  PIDS+=("$!")
done

echo "[run_vllm_models] All model servers launched (PIDs: ${PIDS[*]}). Waiting..."
wait

#!/bin/bash
# Run one evaluation trial in an isolated temp directory (never modifies Start-Kit/python/).
# Usage: ./run_one.sh <config> <instance_json> <out_prefix> [sim_ticks] [plan_time_ms]
# Configs: naive_both | naive_sched | naive_exec | scheduler | executor | both

set -euo pipefail

CONFIG="$1"
INSTANCE_JSON="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
OUT_DIR_ABS="$(mkdir -p "$(dirname "$3")" && cd "$(dirname "$3")" && pwd)"
OUT_PREFIX="${OUT_DIR_ABS}/$(basename "$3")"
SIM_TICKS="${4:-300}"
PLAN_TIME_MS="${5:-1000}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
START_KIT="$(cd "$SCRIPT_DIR/.." && pwd)"
OUT_JSON="${OUT_PREFIX}.json"

# Skip if this trial was already run
if [ -f "$OUT_JSON" ]; then
    echo "[skip] $OUT_JSON"
    exit 0
fi

mkdir -p "$(dirname "$OUT_PREFIX")"

# Isolated working directory so concurrent runs never touch Start-Kit/python/
WORK_DIR="$(mktemp -d /tmp/lorr_eval.XXXXXX)"
trap 'rm -rf "$WORK_DIR"' EXIT

ln -s "$START_KIT/build" "$WORK_DIR/build"
ln -s "$START_KIT/example_problems" "$WORK_DIR/example_problems"
mkdir -p "$WORK_DIR/python/user_scheduler" "$WORK_DIR/python/user_executor"

SCHED_SRC="$START_KIT/python/user_scheduler/pyTaskScheduler.py"
EXEC_SRC="$START_KIT/python/user_executor/pyExecutor.py"
NAIVE_SCHED="$SCRIPT_DIR/baselines/pyTaskScheduler_naive.py"
NAIVE_EXEC="$SCRIPT_DIR/baselines/pyExecutor_naive.py"

FLAGS=()
export EVAL_SCHED_TIMING=""
export EVAL_EXEC_TIMING=""

case "$CONFIG" in
    naive_both)
        python3 "$SCRIPT_DIR/make_timed.py" "$NAIVE_SCHED" "$WORK_DIR/python/user_scheduler/pyTaskScheduler.py" scheduler
        python3 "$SCRIPT_DIR/make_timed.py" "$NAIVE_EXEC" "$WORK_DIR/python/user_executor/pyExecutor.py" executor
        FLAGS=(--schedulerPython true --executorPython true)
        export EVAL_SCHED_TIMING="${OUT_PREFIX}.sched_timing.json"
        export EVAL_EXEC_TIMING="${OUT_PREFIX}.exec_timing.json"
        ;;
    naive_sched)
        python3 "$SCRIPT_DIR/make_timed.py" "$NAIVE_SCHED" "$WORK_DIR/python/user_scheduler/pyTaskScheduler.py" scheduler
        FLAGS=(--schedulerPython true)
        export EVAL_SCHED_TIMING="${OUT_PREFIX}.sched_timing.json"
        ;;
    naive_exec)
        python3 "$SCRIPT_DIR/make_timed.py" "$NAIVE_EXEC" "$WORK_DIR/python/user_executor/pyExecutor.py" executor
        FLAGS=(--executorPython true)
        export EVAL_EXEC_TIMING="${OUT_PREFIX}.exec_timing.json"
        ;;
    scheduler)
        python3 "$SCRIPT_DIR/make_timed.py" "$SCHED_SRC" "$WORK_DIR/python/user_scheduler/pyTaskScheduler.py" scheduler
        FLAGS=(--schedulerPython true)
        export EVAL_SCHED_TIMING="${OUT_PREFIX}.sched_timing.json"
        ;;
    executor)
        python3 "$SCRIPT_DIR/make_timed.py" "$EXEC_SRC" "$WORK_DIR/python/user_executor/pyExecutor.py" executor
        FLAGS=(--executorPython true)
        export EVAL_EXEC_TIMING="${OUT_PREFIX}.exec_timing.json"
        ;;
    both)
        python3 "$SCRIPT_DIR/make_timed.py" "$SCHED_SRC" "$WORK_DIR/python/user_scheduler/pyTaskScheduler.py" scheduler
        python3 "$SCRIPT_DIR/make_timed.py" "$EXEC_SRC" "$WORK_DIR/python/user_executor/pyExecutor.py" executor
        FLAGS=(--schedulerPython true --executorPython true)
        export EVAL_SCHED_TIMING="${OUT_PREFIX}.sched_timing.json"
        export EVAL_EXEC_TIMING="${OUT_PREFIX}.exec_timing.json"
        ;;
    *)
        echo "Unknown config: $CONFIG" >&2
        exit 1
        ;;
esac

echo "[run] config=$CONFIG instance=$(basename "$INSTANCE_JSON") -s $SIM_TICKS -t $PLAN_TIME_MS"
(
    cd "$WORK_DIR"
    ./build/lifelong \
        -i "$INSTANCE_JSON" \
        -o "$OUT_JSON" \
        -s "$SIM_TICKS" \
        -t "$PLAN_TIME_MS" \
        -c 3 -d 3 \
        "${FLAGS[@]}" > /dev/null 2>&1
)

#!/bin/bash
# Factor 6 (Slide 70): planning time — -t 500, 1000, 2000 ms (Focus: both).
# Runs 4 configs (naive_both, scheduler, executor, both) x 5 seeds per value.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
SIM_TICKS="${SIM_TICKS:-300}"
CONFIGS=(naive_both scheduler executor both)
SEEDS=(0 1 2 3 4)

for PLAN_MS in 500 1000 2000; do
    if [ "$PLAN_MS" -eq 1000 ]; then
        OUT_DIR="$DIR/results/base"
    else
        OUT_DIR="$DIR/results/plan_${PLAN_MS}"
    fi
    for CFG in "${CONFIGS[@]}"; do
        for SEED in "${SEEDS[@]}"; do
            "$DIR/run_one.sh" \
                "$CFG" \
                "$DIR/configs/base_seed${SEED}.json" \
                "$OUT_DIR/${CFG}_seed${SEED}" \
                "$SIM_TICKS" \
                "$PLAN_MS"
        done
    done
done

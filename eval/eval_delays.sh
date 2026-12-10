#!/bin/bash
# Factor 5 (Slide 70): delays — pDelay 0, default (0.01), 10x default (0.1) (Focus: Executor).
# Runs 4 configs (naive_exec, scheduler, executor, both) x 5 seeds per value.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
SIM_TICKS="${SIM_TICKS:-300}"
CONFIGS=(naive_exec scheduler executor both)
SEEDS=(0 1 2 3 4)

for VALUE in delay_0 base delay_10x; do
    for CFG in "${CONFIGS[@]}"; do
        for SEED in "${SEEDS[@]}"; do
            "$DIR/run_one.sh" \
                "$CFG" \
                "$DIR/configs/${VALUE}_seed${SEED}.json" \
                "$DIR/results/${VALUE}/${CFG}_seed${SEED}" \
                "$SIM_TICKS" \
                1000
        done
    done
done

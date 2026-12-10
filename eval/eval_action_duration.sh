#!/bin/bash
# Factor 4 (Slide 70): action duration — agentCounter 1, 3, 10 (Focus: Executor).
# Runs 4 configs (naive_exec, scheduler, executor, both) x 5 seeds per value.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
SIM_TICKS="${SIM_TICKS:-300}"
CONFIGS=(naive_exec scheduler executor both)
SEEDS=(0 1 2 3 4)

for VALUE in counter_1 base counter_10; do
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

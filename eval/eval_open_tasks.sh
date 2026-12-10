#!/bin/bash
# Factor 3 (Slide 70): open tasks — numTasksReveal 1.0, 1.5, 3.0 (Focus: Scheduler).
# Runs 4 configs (naive_sched, scheduler, executor, both) x 5 seeds per value.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
SIM_TICKS="${SIM_TICKS:-300}"
CONFIGS=(naive_sched scheduler executor both)
SEEDS=(0 1 2 3 4)

for VALUE in reveal_1.0 base reveal_3.0; do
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

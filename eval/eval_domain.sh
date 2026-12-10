#!/bin/bash
# Factor 1 (Slide 70): domain — maze (40), room (150), random (400).
# Runs 4 configs (naive_both, scheduler, executor, both) x 5 seeds per domain.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
SIM_TICKS="${SIM_TICKS:-300}"
CONFIGS=(naive_both scheduler executor both)
SEEDS=(0 1 2 3 4)

for VALUE in domain_maze domain_room base; do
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

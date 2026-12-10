#!/bin/bash
# Factor 2 (Slide 70): team size — 100, 200, 400 robots on random-64-64-10.
# Runs 4 configs (naive_both, scheduler, executor, both) x 5 seeds per size.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
SIM_TICKS="${SIM_TICKS:-300}"
CONFIGS=(naive_both scheduler executor both)
SEEDS=(0 1 2 3 4)

for VALUE in team_100 team_200 base; do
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

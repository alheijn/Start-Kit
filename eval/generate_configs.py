#!/usr/bin/env python3
"""
Generate all instance JSON configs for the Slide 70 evaluation (seeds 0..4).
Base setting: random-64-64-10, teamSize=400, numTasksReveal=1.5,
              agentCounter=3, pDelay=0.01 (default), -t 1000 ms.
"""
import copy
import json
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
START_KIT = EVAL_DIR.parent
CONFIG_DIR = EVAL_DIR / "configs"
CONFIG_DIR.mkdir(parents=True, exist_ok=True)

SEEDS = [0, 1, 2, 3, 4]


def load_domain_base(domain_rel_json: str) -> dict:
    src = START_KIT / "example_problems" / domain_rel_json
    domain_dir = src.parent.name
    with open(src, "r") as f:
        cfg = json.load(f)
    # Rewrite relative asset paths so they resolve from Start-Kit/eval/configs/
    for key in ("mapFile", "agentFile", "taskFile"):
        cfg[key] = f"../../example_problems/{domain_dir}/{cfg[key]}"
    return cfg


def write_variants(name: str, base_cfg: dict, overrides: dict | None = None):
    for seed in SEEDS:
        cfg = copy.deepcopy(base_cfg)
        if overrides:
            for k, v in overrides.items():
                if k == "delayConfig":
                    cfg["delayConfig"].update(v)
                else:
                    cfg[k] = v
        cfg["delayConfig"]["seed"] = seed
        out_path = CONFIG_DIR / f"{name}_seed{seed}.json"
        with open(out_path, "w") as f:
            json.dump(cfg, f, indent=4)


def main():
    random_base = load_domain_base("random.domain/random-example_400.json")
    room_base = load_domain_base("room.domain/room-example_150.json")
    maze_base = load_domain_base("maze.domain/maze-example_40.json")

    # Shared base setting (random, teamSize=400, numTasksReveal=1.5, agentCounter=3, pDelay=0.01)
    write_variants("base", random_base)

    # Factor 1: domain (maze, room; random is base)
    write_variants("domain_maze", maze_base)
    write_variants("domain_room", room_base)

    # Factor 2: team size (100, 200; 400 is base)
    write_variants("team_100", random_base, {"teamSize": 100})
    write_variants("team_200", random_base, {"teamSize": 200})

    # Factor 3: open tasks (1.0, 3.0; 1.5 is base)
    write_variants("reveal_1.0", random_base, {"numTasksReveal": 1.0})
    write_variants("reveal_3.0", random_base, {"numTasksReveal": 3.0})

    # Factor 4: action duration (1, 10; 3 is base)
    write_variants("counter_1", random_base, {"agentCounter": 1})
    write_variants("counter_10", random_base, {"agentCounter": 10})

    # Factor 5: delays (0, 10x default = 0.1; 0.01 is base)
    write_variants("delay_0", random_base, {"delayConfig": {"pDelay": 0.0}})
    write_variants("delay_10x", random_base, {"delayConfig": {"pDelay": 0.1}})

    print(f"Generated {len(list(CONFIG_DIR.glob('*.json')))} config files in {CONFIG_DIR}")


if __name__ == "__main__":
    main()

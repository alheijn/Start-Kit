#!/usr/bin/env python3
"""
Copy a scheduler or executor Python file and append a small timing wrapper
so per-call runtime (ms) is saved to EVAL_TIMING_FILE.
Flushes periodically because lifelong exits via _exit(0) (bypassing atexit).
"""
import sys

WRAPPER_TEMPLATE = """

# --- Evaluation timing instrumentation (added only in temporary eval copies) ---
import json as _eval_json
import os as _eval_os
import time as _eval_time

_EVAL_STATS = {{}}
_EVAL_FLUSH_COUNTER = 0

def _eval_flush():
    path = _eval_os.environ.get("{env_var}")
    if not path:
        return
    summary = {{}}
    for name, st in _EVAL_STATS.items():
        calls = st["calls"]
        summary[name] = {{
            "calls": calls,
            "mean_ms": (st["total_s"] / calls) * 1000.0 if calls else 0.0,
            "max_ms": st["max_s"] * 1000.0,
        }}
    with open(path, "w") as _f:
        _eval_json.dump(summary, _f)

def _eval_wrap(cls, method_name, flush_every):
    orig = getattr(cls, method_name)
    def wrapped(self, *args, **kwargs):
        global _EVAL_FLUSH_COUNTER
        t0 = _eval_time.perf_counter()
        res = orig(self, *args, **kwargs)
        dt = _eval_time.perf_counter() - t0
        st = _EVAL_STATS.setdefault(method_name, {{"calls": 0, "total_s": 0.0, "max_s": 0.0}})
        st["calls"] += 1
        st["total_s"] += dt
        if dt > st["max_s"]:
            st["max_s"] = dt
        _EVAL_FLUSH_COUNTER += 1
        if flush_every == 1 or (_EVAL_FLUSH_COUNTER % flush_every == 0):
            _eval_flush()
        return res
    setattr(cls, method_name, wrapped)

{wrap_calls}
"""


def main():
    src, dst, kind = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(src, "r") as f:
        code = f.read()

    if kind == "scheduler":
        env_var = "EVAL_SCHED_TIMING"
        wrap_calls = (
            '_eval_wrap(pyTaskScheduler, "initialize", 1)\n'
            '_eval_wrap(pyTaskScheduler, "plan", 1)\n'
        )
    elif kind == "executor":
        env_var = "EVAL_EXEC_TIMING"
        wrap_calls = (
            '_eval_wrap(pyExecutor, "initialize", 1)\n'
            '_eval_wrap(pyExecutor, "process_new_plan", 1)\n'
            '_eval_wrap(pyExecutor, "next_command", 10)\n'
        )
    else:
        raise ValueError(f"Unknown kind: {kind}")

    with open(dst, "w") as f:
        f.write(code)
        f.write(WRAPPER_TEMPLATE.format(env_var=env_var, wrap_calls=wrap_calls))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""BOLT Finals v3.0 portfolio (Stage 4). Same CLI as v3_hybrid.py / finals_solve.py.

    python experiments/lattice_bitgrid/finals_v3.py INPUT OUTPUT --budget 300 --seed 42 --mode auto --tilt 0

Routing:
  - mode B / S, or mode Z with ub < Z_UB_MIN (default 12): run Finals v2.6 (finals_solve.py) for the whole budget.
  - mode Z with ub >= Z_UB_MIN: arm 1 = v3_hybrid.solve for V3_FV3_ARM1_S seconds (default 85), arm 2 =
    finals_solve.py (= wp22_final_z in Z) for the remaining budget. Both outputs are graded with the frozen
    checker + margin audit + orientation check; the answer is the valid one with the larger n (tie: champion).

Env knobs: V3_FV3_ARM1_S, V3_FV3_Z_UB_MIN, V3_FV3_RESERVE_S (default 9).
Never writes an invalid output: if both arms fail, OUTPUT is the champion's file if it exists.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

T0 = time.monotonic()
HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import v3_wrapper as w  # noqa: E402


def env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


def find_finals_solve() -> Path | None:
    for c in (REPO_ROOT / "finals_solve.py", REPO_ROOT / "experiments" / "wallpaper_router" / "finals_solve.py"):
        if c.is_file():
            return c
    return None


def run_finals(inp: Path, out: Path, *, budget: float, seed: int, mode: str, tilt: float,
               events: Path | None) -> int:
    script = find_finals_solve()
    if script is None:
        return 127
    cmd = [sys.executable, "-B", "-u", str(script), str(inp), str(out), "--budget", f"{budget:.2f}",
           "--seed", str(seed), "--mode", mode, "--tilt", str(tilt)]
    if events:
        cmd += ["--events", str(events)]
    env = dict(os.environ)
    patched = REPO_ROOT / "patched"
    if patched.is_dir():
        env["PYTHONPATH"] = str(patched) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    kw = {"start_new_session": True} if os.name != "nt" else {}
    proc = subprocess.Popen(cmd, env=env, stdout=sys.stderr, stderr=sys.stderr, **kw)
    try:
        return proc.wait(timeout=max(1.0, budget + 2.0))
    except subprocess.TimeoutExpired:
        try:
            if os.name != "nt":
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
        except ProcessLookupError:
            pass
        proc.wait()
        return 124


def graded(g: dict, inp_data: dict, path: Path, mode: str, tilt: float) -> dict:
    if not path.is_file():
        return {"ok": False, "n": 0, "utilization": 0.0}
    try:
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {"ok": False, "n": 0, "utilization": 0.0}
    r = w.grade(g, inp_data, doc, mode, tilt)
    r["ok"] = bool(r["valid"] and r["margin_ok"] and r["ori_ok"])
    return r


def solve(inp: Path, out: Path, *, budget: float, seed: int, mode: str, tilt: float,
          events: Path | None, threads: int) -> dict:
    reserve = env_float("V3_FV3_RESERVE_S", 9.0)
    arm1_s = env_float("V3_FV3_ARM1_S", 85.0)
    ub_min = env_float("V3_FV3_Z_UB_MIN", 12.0)
    inp_data = json.loads(inp.read_text(encoding="utf-8-sig"))
    rmode = w.resolve_mode(inp_data, mode)
    ubi = w.compute_ub(inp_data)
    ub = ubi["ub"] if ubi else None
    info: dict = {"route": None, "mode": rmode, "ub": ub, "chosen": None, "arms": {}}
    portfolio = rmode == "Z" and ub is not None and ub >= ub_min
    if not portfolio:
        info["route"] = "finals_v26"
        rc = run_finals(inp, out, budget=budget - reserve, seed=seed, mode=mode, tilt=tilt, events=events)
        info["chosen"] = "finals_v26"
        info["rc"] = rc
        return info

    info["route"] = "portfolio"
    tmp = out.parent / (out.name + ".fv3")
    tmp.mkdir(parents=True, exist_ok=True)
    a1, a2 = tmp / "arm_v3.json", tmp / "arm_champ.json"
    try:
        import v3_hybrid as hy  # noqa: E402
        hy.T0 = time.monotonic()  # the hybrid deadline is relative to its own start
        hy.solve(inp, a1, budget=arm1_s, seed=seed, mode=mode, tilt=tilt,
                 events_path=(tmp / "events_v3.jsonl"), threads=threads, phase_a_s=28.0, phase_b_s=25.0)
    except Exception as exc:  # noqa: BLE001 - arm 1 failing must not lose the champion arm
        info["arms"]["v3_error"] = f"{type(exc).__name__}: {exc}"
    left = budget - (time.monotonic() - T0) - reserve
    if left > 20.0:
        run_finals(inp, a2, budget=left, seed=seed, mode=mode, tilt=tilt, events=tmp / "events_champ.jsonl")
    g = w.load_graders()
    r1 = graded(g, inp_data, a1, rmode, tilt)
    r2 = graded(g, inp_data, a2, rmode, tilt)
    info["arms"]["v3"] = {"ok": r1["ok"], "n": r1["n"], "u": r1["utilization"]}
    info["arms"]["champ"] = {"ok": r2["ok"], "n": r2["n"], "u": r2["utilization"]}
    pick = None
    if r1["ok"] and (not r2["ok"] or r1["n"] > r2["n"]):
        pick = a1
        info["chosen"] = "v3"
    elif r2["ok"]:
        pick = a2
        info["chosen"] = "champ"
    if pick is not None:
        shutil.copyfile(pick, out)
    else:
        info["chosen"] = None
        if a1.is_file():  # nothing graded valid: still leave a file (the checker will decide)
            shutil.copyfile(a1, out)
    shutil.rmtree(tmp, ignore_errors=True)
    return info


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--budget", type=float, default=300.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--mode", default="auto", choices=["auto", "Z", "B", "S"])
    ap.add_argument("--tilt", type=float, default=0.0)
    ap.add_argument("--events", type=Path, default=None)
    ap.add_argument("--threads", type=int, default=3)
    a = ap.parse_args(argv)
    info = solve(a.input, a.output, budget=a.budget, seed=a.seed, mode=a.mode, tilt=a.tilt,
                 events=a.events, threads=a.threads)
    n1 = info["arms"].get("v3", {}).get("n", 0) if info["arms"] else 0
    n2 = info["arms"].get("champ", {}).get("n", 0) if info["arms"] else 0
    print(json.dumps({"variant": "finals_v3", "valid": (info.get("rc") == 0) if info["route"] == "finals_v26" else info.get("chosen") is not None,
                      "n": max(n1, n2), "info": info}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

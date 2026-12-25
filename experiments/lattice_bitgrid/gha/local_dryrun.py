#!/usr/bin/env python
"""Local dry run of one GHA job exactly as the workflow stages it (no GitHub, any OS, short budget).

    python experiments/lattice_bitgrid/gha/local_dryrun.py --config config_dev30_v3.json --job v3__set_000153_42 --budget 20

Copies the config's `payload_files` and the job's inputs into a fresh directory (the flat payload layout),
overrides the plan budget (local runs are capped at 30 s), runs `v3_gha_runner.py plan.json JOB out` with
V3_GHA_LOCAL=1 and prints the result row. The runner builds the Rust crate inside the staged payload (cold build).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

GHA = Path(__file__).resolve().parent


def stage(config: dict, job: str, root: Path, budget: float) -> None:
    for f in config["payload_files"]:
        src = (GHA / f["source"]).resolve()
        dst = root / f["target"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("target", "__pycache__"))
        else:
            shutil.copy2(src, dst)
    batch = next(b for b in config["jobs"] if b["batch_id"] == job)
    in_dir = (GHA / config["input_dir"]).resolve()
    (root / config["input_target_prefix"]).mkdir(parents=True, exist_ok=True)
    for name in batch["inputs"]:
        shutil.copy2(in_dir / name, root / config["input_target_prefix"] / name)
    plan_path = root / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["budget"] = budget
    plan_path.write_text(json.dumps(plan), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="config file name in gha/")
    ap.add_argument("--job", required=True, help="batch_id from the config jobs")
    ap.add_argument("--budget", type=float, default=20.0)
    ap.add_argument("--root", type=Path, default=None, help="staging dir (default: a new temp dir)")
    ap.add_argument("--entry-only", action="store_true",
                    help="skip the runner (and the champion arm): run the job's v3 entry script directly in the staged "
                         "payload with the runner's environment (pair payloads: spyrrow from $V3_SPYRROW_DIR)")
    a = ap.parse_args()
    if a.budget > 30 and not (a.entry_only and a.budget <= 60):
        ap.error("local runs are capped at 30 s (60 s with --entry-only)")
    config = json.loads((GHA / a.config).read_text(encoding="utf-8"))
    root = a.root or Path(tempfile.mkdtemp(prefix="v3_dryrun_"))
    root.mkdir(parents=True, exist_ok=True)
    stage(config, a.job, root, a.budget)
    env = dict(os.environ)
    env["V3_GHA_LOCAL"] = "1"
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        env[k] = "1"
    (root / "out").mkdir(exist_ok=True)
    if a.entry_only:
        plan = json.loads((root / "plan.json").read_text(encoding="utf-8"))
        spec = next(j for j in plan["jobs"] if j["job"] == a.job)
        entry = spec.get("v3_entry") or "v3_wrapper.py"
        env["PYTHONPATH"] = str(root)
        env["V3_FROZEN_DIR"] = str(root / "frozen")
        exe = GHA.parent / "rust_core" / "target" / "release" / ("lattice_bitgrid.exe" if os.name == "nt" else "lattice_bitgrid")
        env["V3_RUST_BIN"] = str(exe)
        for k, v in (spec.get("v3_env") or {}).items():
            env[k] = str(v)
        inp = root / config["input_target_prefix"] / f"{spec['case']}.json"
        cmd = [sys.executable, "-B", "-u", str(root / "experiments" / "lattice_bitgrid" / entry), str(inp),
               str(root / "out" / "solution.json"), "--budget", str(a.budget), "--seed", str(spec["seed"]),
               "--mode", "auto", "--events", str(root / "out" / "events.jsonl")]
        p = subprocess.run(cmd, cwd=str(root / "out"), env=env, capture_output=True, text=True, timeout=a.budget + 120)
        print(f"root: {root}")
        print(f"entry {entry} rc={p.returncode}")
        print((p.stderr or "")[-1500:])
        print((p.stdout or "").strip().splitlines()[-1][:1500] if (p.stdout or "").strip() else "(no stdout)")
        ev = root / "out" / "events.jsonl"
        if ev.is_file():
            print(ev.read_text(encoding="utf-8")[-1500:])
        return p.returncode
    p = subprocess.run([sys.executable, "-B", "-u", "v3_gha_runner.py", "plan.json", a.job, "out"], cwd=str(root),
                       env=env, capture_output=True, text=True, timeout=a.budget + 600)
    print(f"root: {root}")
    print(f"runner rc={p.returncode}")
    print((p.stdout + p.stderr)[-3000:])
    return p.returncode


if __name__ == "__main__":
    raise SystemExit(main())

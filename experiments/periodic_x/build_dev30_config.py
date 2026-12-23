"""Build full DEV30 (30 paired 300s runs vs V1-300s) config for BOLT-Z-PER across 6 Accounts.

Strictly uses ONLY `bench/splits/manifest.jsonl` entries with:
  split == "dev", group == "BTC", kind == "canonical", input_path == "data/dev/set_XXXXXX.json".
NEVER reads or touches `locked` / `test_locked`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

EXP_DIR = Path(__file__).resolve().parent
BOLT_DIR = EXP_DIR.parent / "bolt_z300"
sys.path.insert(0, str(BOLT_DIR))

import build_configs as bc  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-tag", default="bolt-z-per-dev30-v1")
    ap.add_argument("--budget", type=int, default=300)
    ap.add_argument("--seeds", nargs="+", type=int, default=[42])
    ap.add_argument("--mode", default="Z", choices=["Z", "B", "S"])
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()

    repo_root = EXP_DIR.parent.parent
    plan_doc = bc.build_dev_plan(repo_root, seeds=args.seeds, budget=args.budget, smoke=args.smoke)
    plan_name = "plan_dev30_per.json" if not args.smoke else "plan_smoke3_per.json"
    (EXP_DIR / plan_name).write_text(json.dumps(plan_doc, indent=2) + "\n", encoding="utf-8")

    budget = int(plan_doc["budget"])
    repos = bc.SIX_REPOS[: (1 if args.smoke else 6)]
    orch_jobs = []
    for j in plan_doc["jobs"]:
        orch_jobs.append(
            {
                "batch_id": j["job"],
                "estimated_s": budget * 2 + 60,
                "runs_per_job": 2,
                "solver_budget_s": budget,
                "inputs": [f"{j['case']}.json"],
                "params": {
                    "case": j["case"],
                    "group": j["group"],
                    "seed": j["seed"],
                    "order": j["order"],
                },
            }
        )

    # Build Periodic-X + Pinned-Cap patched spyrrow (~25s on ubuntu-24.04) into `patched/`
    # while leaving stock pip `spyrrow==0.10.0` untouched for V1-300s!
    cmd = (
        "tr -d '\\r' < build_spyrrow_periodic.sh > _build_per.sh && "
        "bash _build_per.sh > out/build.log 2>&1 && "
        "ln -sfn patched_periodic patched && "
        "PYTHONPATH=patched python -c \"import spyrrow; assert hasattr(spyrrow, 'set_tuning')\" && "
        "python -B -u pair_runner.py plan.json ${{ matrix.batch }} out > out/process.log 2>&1"
    )

    payload_files = [
        {"source": "../hybrid_v1/frozen", "target": "frozen"},
        {"source": "../hybrid_v1/build/scripts/patch_spyrrow.py", "target": "patch_spyrrow.py"},
        {"source": "periodic.rs", "target": "periodic.rs"},
        {"source": "patch_spyrrow_periodic.py", "target": "patch_spyrrow_periodic.py"},
        {"source": "build_spyrrow_periodic.sh", "target": "build_spyrrow_periodic.sh"},
        {"source": "../bolt_z300/pair_runner.py", "target": "pair_runner.py"},
        {"source": "../bolt_z300/v1_300.py", "target": "v1_300.py"},
        {"source": "../bolt_z300/grade.py", "target": "grade.py"},
        {"source": "../bolt_z300/orientation.py", "target": "orientation.py"},
        {"source": "../bolt_z300/super_piece.py", "target": "super_piece.py"},
        {"source": "../bolt_z300/slp_compact.py", "target": "slp_compact.py"},
        {"source": "../bolt_z300/tile_v2.py", "target": "tile_v2.py"},
        {"source": "unroll_periodic.py", "target": "unroll_periodic.py"},
        {"source": "trial_periodic.py", "target": "trial.py"},
        {"source": plan_name, "target": "plan.json"},
    ]

    cfg = {
        "run_tag": args.run_tag,
        "branch_prefix": "codex/",
        "state_dir": "../../bench/work/periodic_x",
        "artifact_prefix": "multi-",
        "artifact_retention_days": 7,
        "command": cmd,
        "compute": {
            "cpus": 3,
            "solver_budget_s": budget,
            "runs_per_job": 2,
            "overhead_minutes": 18,
            "workflow_timeout_minutes": 28,
            "runs_on": "ubuntu-24.04",
            "python_version": "3.12",
            "pip_packages": bc.PIP_PACKAGES,
            "env": {"BOLT_ORIENTATION_MODE": args.mode},
        },
        "encryption": {
            "secret_name": "MVP_ARTIFACT_KEY",
            "key_env": "MVP_ARTIFACT_KEY",
            "key_file_env": "MVP_ARTIFACT_KEY_FILE",
            "auto_discover_git_key": True,
            "cipher": "aes-256-cbc",
            "pbkdf2_iter": 200000,
        },
        "repos": repos,
        "payload_files": payload_files,
        "input_dir": "../../bench/data/dev",
        "input_target_prefix": "in",
        "jobs": orch_jobs,
    }
    cfg_name = "config_dev30_per.json" if not args.smoke else "config_smoke3_per.json"
    (EXP_DIR / cfg_name).write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {plan_name} ({len(plan_doc['jobs'])} pairs) and {cfg_name} ({len(repos)} acct(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Build a full 120-pair (4 BOLT-Z-PER v2 variants x DEV30 = 20 parallel jobs x 6 accounts) config!

Strictly uses ONLY `bench/splits/manifest.jsonl` dev entries (NEVER `locked` / `test_locked`).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

EXP_DIR = Path(__file__).resolve().parent
BOLT_DIR = EXP_DIR.parent / "bolt_z300"
sys.path.insert(0, str(BOLT_DIR))

import build_configs as bc  # noqa: E402

VARIANTS = ["v2a_safe", "v2b_multiper", "v2c_deep_pin", "v2d_conservative"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-tag", default="bolt-z-per-sweep4-v2")
    ap.add_argument("--budget", type=int, default=300)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--mode", default="Z", choices=["Z", "B", "S"])
    args = ap.parse_args()

    repo_root = EXP_DIR.parent.parent
    base_plan = bc.build_dev_plan(repo_root, seeds=[args.seed], budget=args.budget, smoke=False)

    all_jobs = []
    orch_jobs = []
    for v_idx, variant in enumerate(VARIANTS):
        for j_idx, base_j in enumerate(base_plan["jobs"]):
            job_id = f"{variant}__{base_j['job']}"
            order = ["v1", "trial"][:: (-1 if (j_idx + v_idx) % 2 else 1)]
            job_spec = {
                **base_j,
                "variant": variant,
                "job": job_id,
                "order": order,
                "slot": len(all_jobs) % 6,
            }
            all_jobs.append(job_spec)
            orch_jobs.append(
                {
                    "batch_id": job_id,
                    "estimated_s": args.budget * 2 + 60,
                    "runs_per_job": 2,
                    "solver_budget_s": args.budget,
                    "inputs": [f"{base_j['case']}.json"],
                    "params": {
                        "variant": variant,
                        "case": base_j["case"],
                        "group": base_j["group"],
                        "seed": base_j["seed"],
                        "order": order,
                    },
                }
            )

    plan_doc = {
        "stage": "dev30_sweep4",
        "budget": int(args.budget),
        "cpus": 3,
        "checker": bc.CHECKER_SHA256,
        "variants": VARIANTS,
        "jobs": all_jobs,
    }
    plan_name = "plan_sweep4_dev30.json"
    (EXP_DIR / plan_name).write_text(json.dumps(plan_doc, indent=2) + "\n", encoding="utf-8")

    cmd = (
        "tr -d '\\r' < build_spyrrow_periodic.sh > _build_per.sh && "
        "bash _build_per.sh > out/build.log 2>&1 && "
        "ln -sfn patched_periodic patched && "
        "PYTHONPATH=patched python -c \"import spyrrow; assert hasattr(spyrrow, 'set_tuning')\" && "
        "python -B -u sweep_pair_runner.py plan.json ${{ matrix.batch }} out > out/process.log 2>&1"
    )

    payload_files = [
        {"source": "../hybrid_v1/frozen", "target": "frozen"},
        {"source": "../hybrid_v1/build/scripts/patch_spyrrow.py", "target": "patch_spyrrow.py"},
        {"source": "periodic.rs", "target": "periodic.rs"},
        {"source": "patch_spyrrow_periodic.py", "target": "patch_spyrrow_periodic.py"},
        {"source": "build_spyrrow_periodic.sh", "target": "build_spyrrow_periodic.sh"},
        {"source": "sweep_pair_runner.py", "target": "sweep_pair_runner.py"},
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
            "solver_budget_s": int(args.budget),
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
        "repos": bc.SIX_REPOS,
        "payload_files": payload_files,
        "input_dir": "../../bench/data/dev",
        "input_target_prefix": "in",
        "jobs": orch_jobs,
    }
    cfg_name = "config_sweep4_dev30.json"
    (EXP_DIR / cfg_name).write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {plan_name} ({len(all_jobs)} pairs = {len(VARIANTS)} variants x 30) and {cfg_name} (20 jobs/acct x 6 accts)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

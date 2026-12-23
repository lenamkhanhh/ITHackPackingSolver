"""Build a 120-pair 9-account sweep config for BOLT-Z-WALLPAPER (Flat + p1 + p2 Router).

Dynamically imports ALL 9 unique owners from `pre.py` (never hardcodes 6 or 8!) and assigns
smart weights (`weight=1.0, max_parallel=20` for 6 fast accounts; `weight=0.30, max_parallel=6`
for 3 newly onboarded accounts) so ALL 120 pairs finish in ONE single ~12-13 minute wave!
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

EXP_DIR = Path(__file__).resolve().parent
BOLT_DIR = EXP_DIR.parent / "bolt_z300"
BJ_DIR = EXP_DIR.parent / "bigjump_v3"
sys.path.insert(0, str(BOLT_DIR))
sys.path.insert(0, str(BJ_DIR))

import build_configs as bc  # noqa: E402
from repos_9acc import load_owners_from_pre  # noqa: E402

VARIANTS = [
    "wp1_router_base",
    "wp2_router_optcut_explpin",
    "wp3_router_direct_smalln",
    "wp4_router_cons_optcut",
]

# Newly added accounts observe ~6 concurrent runners on first wave; weighting keeps ALL 10 accounts
# finishing together in 1 single ~12-13 min wave!
EXTRA_OWNERS = ["KhangCloudOps"]
NEW_ACCOUNTS = {"khanhdz36667", "Nhan-cpp", "huypham1042007-alt", "KhangCloudOps"}


def build_weighted_repos() -> list[dict]:
    owners = load_owners_from_pre(expect_count=9)
    for extra in EXTRA_OWNERS:
        if extra not in owners:
            owners.append(extra)
    repos = []
    for owner in owners:
        is_new = owner in NEW_ACCOUNTS
        repos.append(
            {
                "owner": owner,
                "repo": "geo-sweeps",
                "max_parallel": 6 if is_new else 20,
                "weight": 0.30 if is_new else 1.0,
                "auth": {"mode": "gh_default"},
            }
        )
    return repos


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-tag", default="bolt-z-wallpaper-v1")
    ap.add_argument("--budget", type=int, default=300)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--mode", default="Z", choices=["Z", "B", "S"])
    args = ap.parse_args()

    repo_root = EXP_DIR.parent.parent
    repos = build_weighted_repos()
    n_accts = len(repos)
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
                "slot": len(all_jobs) % n_accts,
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
        "stage": "dev30_wallpaper4",
        "budget": int(args.budget),
        "cpus": 3,
        "checker": bc.CHECKER_SHA256,
        "variants": VARIANTS,
        "jobs": all_jobs,
    }
    plan_name = "plan_wallpaper_dev30.json"
    (EXP_DIR / plan_name).write_text(json.dumps(plan_doc, indent=2) + "\n", encoding="utf-8")

    cmd = (
        "tr -d '\\r' < build_spyrrow_bigjump.sh > _build_bj.sh && "
        "bash _build_bj.sh > out/build.log 2>&1 && "
        "ln -sfn patched_bigjump patched && "
        "PYTHONPATH=patched python -c \"import spyrrow; assert hasattr(spyrrow, 'set_tuning')\" && "
        "python -B -u sweep_pair_runner.py plan.json ${{ matrix.batch }} out > out/process.log 2>&1"
    )

    payload_files = [
        {"source": "../hybrid_v1/frozen", "target": "frozen"},
        {"source": "../hybrid_v1/build/scripts/patch_spyrrow.py", "target": "patch_spyrrow.py"},
        {"source": "../periodic_x/periodic.rs", "target": "periodic.rs"},
        {"source": "../bigjump_v3/periodic_p2.rs", "target": "periodic_p2.rs"},
        {"source": "../bigjump_v3/fixed_box.rs", "target": "fixed_box.rs"},
        {"source": "../bigjump_v3/patch_spyrrow_bigjump.py", "target": "patch_spyrrow_bigjump.py"},
        {"source": "../bigjump_v3/build_spyrrow_bigjump.sh", "target": "build_spyrrow_bigjump.sh"},
        {"source": "../periodic_x/sweep_pair_runner.py", "target": "sweep_pair_runner.py"},
        {"source": "../bolt_z300/v1_300.py", "target": "v1_300.py"},
        {"source": "../bolt_z300/grade.py", "target": "grade.py"},
        {"source": "../bolt_z300/orientation.py", "target": "orientation.py"},
        {"source": "../bolt_z300/super_piece.py", "target": "super_piece.py"},
        {"source": "../bolt_z300/slp_compact.py", "target": "slp_compact.py"},
        {"source": "../bolt_z300/tile_v2.py", "target": "tile_v2.py"},
        {"source": "../periodic_x/unroll_periodic.py", "target": "unroll_periodic.py"},
        {"source": "../bigjump_v3/bigjump_lib.py", "target": "bigjump_lib.py"},
        {"source": "wallpaper_lib.py", "target": "wallpaper_lib.py"},
        {"source": "trial_wallpaper.py", "target": "trial.py"},
        {"source": plan_name, "target": "plan.json"},
    ]

    cfg = {
        "run_tag": args.run_tag,
        "branch_prefix": "codex/",
        "state_dir": "../../bench/work/wallpaper_router",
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
        "repos": repos,
        "payload_files": payload_files,
        "input_dir": "../../bench/data/dev",
        "input_target_prefix": "in",
        "jobs": orch_jobs,
    }
    cfg_name = "config_wallpaper_dev30.json"
    (EXP_DIR / cfg_name).write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {plan_name} ({len(all_jobs)} pairs = {len(VARIANTS)} variants x 30) and {cfg_name} ({n_accts} weighted accounts from pre.py)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

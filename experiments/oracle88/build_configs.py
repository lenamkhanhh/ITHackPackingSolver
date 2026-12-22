"""Generate standalone gha_orchestrator configs for the Oracle 88% Existence Probe."""

from __future__ import annotations

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PHASE0_DIR = Path("D:/Code/Code/AIO/Code/ZaloAIC/_publish/wt_bolt300_report/_publish_phase0")

REPOS = [
    {"owner": "lenamkhanhh", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "KenGieth", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "lenamkhanh070820072-cloud", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "thegayaic-cpu", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "user07080403-lab", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "wibulord2k7", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
]

ARMS = [
    ("direct_aligned_cont", 101),
    ("direct_prog_cont", 202),
    ("coarse_absorb", 303),
    ("comp_block_squeeze", 404),
]

PAYLOAD_FILES = [
    {"source": "oracle_worker.py", "target": "oracle_worker.py"},
    {"source": "../../experiments/hybrid_v1/frozen/checker/checker.py", "target": "checker/checker.py"},
    {"source": "../../experiments/hybrid_v1/frozen/solver/safety.py", "target": "solver/safety.py"},
    {
        "source": "../../experiments/hybrid_v1/frozen/solver/parity_i1/bin/sparrow_i1",
        "target": "bin/sparrow_i1",
        "executable": True,
    },
]


def load_cases() -> list[dict[str, object]]:
    plan = json.loads((PHASE0_DIR / "experiments/phase0/plan.json").read_text(encoding="utf-8"))
    v1_rows = {
        r["case_id"]: r
        for r in csv.DictReader((PHASE0_DIR / "results/phase0/V1_300S_1800S.csv").open(encoding="utf-8"))
    }
    geo_rows = {
        r["case"]: r
        for r in csv.DictReader((REPO / "docs/research/bolt300/GEOMETRY.csv").open(encoding="utf-8"))
    }

    cases = []
    for idx, c in enumerate(plan["cases"]):
        cid = c["case_id"]
        v1 = v1_rows[cid]
        g = geo_rows[cid]
        v300 = int(v1["old_n"])
        v1800 = int(v1["new_n"])
        wkit = float(g["w"])
        cases.append(
            {
                "index": idx,
                "case_id": cid,
                "group": v1["group"],
                "concavity_stratum": int(c["concavity_stratum"]),
                "weight": float(c["weight"]),
                "pieces_per_kit": int(g["pieces"]),
                "types": int(g["types"]),
                "concavity": float(g["concavity"]),
                "w_kit_pct": wkit,
                "cap_buf": int(g["cap"]),
                "v1_300_n": v300,
                "v1_300_cov_pct": float(v1["old_coverage_pct"]),
                "v1_1800_n": v1800,
                "v1_1800_cov_pct": float(v1["new_coverage_pct"]),
                "target_n": v1800 + 1,
                "target_cov_pct": round((v1800 + 1) * wkit, 4),
                "target_p2_cov_pct": round((v1800 + 2) * wkit, 4),
            }
        )
    return cases


def build_config(
    *,
    run_tag: str,
    cases: list[dict[str, object]],
    repos: list[dict[str, object]],
    budget_s: int,
    timeout_min: int,
) -> dict[str, object]:
    jobs = []
    for c in cases:
        for arm, seed_base in ARMS:
            batch_id = f"c{int(c['index']):02d}_{c['case_id']}_{arm}"
            jobs.append(
                {
                    "batch_id": batch_id,
                    "estimated_s": budget_s,
                    "runs_per_job": 1,
                    "solver_budget_s": budget_s,
                    "inputs": [f"{c['case_id']}.json"],
                    "params": {
                        "case_id": c["case_id"],
                        "arm": arm,
                        "v1_300_n": c["v1_300_n"],
                        "v1_1800_n": c["v1_1800_n"],
                        "target_n": c["target_n"],
                        "seed": seed_base + int(c["index"]),
                    },
                }
            )
    return {
        "run_tag": run_tag,
        "branch_prefix": "codex/",
        "state_dir": "../../bench/work/oracle88_state",
        "artifact_prefix": "multi-",
        "artifact_retention_days": 7,
        "command": "python -u oracle_worker.py ${{ matrix.batch }}",
        "compute": {
            "cpus": 4,
            "solver_budget_s": budget_s,
            "runs_per_job": 1,
            "overhead_minutes": 10,
            "workflow_timeout_minutes": timeout_min,
            "runs_on": "ubuntu-24.04",
            "python_version": "3.12",
            "pip_packages": ["numpy==2.3.5", "shapely==2.1.2"],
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
        "input_dir": "../../bench/data/btc",
        "input_target_prefix": "in",
        "payload_files": PAYLOAD_FILES,
        "jobs": jobs,
    }


def main() -> int:
    cases = load_cases()
    (HERE / "cases_25.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")

    # 1. Micro-smoke: 1 small case (set_000938, 195 pcs at n+1) x 4 arms = 4 jobs, 90s
    smoke_case = [c for c in cases if c["case_id"] == "set_000938"]
    assert len(smoke_case) == 1
    smoke_cfg = build_config(
        run_tag="oracle88-smoke-v2",
        cases=smoke_case,
        repos=REPOS[:1],
        budget_s=90,
        timeout_min=15,
    )
    (HERE / "smoke_oracle_config.json").write_text(
        json.dumps(smoke_cfg, indent=2) + "\n", encoding="utf-8"
    )

    # 2. Full 25-case Oracle Probe: 25 x 4 = 100 jobs across 6 repos (17/17/17/17/16/16 <= 20), 600s
    full_cfg = build_config(
        run_tag="oracle88-full-v1",
        cases=cases,
        repos=REPOS,
        budget_s=600,
        timeout_min=25,
    )
    (HERE / "oracle88_config.json").write_text(
        json.dumps(full_cfg, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Generated cases_25.json ({len(cases)} cases), smoke (4 jobs), full ({len(full_cfg['jobs'])} jobs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

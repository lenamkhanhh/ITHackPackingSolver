"""Build the 7-case razor-close DEV30 Periodic-X POC plan and gha_orchestrator config.

Strictly reads ONLY `bench/data/dev/set_XXXXXX.json` (NEVER `locked` / `test_locked`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

from shapely.geometry import Polygon

CHECKER_SHA256 = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"

# The 7 razor-close DEV30 cases requiring < +1.0 pp continuous density to break +1 kit!
TARGET_CASES = [
    "set_000465",
    "set_000633",
    "set_000850",
    "set_000347",
    "set_000588",
    "set_000384",
    "set_000155",
]

SIX_REPOS = [
    {"owner": "lenamkhanhh", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "KenGieth", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "lenamkhanh070820072-cloud", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "thegayaic-cpu", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "user07080403-lab", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
    {"owner": "wibulord2k7", "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}},
]

PIP_PACKAGES = [
    "numpy==2.3.5",
    "shapely==2.1.2",
    "psutil==7.2.2",
    "scipy==1.16.3",
    "threadpoolctl==3.6.0",
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def choose_tile_k(
    target_n: int,
    pieces_per_kit: int,
    *,
    strategy: str = "small_k",
    inp_data: dict | None = None,
) -> int:
    """Pick ideal tile size `k`:
      - `small_k`: smallest geometrically feasible `k` (`P_k > max_min_rotated_width + 15 mm`),
        maximizing periodic wall-tax elimination AND search speed!
      - `medium_k`: ~56 pieces/tile (POC-1 baseline).
    """
    if strategy == "small_k" and inp_data is not None:
        W = float(inp_data["W"])
        area = 0.0
        max_min_w = 0.0
        max_max_w = 0.0
        for p in inp_data["pieces"]:
            if "radius" in p:
                r = float(p["radius"])
                area += math.pi * r * r * int(p["quantity"])
                max_min_w = max(max_min_w, 2.0 * r)
                max_max_w = max(max_max_w, 2.0 * r)
            else:
                g = Polygon(p["vertices"])
                area += g.area * int(p["quantity"])
                mrr = list(g.minimum_rotated_rectangle.exterior.coords)
                e1 = math.hypot(mrr[1][0] - mrr[0][0], mrr[1][1] - mrr[0][1])
                e2 = math.hypot(mrr[2][0] - mrr[1][0], mrr[2][1] - mrr[1][1])
                max_min_w = max(max_min_w, min(e1, e2))
                max_max_w = max(max_max_w, max(e1, e2))
        p1_est = area / (W * 0.89)
        min_period_target = max(max_min_w + 20.0, 0.65 * max_max_w)
        k_min = max(1, math.ceil(min_period_target / max(1.0, p1_est)))
        return max(1, min(target_n // 2, k_min))

    guess = max(1, min(target_n, round(56.0 / max(1, pieces_per_kit))))
    divisors = [
        d
        for d in range(1, target_n)
        if target_n % d == 0 and (target_n // d) >= 2 and 24 <= d * pieces_per_kit <= 88
    ]
    if divisors:
        return min(divisors, key=lambda d: (abs(d * pieces_per_kit - 56), abs(d - guess)))
    return max(1, min(target_n // 2, guess))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-tag", default="periodic-x-poc2-v1")
    ap.add_argument("--strategy", default="small_k", choices=["small_k", "medium_k"])
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--disc-s", type=int, default=60)
    ap.add_argument("--tile-sq-s", type=int, default=30)
    ap.add_argument("--endcap-s", type=int, default=80)
    ap.add_argument("--pin-cap-s", type=int, default=30)
    args = ap.parse_args()

    exp_dir = Path(__file__).resolve().parent
    repo_root = exp_dir.parent.parent
    checker_path = repo_root / "experiments" / "hybrid_v1" / "frozen" / "checker" / "checker.py"
    if sha256_file(checker_path) != CHECKER_SHA256:
        raise RuntimeError("Frozen checker SHA-256 mismatch")

    # Load known best_n from the 90-pair DEV30 3-seed confirmation report
    report_path = (
        repo_root / "bench" / "work" / "bolt_z300" / "bolt-z300-final-dev30-3seed" / "report_dev30_3seed.json"
    )
    rep = json.loads(report_path.read_text(encoding="utf-8"))
    best_by_case: dict[str, int] = {}
    feats_by_case: dict[str, dict] = {}
    sha_by_case: dict[str, str] = {}
    for p in rep["pairs"]:
        c = p["spec"]["case"]
        n_best = max(int(p["v1"]["n"]), int(p["trial"]["n"]))
        best_by_case[c] = max(best_by_case.get(c, 0), n_best)
        feats_by_case[c] = p["spec"]["features"]
        sha_by_case[c] = p["spec"]["sha256"]

    jobs = []
    orch_jobs = []
    for idx, cid in enumerate(TARGET_CASES):
        inp = repo_root / "bench" / "data" / "dev" / f"{cid}.json"
        actual_sha = sha256_file(inp)
        if actual_sha != sha_by_case[cid]:
            raise RuntimeError(f"SHA mismatch for {cid}")
        best_n = best_by_case[cid]
        target_n = best_n + 1
        ppk = int(feats_by_case[cid]["pieces_per_kit"])
        inp_data = json.loads(inp.read_text(encoding="utf-8-sig"))
        k = choose_tile_k(target_n, ppk, strategy=args.strategy, inp_data=inp_data)
        order = ["flat", "periodic"] if (idx % 2 == 0) else ["periodic", "flat"]
        job_id = f"{cid}_k{k}_n{target_n}"
        jobs.append({
            "job": job_id,
            "case": cid,
            "sha256": actual_sha,
            "best_n": best_n,
            "target_n": target_n,
            "k": k,
            "q": target_n // k,
            "rem": target_n % k,
            "pieces_per_kit": ppk,
            "pieces_in_tile": k * ppk,
            "kit_area_mm2": feats_by_case[cid]["kit_area_mm2"],
            "req_density_pct": round(target_n * feats_by_case[cid]["kit_area_mm2"] / (float(inp_data["L"]) * float(inp_data["W"])) * 100.0, 3),
            "seed": int(args.seed),
            "order": order,
        })
        orch_jobs.append({
            "batch_id": job_id,
            "estimated_s": (args.disc_s + args.tile_sq_s + args.endcap_s) * 2 + 280,
            "runs_per_job": 2,
            "solver_budget_s": args.disc_s + args.tile_sq_s + args.endcap_s,
            "inputs": [f"{cid}.json"],
            "params": {"case": cid, "k": k, "target_n": target_n, "order": order},
        })

    plan_doc = {
        "stage": "periodic_x_poc7",
        "cpus": 3,
        "disc_s": int(args.disc_s),
        "tile_sq_s": int(args.tile_sq_s),
        "endcap_s": int(args.endcap_s),
        "pin_cap_s": int(args.pin_cap_s),
        "checker": CHECKER_SHA256,
        "jobs": jobs,
    }
    plan_file = exp_dir / "plan_poc7.json"
    plan_file.write_text(json.dumps(plan_doc, indent=2) + "\n", encoding="utf-8")

    cmd = (
        "tr -d '\\r' < build_spyrrow_periodic.sh > _build_per.sh && "
        "bash _build_per.sh > out/build.log 2>&1 && "
        "python -B -u poc_runner.py plan.json ${{ matrix.batch }} out > out/process.log 2>&1"
    )
    payload_files = [
        {"source": "../hybrid_v1/frozen", "target": "frozen"},
        {"source": "../hybrid_v1/build/scripts/patch_spyrrow.py", "target": "patch_spyrrow.py"},
        {"source": "periodic.rs", "target": "periodic.rs"},
        {"source": "patch_spyrrow_periodic.py", "target": "patch_spyrrow_periodic.py"},
        {"source": "build_spyrrow_periodic.sh", "target": "build_spyrrow_periodic.sh"},
        {"source": "../bolt_z300/orientation.py", "target": "orientation.py"},
        {"source": "../bolt_z300/slp_compact.py", "target": "slp_compact.py"},
        {"source": "../bolt_z300/tile_v2.py", "target": "tile_v2.py"},
        {"source": "unroll_periodic.py", "target": "unroll_periodic.py"},
        {"source": "poc_runner.py", "target": "poc_runner.py"},
        {"source": "plan_poc7.json", "target": "plan.json"},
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
            "solver_budget_s": args.disc_s + args.tile_sq_s + args.endcap_s,
            "runs_per_job": 2,
            "overhead_minutes": 15,
            "workflow_timeout_minutes": 25,
            "runs_on": "ubuntu-24.04",
            "python_version": "3.12",
            "pip_packages": PIP_PACKAGES,
            "env": {"BOLT_ORIENTATION_MODE": "Z"},
        },
        "encryption": {
            "secret_name": "MVP_ARTIFACT_KEY",
            "key_env": "MVP_ARTIFACT_KEY",
            "key_file_env": "MVP_ARTIFACT_KEY_FILE",
            "auto_discover_git_key": True,
            "cipher": "aes-256-cbc",
            "pbkdf2_iter": 200000,
        },
        "repos": SIX_REPOS,
        "payload_files": payload_files,
        "input_dir": "../../bench/data/dev",
        "input_target_prefix": "in",
        "jobs": orch_jobs,
    }
    cfg_file = exp_dir / "config_poc7.json"
    cfg_file.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {plan_file.name} and {cfg_file.name} ({len(jobs)} jobs across {len(SIX_REPOS)} accounts):")
    for j in jobs:
        print(
            f"  {j['case']}: best_n={j['best_n']} -> target_n={j['target_n']} "
            f"(k={j['k']}, q={j['q']}, rem={j['rem']}, tile_pcs={j['pieces_in_tile']}, req_dens={j['req_density_pct']:.2f}%)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

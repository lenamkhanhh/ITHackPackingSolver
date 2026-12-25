"""Unified 11-account (192 slots/wave) config & plan builder for BOLT-Z-WALLPAPER v2.1:
  - `--suite wp21_ablation`: 5 variants x DEV30 = 150 pairs (1 single wave!) vs V1-300s
  - `--suite confirm5`:      1 champion x DEV30 x 5 seeds = 150 pairs (1 single wave!) vs V1-300s
  - `--suite dev100`:        1 champion x ALL 100 dev cases (manifest split=='dev') vs V1-300s
  - `--suite mode_bs`:       Mode B ({0,180}) + Mode S ({0}) paired Wallpaper vs Flat-Only on DEV30
  - `confirm5 --cases ... --variants ...`: case-filtered wave, written to plan_/config_<run-tag>.json
  - `dev100 --variants A B`: in-wave H2H of several variants on BTC60, written to plan_/config_<run-tag>.json

Strictly reads ONLY `bench/splits/manifest.jsonl` dev entries (`data/dev/set_XXXXXX.json`).
NEVER touches `bench/data/locked/` or `test_locked`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

EXP_DIR = Path(__file__).resolve().parent
BOLT_DIR = EXP_DIR.parent / "bolt_z300"
BJ_DIR = EXP_DIR.parent / "bigjump_v3"
sys.path.insert(0, str(BOLT_DIR))
sys.path.insert(0, str(BJ_DIR))

import build_configs as bc  # noqa: E402
from repos_9acc import build_weighted_repos  # noqa: E402

WP21_VARIANTS = [
    "wp21_cleanfix",
    "wp21_remtax",
    "wp21_multistart",
    "wp21_dualwall_p2",
    "wp21_ms_dual",
]
CONFIRM5_SEEDS = [42, 271828, 314159, 161803, 141421]
# Grain tolerance (deg) of the wp22 grain-tilt variants; must match VARIANT_PROFILES[...]["tilt_deg"]
# in trial_wallpaper.py (unit-tested). The pair runner grades both sides with this tolerance.
WP22_TILT_DEG = {"wp22_flat_tilt1": 1.0, "wp22_flat_tilt2": 2.0}


def filter_cases(jobs: list[dict], cases: list[str] | None) -> list[dict]:
    """Keep jobs whose `case` is in `cases` (None = all). Unknown case ids are an error, not a silent empty wave."""
    if not cases:
        return list(jobs)
    known = {j["case"] for j in jobs}
    missing = [c for c in cases if c not in known]
    if missing:
        raise SystemExit(f"--cases not in this suite: {missing}")
    keep = set(cases)
    return [j for j in jobs if j["case"] in keep]


def wants_own_files(cases: list[str] | None, variants: list[str] | None) -> bool:
    """Any `--cases` or `--variants` run writes plan_/config_<run-tag>.json, never the committed suite files."""
    return bool(cases) or bool(variants)


def output_names(suite: str, run_tag: str, *, filtered: bool) -> tuple[str, str]:
    """Plan/config file names; a case-filtered wave gets its own files so the committed suite files stay intact."""
    if not filtered:
        return f"plan_{suite}.json", f"config_{suite}.json"
    tag = re.sub(r"[^A-Za-z0-9_.-]+", "_", run_tag)
    return f"plan_{tag}.json", f"config_{tag}.json"


def build_mini_garment_cases(repo_root: Path) -> list[dict]:
    """Cases of the Mini Real-Garment Suite (`bench/splits/mini_garment_manifest.jsonl`), SHA-checked.

    Kept apart from BTC60: own manifest, own input dir (`bench/data/mini_garment`), own scoreboard.
    """
    manifest_path = repo_root / "bench" / "splits" / "mini_garment_manifest.jsonl"
    cases = []
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        cid = str(r["id"])
        if not re.fullmatch(r"mg_[ABC]\d{2}_[A-Za-z0-9_]+", cid):
            raise ValueError(f"Unexpected mini_garment id: {cid}")
        inp_file = repo_root / "bench" / "data" / "mini_garment" / f"{cid}.json"
        if r.get("file") and Path(str(r["file"])).name != inp_file.name:
            raise ValueError(f"Manifest file/id mismatch for {cid}: {r['file']}")
        sha = bc.sha256_file(inp_file)
        if sha != r["sha256"]:
            raise RuntimeError(f"Input SHA-256 drift for {cid}")
        cases.append({"case": cid, "group": str(r["group"]), "family": cid, "sha256": sha, "features": r.get("features", {})})
    cases.sort(key=lambda c: c["case"])
    return cases


def build_realgarment_v2_cases(repo_root: Path) -> list[dict]:
    """Cases of RealGarment v2 (`bench/data/realgarment_v2/manifest.json`), SHA-checked with per-case rotation."""
    rg_dir = repo_root / "bench" / "data" / "realgarment_v2"
    manifest = json.loads((rg_dir / "manifest.json").read_text(encoding="utf-8"))
    cases = []
    for r in manifest["rows"]:
        cid = str(r["id"])
        mode = str(r["rotation"])
        if mode not in ("Z", "B", "S"):
            raise ValueError(f"Unexpected rotation mode for {cid}: {mode!r}")
        inp_file = rg_dir / f"{cid}.json"
        if r.get("file") and Path(str(r["file"])).name != inp_file.name:
            raise ValueError(f"Manifest file/id mismatch for {cid}: {r['file']}")
        sha = bc.sha256_file(inp_file)
        if sha != r["sha256"]:
            raise RuntimeError(f"Input SHA-256 drift for {cid}")
        cases.append({
            "case": cid,
            "group": str(r["family"]),
            "family": str(r.get("garment", cid)),
            "mode": mode,
            "sha256": sha,
            "features": r.get("features", {}),
        })
    cases.sort(key=lambda c: c["case"])
    return cases


def build_dev100_cases(repo_root: Path) -> list[dict]:
    checker_path = repo_root / "experiments" / "hybrid_v1" / "frozen" / "checker" / "checker.py"
    if bc.sha256_file(checker_path) != bc.CHECKER_SHA256:
        raise RuntimeError("Frozen checker SHA-256 mismatch")

    pool = []
    manifest_path = repo_root / "bench" / "splits" / "manifest.jsonl"
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if "data/dev/set_" not in line:
            continue
        r = json.loads(line)
        cid = r["id"]
        if r["split"] != "dev" or r["group"] != "BTC" or r["kind"] != "canonical":
            continue
        if not re.fullmatch(r"set_\d{6}", cid) or r["input_path"] != f"data/dev/{cid}.json":
            raise ValueError(f"Unexpected dev entry: {cid}")
        inp_file = repo_root / "bench" / r["input_path"]
        if bc.sha256_file(inp_file) != r["input_sha256"]:
            raise RuntimeError(f"Input SHA-256 drift for {cid}")
        pool.append(r)

    pool.sort(key=lambda r: (r["features"]["pieces_per_kit"], r["id"]))
    n_pool = len(pool)
    cases = []
    for idx, r in enumerate(pool):
        grp = min(4, (idx * 5) // max(1, n_pool))
        cases.append(
            {
                "case": r["id"],
                "group": grp,
                "family": r["family"],
                "sha256": r["input_sha256"],
                "features": r["features"],
            }
        )
    return cases


def build_dev100_jobs(
    cases: list[dict],
    seeds: list[int],
    variants: list[str],
    *,
    dev30_ids: set[str],
    n_accts: int,
    budget: int,
    unseen_seed2: int | None = None,
) -> tuple[list[dict], list[dict]]:
    """(plan jobs, orchestrator jobs) for dev100: each variant on every (case, seed), each job paired vs V1.

    One variant gives the historical jobs unchanged. With several variants the v1/trial order also flips per
    variant (as in confirm5), so each (case, seed) runs once in each order across a two-variant H2H.
    """
    all_jobs: list[dict] = []
    orch_jobs: list[dict] = []
    for v_idx, variant in enumerate(variants):
        for c_idx, c in enumerate(cases):
            c_seeds = list(seeds)
            if unseen_seed2 is not None and c["case"] not in dev30_ids and unseen_seed2 not in c_seeds:
                c_seeds.append(int(unseen_seed2))
            for s_idx, seed in enumerate(c_seeds):
                job_id = f"{variant}__{c['case']}_{seed}"
                order = ["v1", "trial"][:: (-1 if (c_idx + s_idx + v_idx) % 2 else 1)]
                all_jobs.append({
                    **c,
                    "seed": int(seed),
                    "in_dev30": c["case"] in dev30_ids,
                    "variant": variant,
                    "job": job_id,
                    "order": order,
                    "slot": len(all_jobs) % n_accts,
                })
                orch_jobs.append({
                    "batch_id": job_id,
                    "estimated_s": budget * 2 + 60,
                    "runs_per_job": 2,
                    "solver_budget_s": budget,
                    "inputs": [f"{c['case']}.json"],
                    "params": {"variant": variant, "case": c["case"], "group": c["group"], "seed": int(seed), "order": order},
                })
    return all_jobs, orch_jobs


def build_dev_extra_cases(repo_root: Path) -> tuple[list[dict], list[dict]]:
    """Return (30 unseen canonical BTC dev families, 40 canonical stress dev cases)."""
    checker_path = repo_root / "experiments" / "hybrid_v1" / "frozen" / "checker" / "checker.py"
    if bc.sha256_file(checker_path) != bc.CHECKER_SHA256:
        raise RuntimeError("Frozen checker SHA-256 mismatch")

    dev30_ids = {j["case"] for j in bc.build_dev_plan(repo_root, seeds=[42], budget=300, smoke=False)["jobs"]}
    unseen_btc = []
    stress = []
    manifest_path = repo_root / "bench" / "splits" / "manifest.jsonl"
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if "data/dev/" not in line:
            continue
        r = json.loads(line)
        if r.get("split") != "dev" or r.get("kind") != "canonical":
            continue
        cid = r["id"]
        inp_file = repo_root / "bench" / r["input_path"]
        if bc.sha256_file(inp_file) != r["input_sha256"]:
            raise RuntimeError(f"Input SHA-256 drift for {cid}")
        rec = {
            "case": cid,
            "group": r["group"],
            "family": r["family"],
            "sha256": r["input_sha256"],
            "features": r["features"],
        }
        if r["group"] == "BTC":
            if cid not in dev30_ids:
                unseen_btc.append(rec)
        else:
            stress.append(rec)
    unseen_btc.sort(key=lambda x: x["case"])
    stress.sort(key=lambda x: x["case"])
    return unseen_btc, stress


def needs_cavity_module(variants: list[str]) -> bool:
    """wp22_cavity imports cavity_lns at run time, so its waves must ship the module; other waves stay byte-identical."""
    return any(str(v).startswith("wp22_cavity") for v in variants if v)


def needs_wp23_module(variants: list[str]) -> bool:
    """wp23_* variants need the compactor in the spyrrow build: ship its patch + Rust source; other waves unchanged."""
    return any(str(v).startswith("wp23_") for v in variants if v)


def _common_payload_files(
    plan_name: str, runner_file: str, *, with_cavity: bool = False, with_wp23: bool = False
) -> list[dict[str, str]]:
    files = [
        {"source": "../hybrid_v1/frozen", "target": "frozen"},
        {"source": "../hybrid_v1/build/scripts/patch_spyrrow.py", "target": "patch_spyrrow.py"},
        {"source": "../periodic_x/periodic.rs", "target": "periodic.rs"},
        {"source": "../bigjump_v3/periodic_p2.rs", "target": "periodic_p2.rs"},
        {"source": "../bigjump_v3/fixed_box.rs", "target": "fixed_box.rs"},
        {"source": "../bigjump_v3/patch_spyrrow_bigjump.py", "target": "patch_spyrrow_bigjump.py"},
        {"source": "../bigjump_v3/build_spyrrow_bigjump.sh", "target": "build_spyrrow_bigjump.sh"},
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
    if with_cavity:
        files.append({"source": "../wp22_opus_r2/cavity/cavity_lns.py", "target": "cavity_lns.py"})
    if with_wp23:
        # found by patch_spyrrow_bigjump.find_wp23() next to it in the flat payload
        files.append({"source": "../wp23_opus_rust/patch_spyrrow_wp23.py", "target": "patch_spyrrow_wp23.py"})
        files.append({"source": "../wp23_opus_rust/continuous_compact.rs", "target": "continuous_compact.rs"})
    if runner_file == "bs_pair_runner.py":
        files.append({"source": "bs_pair_runner.py", "target": "bs_pair_runner.py"})
    elif runner_file == "finals_smoke_runner.py":
        files.append({"source": "bs_pair_runner.py", "target": "bs_pair_runner.py"})
        files.append({"source": "finals_solve.py", "target": "finals_solve.py"})
        files.append({"source": "trial_wallpaper.py", "target": "trial_wallpaper.py"})
        files.append({"source": "finals_smoke_runner.py", "target": "finals_smoke_runner.py"})
    else:
        files.append({"source": "../periodic_x/sweep_pair_runner.py", "target": "sweep_pair_runner.py"})
    return files


def encryption_block(secret_name: str = "MVP_ARTIFACT_KEY",
                     key_filename: str = "ithack-mvp-dataset-20261213-artifact.key") -> dict:
    """Orchestrator `encryption` section; the defaults give the historical block byte for byte."""
    block: dict = {
        "secret_name": secret_name,
        "key_env": secret_name,
        "key_file_env": f"{secret_name}_FILE",
        "auto_discover_git_key": True,
        "cipher": "aes-256-cbc",
        "pbkdf2_iter": 200000,
    }
    if key_filename != "ithack-mvp-dataset-20261213-artifact.key":
        block["git_key_filename"] = key_filename
    return block


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--suite", required=True, choices=["wp21_ablation", "confirm5", "dev100", "dev_extra", "mode_bs", "mini_garment", "realgarment_v2", "rg2_z_vs_v1", "btc60_h2h", "finals_smoke"]
    )
    ap.add_argument("--run-tag", required=True)
    ap.add_argument("--variant", default="wp21_cleanfix")
    ap.add_argument("--base-variant", default="wp21_flat_only", help="mode_bs / mini_garment baseline variant")
    ap.add_argument("--modes", nargs="+", default=None, help="mode_bs: B S (default); mini_garment: Z B S (default)")
    ap.add_argument("--budget", type=int, default=300)
    ap.add_argument("--seeds", type=int, nargs="+", default=None)
    ap.add_argument("--unseen-seed2", type=int, default=None)
    ap.add_argument("--cases", nargs="+", default=None,
                    help="confirm5 / mini_garment: keep just these cases; plan/config then go to plan_/config_<run-tag>.json")
    ap.add_argument("--variants", nargs="+", default=None,
                    help="confirm5 / dev100: several variants (each paired vs V1); plan/config go to plan_/config_<run-tag>.json")
    ap.add_argument("--secret-name", default="MVP_ARTIFACT_KEY",
                    help="Actions secret holding the payload key; a non-default name also reads the local key from "
                         "env <name> / <name>_FILE or <git-common-dir>/<--key-filename>")
    ap.add_argument("--key-filename", default="ithack-mvp-dataset-20261213-artifact.key")
    args = ap.parse_args()
    if args.cases and args.suite not in ("confirm5", "mini_garment", "realgarment_v2"):
        raise SystemExit("--cases is only supported with --suite confirm5, mini_garment or realgarment_v2")
    if args.variants and args.suite not in ("confirm5", "dev100"):
        raise SystemExit("--variants is only supported with --suite confirm5 or dev100")
    for m in args.modes or []:
        if m not in ("Z", "B", "S"):
            raise SystemExit(f"Unknown mode {m!r}")

    repo_root = EXP_DIR.parent.parent
    repos = build_weighted_repos()
    n_accts = len(repos)

    all_jobs: list[dict] = []
    orch_jobs: list[dict] = []
    variants_list: list[str] = []
    runner_file = "sweep_pair_runner.py"
    env_mode = "Z"
    input_dir = "../../bench/data/dev"

    if args.suite == "wp21_ablation":
        seeds = args.seeds or [42]
        base_plan = bc.build_dev_plan(repo_root, seeds=seeds, budget=args.budget, smoke=False)
        variants_list = list(WP21_VARIANTS)
        for v_idx, variant in enumerate(variants_list):
            for j_idx, base_j in enumerate(base_plan["jobs"]):
                job_id = f"{variant}__{base_j['job']}"
                order = ["v1", "trial"][:: (-1 if (j_idx + v_idx) % 2 else 1)]
                all_jobs.append({**base_j, "variant": variant, "job": job_id, "order": order, "slot": len(all_jobs) % n_accts})
                orch_jobs.append({
                    "batch_id": job_id,
                    "estimated_s": args.budget * 2 + 60,
                    "runs_per_job": 2,
                    "solver_budget_s": args.budget,
                    "inputs": [f"{base_j['case']}.json"],
                    "params": {"variant": variant, "case": base_j["case"], "group": base_j["group"], "seed": base_j["seed"], "order": order},
                })
    elif args.suite == "confirm5":
        seeds = args.seeds or CONFIRM5_SEEDS
        base_plan = bc.build_dev_plan(repo_root, seeds=seeds, budget=args.budget, smoke=False)
        base_jobs = filter_cases(base_plan["jobs"], args.cases)
        variants_list = list(args.variants or [args.variant])
        for v_idx, variant in enumerate(variants_list):
            for j_idx, base_j in enumerate(base_jobs):
                job_id = f"{variant}__{base_j['job']}"
                order = ["v1", "trial"][:: (-1 if (j_idx + v_idx) % 2 else 1)]
                all_jobs.append({**base_j, "variant": variant, "job": job_id, "order": order, "slot": len(all_jobs) % n_accts})
                orch_jobs.append({
                    "batch_id": job_id,
                    "estimated_s": args.budget * 2 + 60,
                    "runs_per_job": 2,
                    "solver_budget_s": args.budget,
                    "inputs": [f"{base_j['case']}.json"],
                    "params": {"variant": variant, "case": base_j["case"], "group": base_j["group"], "seed": base_j["seed"], "order": order},
                })
    elif args.suite == "dev100":
        seeds = args.seeds or [42]
        cases = build_dev100_cases(repo_root)
        dev30_ids = {j["case"] for j in bc.build_dev_plan(repo_root, seeds=[42], budget=args.budget, smoke=False)["jobs"]}
        variants_list = list(args.variants or [args.variant])
        all_jobs, orch_jobs = build_dev100_jobs(
            cases, seeds, variants_list, dev30_ids=dev30_ids, n_accts=n_accts, budget=args.budget,
            unseen_seed2=args.unseen_seed2,
        )
    elif args.suite == "dev_extra":
        unseen_btc, stress = build_dev_extra_cases(repo_root)
        variants_list = [args.variant]
        combined = [(c, 314159, "unseen_btc_s3") for c in unseen_btc] + [(c, 42, "stress_dev40") for c in stress]
        for idx, (c, seed, sub) in enumerate(combined):
            job_id = f"{args.variant}__{c['case']}_{seed}"
            order = ["v1", "trial"][:: (-1 if idx % 2 else 1)]
            all_jobs.append({
                **c,
                "seed": int(seed),
                "subset": sub,
                "variant": args.variant,
                "job": job_id,
                "order": order,
                "slot": idx % n_accts,
            })
            orch_jobs.append({
                "batch_id": job_id,
                "estimated_s": args.budget * 2 + 60,
                "runs_per_job": 2,
                "solver_budget_s": args.budget,
                "inputs": [f"{c['case']}.json"],
                "params": {"variant": args.variant, "subset": sub, "case": c["case"], "group": c["group"], "seed": int(seed), "order": order},
            })
    elif args.suite in ("mode_bs", "mini_garment"):
        runner_file = "bs_pair_runner.py"
        if args.suite == "mode_bs":
            seeds = args.seeds or [42, 271828]
            modes = tuple(args.modes or ("B", "S"))
            base_jobs = bc.build_dev_plan(repo_root, seeds=seeds, budget=args.budget, smoke=False)["jobs"]
        else:
            seeds = args.seeds or [42, 271828, 314159]
            modes = tuple(args.modes or ("Z", "B", "S"))
            input_dir = "../../bench/data/mini_garment"
            base_jobs = [
                {"job": f"{c['case']}_{seed}", "case": c["case"], "group": c["group"], "family": c["family"],
                 "sha256": c["sha256"], "seed": int(seed)}
                for seed in seeds
                for c in build_mini_garment_cases(repo_root)
            ]
            base_jobs = filter_cases(base_jobs, args.cases)
        variants_list = [f"mode{mode}_{args.variant}" for mode in modes]
        for m_idx, mode in enumerate(modes):
            v_label = f"mode{mode}_{args.variant}"
            # Same grain tolerance for both sides of a pair; 0 under Mode Z or for exact-lock variants.
            tilt = 0.0 if mode == "Z" else max(WP22_TILT_DEG.get(args.variant, 0.0), WP22_TILT_DEG.get(args.base_variant, 0.0))
            for j_idx, base_j in enumerate(base_jobs):
                job_id = f"{v_label}__{base_j['job']}"
                order = ["v1", "trial"][:: (-1 if (j_idx + m_idx) % 2 else 1)]
                all_jobs.append({
                    **base_j,
                    "mode": mode,
                    "base_variant": args.base_variant,
                    "variant": args.variant,
                    "variant_label": v_label,
                    "tilt_deg": tilt,
                    "job": job_id,
                    "order": order,
                    "slot": len(all_jobs) % n_accts,
                })
                orch_jobs.append({
                    "batch_id": job_id,
                    "estimated_s": args.budget * 2 + 60,
                    "runs_per_job": 2,
                    "solver_budget_s": args.budget,
                    "inputs": [f"{base_j['case']}.json"],
                    "params": {"mode": mode, "variant": args.variant, "case": base_j["case"], "group": base_j["group"], "seed": base_j["seed"], "order": order},
                })
    elif args.suite == "realgarment_v2":
        runner_file = "bs_pair_runner.py"
        input_dir = "../../bench/data/realgarment_v2"
        seeds = args.seeds or [42]
        rg_cases = filter_cases(build_realgarment_v2_cases(repo_root), args.cases)
        if args.modes:
            keep_modes = set(args.modes)
            rg_cases = [c for c in rg_cases if c["mode"] in keep_modes]
        variants_list = sorted({f"mode{c['mode']}_{args.variant}" for c in rg_cases})
        mode_counter: dict[str, int] = {}
        for seed in seeds:
            for c in rg_cases:
                mode = c["mode"]
                base_v = ("wp21_flat_only" if mode == "S" else "wp22_final_z") if args.base_variant == "finals_matrix" else args.base_variant
                m_idx = mode_counter.get(mode, 0)
                mode_counter[mode] = m_idx + 1
                v_label = f"mode{mode}_{args.variant}"
                tilt = 0.0 if mode == "Z" else max(WP22_TILT_DEG.get(args.variant, 0.0), WP22_TILT_DEG.get(base_v, 0.0))
                job_id = f"{v_label}__{c['case']}_{int(seed)}"
                order = ["v1", "trial"][:: (-1 if m_idx % 2 else 1)]
                all_jobs.append({
                    **c,
                    "seed": int(seed),
                    "base_variant": base_v,
                    "variant": args.variant,
                    "variant_label": v_label,
                    "tilt_deg": tilt,
                    "job": job_id,
                    "order": order,
                    "slot": len(all_jobs) % n_accts,
                })
                orch_jobs.append({
                    "batch_id": job_id,
                    "estimated_s": args.budget * 2 + 60,
                    "runs_per_job": 2,
                    "solver_budget_s": args.budget,
                    "inputs": [f"{c['case']}.json"],
                    "params": {"mode": mode, "base_variant": base_v, "variant": args.variant, "case": c["case"], "group": c["group"], "seed": int(seed), "order": order},
                })
    elif args.suite == "rg2_z_vs_v1":
        runner_file = "sweep_pair_runner.py"
        input_dir = "../../bench/data/realgarment_v2"
        env_mode = "Z"
        seeds = args.seeds or [42, 271828]
        z_cases = [c for c in build_realgarment_v2_cases(repo_root) if c["mode"] == "Z"]
        z_cases = filter_cases(z_cases, args.cases)
        variants_list = [args.variant]
        for c_idx, c in enumerate(z_cases):
            for s_idx, seed in enumerate(seeds):
                job_id = f"{args.variant}__{c['case']}_{int(seed)}"
                order = ["v1", "trial"][:: (-1 if (c_idx + s_idx) % 2 else 1)]
                all_jobs.append({
                    **c,
                    "seed": int(seed),
                    "variant": args.variant,
                    "job": job_id,
                    "order": order,
                    "slot": len(all_jobs) % n_accts,
                })
                orch_jobs.append({
                    "batch_id": job_id,
                    "estimated_s": args.budget * 2 + 60,
                    "runs_per_job": 2,
                    "solver_budget_s": args.budget,
                    "inputs": [f"{c['case']}.json"],
                    "params": {"variant": args.variant, "case": c["case"], "group": c["group"], "seed": int(seed), "order": order},
                })
    elif args.suite == "finals_smoke":
        runner_file = "finals_smoke_runner.py"
        input_dir = "../../bench/data/realgarment_v2"
        env_mode = "Z"
        rg_by_id = {c["case"]: c for c in build_realgarment_v2_cases(repo_root)}
        smoke_specs = [
            ("mode_z_poly", "rg2_001_rg_jeans_classic_XS_rotZ", False),
            ("mode_b_poly", "rg2_011_rg_tshirt_uniform_M_L_rotB", False),
            ("mode_s_poly", "rg2_005_rg_shirt_raglan_XL_rotS", False),
            ("circle_radius", "rg2_093_up_barrel_duffel_one_size_rotZ", False),
            ("w_gt_l_rot", "rg2_017_rg_shirt_short_sleeve_XS_rotZ", True),
        ]
        seed = int((args.seeds or [42])[0])
        variants_list = ["finals_solve_auto"]
        for idx, (label, cid, swap_lw) in enumerate(smoke_specs):
            if cid not in rg_by_id:
                raise SystemExit(f"Smoke case missing from RealGarment v2: {cid}")
            c = rg_by_id[cid]
            job_id = f"smoke_{label}__{cid}_{seed}"
            all_jobs.append({
                **c,
                "label": label,
                "swap_lw": bool(swap_lw),
                "seed": seed,
                "tilt_deg": 0.0,
                "job": job_id,
                "slot": idx % n_accts,
            })
            orch_jobs.append({
                "batch_id": job_id,
                "estimated_s": args.budget + 60,
                "runs_per_job": 1,
                "solver_budget_s": args.budget,
                "inputs": [f"{cid}.json"],
                "params": {"label": label, "mode": c["mode"], "swap_lw": bool(swap_lw), "case": cid, "seed": seed},
            })
    elif args.suite == "btc60_h2h":
        runner_file = "bs_pair_runner.py"
        input_dir = "../../bench/data/dev"
        seeds = args.seeds or [42, 662607]
        cases = build_dev100_cases(repo_root)
        dev30_ids = {j["case"] for j in bc.build_dev_plan(repo_root, seeds=[42], budget=args.budget, smoke=False)["jobs"]}
        variants_list = [f"modeZ_{args.base_variant}_vs_{args.variant}"]
        for c_idx, c in enumerate(cases):
            for s_idx, seed in enumerate(seeds):
                job_id = f"h2h_{args.variant}__{c['case']}_{int(seed)}"
                order = ["v1", "trial"][:: (-1 if (c_idx + s_idx) % 2 else 1)]
                all_jobs.append({
                    **c,
                    "seed": int(seed),
                    "in_dev30": c["case"] in dev30_ids,
                    "mode": "Z",
                    "base_variant": args.base_variant,
                    "variant": args.variant,
                    "variant_label": variants_list[0],
                    "tilt_deg": 0.0,
                    "job": job_id,
                    "order": order,
                    "slot": len(all_jobs) % n_accts,
                })
                orch_jobs.append({
                    "batch_id": job_id,
                    "estimated_s": args.budget * 2 + 60,
                    "runs_per_job": 2,
                    "solver_budget_s": args.budget,
                    "inputs": [f"{c['case']}.json"],
                    "params": {"mode": "Z", "base_variant": args.base_variant, "variant": args.variant, "case": c["case"], "group": c["group"], "seed": int(seed), "order": order},
                })

    own_files = wants_own_files(args.cases, args.variants) or (args.suite in ("realgarment_v2", "rg2_z_vs_v1", "btc60_h2h") and args.run_tag != args.suite)
    plan_name, cfg_name = output_names(args.suite, args.run_tag, filtered=own_files)
    plan_doc = {
        "stage": args.suite,
        "budget": int(args.budget),
        "cpus": 3,
        "checker": bc.CHECKER_SHA256,
        "variants": variants_list,
        "jobs": all_jobs,
    }
    (EXP_DIR / plan_name).write_text(json.dumps(plan_doc, indent=2) + "\n", encoding="utf-8")

    all_variants = [args.variant, args.base_variant, *(args.variants or [])]
    with_wp23 = needs_wp23_module(all_variants)
    # a wp23 wave must fail fast if its build lost the compactor (no silent fallback to wp22 behaviour)
    import_check = (
        "assert hasattr(spyrrow, 'set_tuning') and getattr(spyrrow, '__wp23_cc__', False)"
        if with_wp23
        else "assert hasattr(spyrrow, 'set_tuning')"
    )
    cmd = (
        "tr -d '\\r' < build_spyrrow_bigjump.sh > _build_bj.sh && "
        "bash _build_bj.sh > out/build.log 2>&1 && "
        "ln -sfn patched_bigjump patched && "
        f"PYTHONPATH=patched python -c \"import spyrrow; {import_check}\" && "
        f"python -B -u {runner_file} plan.json ${{{{ matrix.batch }}}} out > out/process.log 2>&1"
    )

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
            "env": {"BOLT_ORIENTATION_MODE": env_mode},
        },
        "encryption": encryption_block(args.secret_name, args.key_filename),
        "repos": repos,
        "payload_files": _common_payload_files(
            plan_name, runner_file, with_cavity=needs_cavity_module(all_variants), with_wp23=with_wp23
        ),
        "input_dir": input_dir,
        "input_target_prefix": "in",
        "jobs": orch_jobs,
    }
    (EXP_DIR / cfg_name).write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {plan_name} ({len(all_jobs)} pairs) and {cfg_name} ({n_accts} accounts, {sum(r['max_parallel'] for r in repos)} slots/wave)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

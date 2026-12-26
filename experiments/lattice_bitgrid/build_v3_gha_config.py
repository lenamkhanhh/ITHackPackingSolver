"""Plan + gha_orchestrator config builder for the BOLT v3 (lattice + bit-grid) waves.

Suites (all 300 s x 3 CPU, `ubuntu-24.04`, runner = v3_gha_runner.py):
  dev30_v3        30 single jobs  (v3 only) on DEV30, seed 42
  dev30_v3_h2h    30 pairs        v3 vs wp22_final_z on DEV30, seed 42
  btc60_v3_h2h    120 pairs       v3 vs wp22_final_z on BTC60 (= DEV30 + UNSEEN_BTC30) x seeds 42, 662607
  rg2_v3_h2h      93 pairs        v3 vs Finals v2.6 (finals_solve.py, per-case rotation) on RealGarment v2
  thanh10_v3      10 single jobs  RealGarment-100 "thanh10" cases. DISABLED: the list is not in the repo
                  (see README.md); fill THANH10_CASES to enable.

Reads ONLY bench/splits/manifest.jsonl dev entries (via bolt_z300/build_configs and wallpaper_router/
build_wp21_configs, imported read-only), bench/data/dev, bench/data/realgarment_v2, RealGarment-100.
Never touches bench/data/val or bench/data/locked.

Writes <gha>/plan_<suite>.json and <gha>/config_<suite>.json (use --out-dir to write elsewhere).
Accounts: 6 core (120 slots) for waves <= 120 jobs; +2 ramp (khanhdz36667, Nhan-cpp: 11 each) for 121-142 jobs;
never huypham1042007-alt, KhangCloudOps, SkyHappyyy. More than 142 jobs: split the wave (error).
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP_DIR = HERE.parent
REPO_ROOT = EXP_DIR.parent
GHA_DIR = HERE / "gha"
WR_DIR = EXP_DIR / "wallpaper_router"
for _p in (WR_DIR, EXP_DIR / "bolt_z300", EXP_DIR / "bigjump_v3"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import build_configs as bc  # noqa: E402  (bolt_z300, read-only)
import build_wp21_configs as wp21  # noqa: E402  (wallpaper_router, read-only)

CORE_ACCOUNTS = [
    "lenamkhanhh", "KenGieth", "lenamkhanh070820072-cloud", "thegayaic-cpu", "user07080403-lab", "wibulord2k7",
]
RAMP_ACCOUNTS = {"khanhdz36667": 11, "Nhan-cpp": 11}
FORBIDDEN_ACCOUNTS = {"huypham1042007-alt", "KhangCloudOps", "SkyHappyyy"}
CORE_SLOTS = 20 * len(CORE_ACCOUNTS)  # 120
MAX_WAVE_JOBS = CORE_SLOTS + sum(RAMP_ACCOUNTS.values())  # 142

SUITES = ["dev30_v3", "dev30_v3_h2h", "btc60_v3", "btc60_v3_h2h", "rg2_v3_h2h", "thanh10_v3"]
BTC60_SEEDS = [42, 662607]
CHAMPION_Z = "wp22_final_z"
FINALS_V26 = "finals_v2.6"
V3_VARIANT = "v3_lattice_bitgrid"
# Official list from experiments/lattice_bitgrid/sync/PROTOCOL.md section 4 (RealGarment-100 file stems).
THANH10_CASES: list[str] = [
    "real_001_jeans_classic_XS_rotZ",
    "real_005_blazer_women_M_rotZ",
    "real_030_denim_jacket_XXL_rotZ",
    "real_037_shirt_short_sleeve_XS_rotZ",
    "real_022_dress_midi_S_rotB",
    "real_029_denim_jacket_M_rotB",
    "real_048_bucket_hat_M_L_XL_rotB",
    "real_013_tshirt_basic_XS_rotS",
    "real_031_denim_jacket_M_L_rotS",
    "real_038_shirt_short_sleeve_L_rotS",
]

# Not shipped in the payload: tests, builders, reports.
LB_PY_EXCLUDE_PREFIXES = ("test_", "build_")
# The only Python files of experiments/lattice_bitgrid/ the runner needs (local tools such as quick_bench.py,
# render_png.py or finals_smoke.py are not shipped, so adding a tool never changes the payload).
LB_PAYLOAD_PY = ("v3_wrapper.py", "v3_hybrid.py", "finals_v3.py")
# Entry scripts the v3 arm may run (plan job "v3_entry"); v3_hybrid.py needs spyrrow, so pair suites only.
V3_ENTRIES = ("v3_wrapper.py", "v3_hybrid.py", "finals_v3.py")

# Named v3 solver variants for ablation waves: name -> environment of the Rust driver (keys must start with V3_).
# A name "v3s:<a>+<b>+..." means V3_STRATEGIES=<a>,<b>,... (registry names in rust_core/src/solver.rs).
V3_VARIANTS: dict[str, dict[str, str]] = {
    V3_VARIANT: {},
    # v3_hybrid.py ablation knobs (use with --v3-entry v3_hybrid.py)
    "hy_base": {},
    "hy_a20": {"V3_HY_PHASE_A_S": "20"},
    "hy_bold1": {"V3_HY_SQUEEZE": "bold1"},
    "hy_bold": {"V3_HY_SQUEEZE": "bold"},
    "hy_a20_bold1": {"V3_HY_PHASE_A_S": "20", "V3_HY_SQUEEZE": "bold1"},
    "hy_chunk90": {"V3_HY_CHUNK_S": "90"},
}


def variant_env(name: str) -> dict[str, str]:
    """Environment overrides of a named variant (empty for the default registry)."""
    if name in V3_VARIANTS:
        return dict(V3_VARIANTS[name])
    if name.startswith("v3s:") and len(name) > 4:
        strategies = [s for s in name[4:].split("+") if s]
        if strategies and all(s.replace("_", "").isalnum() for s in strategies):
            return {"V3_STRATEGIES": ",".join(strategies)}
    raise SystemExit(f"unknown v3 variant {name!r} (known: {sorted(V3_VARIANTS)} or v3s:<a>+<b>)")


def variant_job_prefix(name: str, index: int) -> str:
    """Job id prefix: 'v3' for the default variant (ids unchanged), 'v3x<index>' for the others (index 0 too, so
    a wave whose first variant is not the default never clashes with a default-variant wave)."""
    return "v3" if name == V3_VARIANT else f"v3x{index}"


def pick_accounts(n_jobs: int) -> list[dict]:
    if n_jobs > MAX_WAVE_JOBS:
        raise SystemExit(f"{n_jobs} jobs exceed one wave ({MAX_WAVE_JOBS} slots); split the suite into several waves")
    repos = [
        {"owner": o, "repo": "geo-sweeps", "max_parallel": 20, "weight": 1.0, "auth": {"mode": "gh_default"}}
        for o in CORE_ACCOUNTS
    ]
    if n_jobs > CORE_SLOTS:
        for owner, cap in RAMP_ACCOUNTS.items():
            repos.append({"owner": owner, "repo": "geo-sweeps", "max_parallel": cap, "weight": round(cap / 20.0, 2),
                          "auth": {"mode": "gh_default"}})
    assert not FORBIDDEN_ACCOUNTS & {r["owner"] for r in repos}
    return repos


# ------------------------------------------------------------------ jobs
def _order(idx: int) -> list[str]:
    return ["v1", "trial"][:: (-1 if idx % 2 else 1)]


def _single(job_id: str, c: dict, seed: int, mode: str, n_slots: int, idx: int, variant: str = V3_VARIANT,
            **extra) -> dict:
    job = {**c, "seed": int(seed), "kind": "single", "mode": mode, "variant": variant, "base_variant": None,
           "baseline": None, "tilt_deg": 0.0, "job": job_id, "order": ["trial"], "slot": idx % n_slots, **extra}
    env = variant_env(variant)
    if env:
        job["v3_env"] = env
    return job


def _pair(job_id: str, c: dict, seed: int, mode: str, base: str, baseline: str, idx: int, order_idx: int,
          n_slots: int, **extra) -> dict:
    return {**c, "seed": int(seed), "kind": "pair", "mode": mode, "variant": V3_VARIANT, "base_variant": base,
            "baseline": baseline, "tilt_deg": 0.0, "job": job_id, "order": _order(order_idx), "slot": idx % n_slots,
            **extra}


def build_suite_jobs(suite: str, seeds: list[int] | None, budget: int,
                     variants: list[str] | None = None) -> tuple[list[dict], str, str]:
    """(plan jobs, input_dir relative to the gha dir, human description). `variants` (single suites only):
    one job per case x seed x variant."""
    jobs: list[dict] = []
    n_slots = len(CORE_ACCOUNTS)
    vs = variants or [V3_VARIANT]
    if len(set(vs)) != len(vs):
        raise SystemExit(f"duplicate variants: {vs}")
    for v in vs:
        variant_env(v)  # validates the name
    if vs != [V3_VARIANT] and suite not in ("dev30_v3", "btc60_v3", "thanh10_v3"):
        raise SystemExit("--variants is only supported for the single-job suites dev30_v3, btc60_v3 and thanh10_v3")
    if suite == "btc60_v3":
        s = seeds or [42]
        cases = wp21.build_dev100_cases(REPO_ROOT)
        if len(cases) != 60:
            raise RuntimeError(f"BTC60 expected 60 dev cases, found {len(cases)}")
        dev30 = {j["case"] for j in bc.build_dev_plan(REPO_ROOT, seeds=[42], budget=budget, smoke=False)["jobs"]}
        for vi, v in enumerate(vs):
            for seed in s:
                for c in cases:
                    jobs.append(_single(f"{variant_job_prefix(v, vi)}__{c['case']}_{int(seed)}", c, seed, "Z", n_slots,
                                        len(jobs), variant=v, in_dev30=c["case"] in dev30))
        return jobs, "../../../bench/data/dev", "BTC60 singles"
    if suite in ("dev30_v3", "dev30_v3_h2h"):
        s = seeds or [42]
        base = bc.build_dev_plan(REPO_ROOT, seeds=s, budget=budget, smoke=False)["jobs"]
        for vi, v in enumerate(vs):
            for i, b in enumerate(base):
                c = {k: b[k] for k in ("case", "group", "family", "sha256", "features")}
                if suite == "dev30_v3":
                    jobs.append(_single(f"{variant_job_prefix(v, vi)}__{b['job']}", c, b["seed"], "Z", n_slots,
                                        len(jobs), variant=v))
                else:
                    jobs.append(_pair(f"h2h_v3__{b['job']}", c, b["seed"], "Z", CHAMPION_Z, "trial", i, i, n_slots))
        return jobs, "../../../bench/data/dev", "DEV30"
    if suite == "btc60_v3_h2h":
        s = seeds or BTC60_SEEDS
        cases = wp21.build_dev100_cases(REPO_ROOT)
        if len(cases) != 60:
            raise RuntimeError(f"BTC60 expected 60 dev cases, found {len(cases)}")
        dev30 = {j["case"] for j in bc.build_dev_plan(REPO_ROOT, seeds=[42], budget=budget, smoke=False)["jobs"]}
        for ci, c in enumerate(cases):
            for si, seed in enumerate(s):
                jobs.append(_pair(f"h2h_v3__{c['case']}_{int(seed)}", c, seed, "Z", CHAMPION_Z, "trial", len(jobs),
                                  ci + si, n_slots, in_dev30=c["case"] in dev30))
        return jobs, "../../../bench/data/dev", "BTC60"
    if suite == "rg2_v3_h2h":
        s = seeds or [42]
        cases = wp21.build_realgarment_v2_cases(REPO_ROOT)
        if len(cases) != 93:
            raise RuntimeError(f"RealGarment v2 expected 93 cases, found {len(cases)}")
        for si, seed in enumerate(s):
            for ci, c in enumerate(cases):
                jobs.append(_pair(f"h2h_v3__{c['case']}_{int(seed)}", c, seed, c["mode"], FINALS_V26, "finals",
                                  len(jobs), ci + si, n_slots))
        return jobs, "../../../bench/data/realgarment_v2", "RealGarment v2"
    if suite == "thanh10_v3":
        if not THANH10_CASES:
            raise SystemExit(
                "thanh10_v3 is disabled: the 10 RealGarment-100 'thanh10' case ids are not recorded in this repo "
                "(see experiments/lattice_bitgrid/gha/README.md). Put the file stems in THANH10_CASES in "
                "build_v3_gha_config.py and rerun.")
        rg = REPO_ROOT / "RealGarment-100"
        by_file = {Path(t["file"]).stem: t for t in json.loads((rg / "manifest.json").read_text("utf-8"))["tests"]}
        s = seeds or [42]
        for vi, v in enumerate(vs):
            for si, seed in enumerate(s):
                for ci, stem in enumerate(THANH10_CASES):
                    if stem not in by_file:
                        raise SystemExit(f"thanh10 case not in RealGarment-100 manifest: {stem}")
                    t = by_file[stem]
                    # RealGarment-100/manifest.json "sha256" is a 16-hex digest of something other than the
                    # file bytes (it never matches), so record the real file SHA-256 instead; the payload
                    # manifest re-checks it on the runner.
                    sha = bc.sha256_file(rg / f"{stem}.json")
                    c = {"case": stem, "group": t["category"], "family": t["garment"], "sha256": sha}
                    jobs.append(_single(f"{variant_job_prefix(v, vi)}__{stem}_{int(seed)}", c, seed,
                                        str(t["rotation_mode"]), n_slots, len(jobs), variant=v))
        return jobs, "../../../RealGarment-100", "RealGarment-100 thanh10"
    raise SystemExit(f"Unknown suite {suite}")


# ------------------------------------------------------------------ payload
def _rel(p: Path) -> str:
    return os.path.relpath(p, GHA_DIR).replace("\\", "/")


def lattice_py_files() -> list[Path]:
    """Python files next to the wrapper that the runner needs (LB_PAYLOAD_PY; no tests, builders or tools)."""
    out = []
    for name in LB_PAYLOAD_PY:
        p = HERE / name
        if not p.is_file() or p.name.startswith(LB_PY_EXCLUDE_PREFIXES) or p.name == "v3_gha_runner.py":
            continue
        out.append(p)
    return out


def v3_payload(plan_name: str) -> list[dict[str, str]]:
    files = [
        {"source": "../v3_gha_runner.py", "target": "v3_gha_runner.py"},
        {"source": "../../hybrid_v1/frozen", "target": "frozen"},
        {"source": "../../wallpaper_router/bs_pair_runner.py", "target": "bs_pair_runner.py"},
        {"source": "../../bolt_z300/grade.py", "target": "grade.py"},
        {"source": plan_name, "target": "plan.json"},
        # mirrored repo layout for the wrapper + Rust crate (Cargo.lock included; target/ is never shipped)
        {"source": "../v3_wrapper.py", "target": "experiments/lattice_bitgrid/v3_wrapper.py"},
        {"source": "../rust_core/Cargo.toml", "target": "experiments/lattice_bitgrid/rust_core/Cargo.toml"},
        {"source": "../rust_core/Cargo.lock", "target": "experiments/lattice_bitgrid/rust_core/Cargo.lock"},
        {"source": "../rust_core/src", "target": "experiments/lattice_bitgrid/rust_core/src"},
    ]
    seen = {f["target"] for f in files}
    for p in lattice_py_files():
        t = f"experiments/lattice_bitgrid/{p.name}"
        if t not in seen:
            files.append({"source": f"../{p.name}", "target": t})
            seen.add(t)
    return files


def pair_payload(plan_name: str) -> list[dict[str, str]]:
    """v3 payload + everything the champion arms need (trial.py + spyrrow build, finals_solve.py)."""
    files = v3_payload(plan_name)
    seen = {f["target"] for f in files}
    for f in wp21._common_payload_files("__PLAN__", "finals_smoke_runner.py"):
        if f["source"] == "__PLAN__" or f["target"] in ("finals_smoke_runner.py",) or f["target"] in seen:
            continue
        files.append({"source": _rel((WR_DIR / f["source"]).resolve()), "target": f["target"]})
        seen.add(f["target"])
    return files


# ------------------------------------------------------------------ config
def needs_spyrrow(jobs: list[dict]) -> bool:
    """Pair jobs (champion arm) and v3_hybrid.py jobs need the patched spyrrow build and the wallpaper helpers."""
    return any(j["kind"] == "pair" or j.get("v3_entry") in ("v3_hybrid.py", "finals_v3.py") for j in jobs)


def build_command(kind: str, spyrrow: bool | None = None) -> str:
    runner = "python -B -u v3_gha_runner.py plan.json ${{ matrix.batch }} out > out/process.log 2>&1"
    if not (spyrrow if spyrrow is not None else kind == "pair"):
        return runner
    return (
        "tr -d '\\r' < build_spyrrow_bigjump.sh > _build_bj.sh && "
        "bash _build_bj.sh > out/build.log 2>&1 && "
        "ln -sfn patched_bigjump patched && "
        "PYTHONPATH=patched python -c \"import spyrrow; assert hasattr(spyrrow, 'set_tuning')\" && "
        + runner
    )


def build_config(*, suite: str, run_tag: str, plan_name: str, plan_doc: dict, input_dir: str,
                 state_dir: str) -> dict:
    jobs = plan_doc["jobs"]
    kind = jobs[0]["kind"]
    spy = needs_spyrrow(jobs)
    budget = int(plan_doc["budget"])
    runs = 2 if kind == "pair" else 1
    # runner = Rust build (+ rustup if missing) + spyrrow build (pairs, hybrid) + `runs` x budget; 20 / 15 min.
    overhead = 20 if spy else 15
    timeout = -(-(runs * budget) // 60) + overhead
    orch_jobs = [
        {
            "batch_id": j["job"],
            "estimated_s": budget * runs + 90,
            "runs_per_job": runs,
            "solver_budget_s": budget,
            "inputs": [f"{j['case']}.json"],
            "params": {"suite": suite, "kind": kind, "mode": j["mode"], "variant": j["variant"],
                       "base_variant": j["base_variant"], "case": j["case"], "group": j["group"],
                       "seed": j["seed"], "order": j["order"]},
        }
        for j in jobs
    ]
    return {
        "run_tag": run_tag,
        "branch_prefix": "codex/",
        "state_dir": state_dir,
        "artifact_prefix": "multi-",
        "artifact_retention_days": 7,
        "command": build_command(kind, spy),
        "compute": {
            "cpus": 3,
            "solver_budget_s": budget,
            "runs_per_job": runs,
            "overhead_minutes": overhead,
            "workflow_timeout_minutes": timeout,
            "runs_on": "ubuntu-24.04",
            "python_version": "3.12",
            "pip_packages": bc.PIP_PACKAGES,
            "env": {"BOLT_ORIENTATION_MODE": "Z"},
        },
        "encryption": wp21.encryption_block(),
        "repos": pick_accounts(len(jobs)),
        "payload_files": pair_payload(plan_name) if spy else v3_payload(plan_name),
        "input_dir": input_dir,
        "input_target_prefix": "in",
        "jobs": orch_jobs,
    }


def build_suite(suite: str, *, run_tag: str | None = None, budget: int = 300, seeds: list[int] | None = None,
                state_dir: str = "../../../bench/work/lattice_bitgrid",
                variants: list[str] | None = None, v3_entry: str | None = None,
                v3_env: dict[str, str] | None = None) -> tuple[dict, dict]:
    jobs, input_dir, _desc = build_suite_jobs(suite, seeds, budget, variants)
    if v3_entry and v3_entry != "v3_wrapper.py":
        if v3_entry not in V3_ENTRIES:
            raise SystemExit(f"unknown --v3-entry {v3_entry!r} (known: {V3_ENTRIES})")
        # v3_hybrid.py needs spyrrow: single suites then ship the pair payload and build spyrrow too
        for j in jobs:
            j["v3_entry"] = v3_entry
    if v3_env:
        bad = [k for k in v3_env if not k.startswith("V3_") or k in ("V3_FROZEN_DIR", "V3_RUST_BIN")]
        if bad:
            raise SystemExit(f"--v3-env keys must be V3_* solver knobs: {bad}")
        for j in jobs:
            j["v3_env"] = {**j.get("v3_env", {}), **v3_env}
    kinds = {j["kind"] for j in jobs}
    if len(kinds) != 1:
        raise RuntimeError("mixed single/pair jobs in one suite")
    plan_name = f"plan_{suite}.json"
    plan_doc = {
        "stage": suite,
        "budget": int(budget),
        "cpus": 3,
        "checker": bc.CHECKER_SHA256,
        "variants": list(variants or [V3_VARIANT]),
        "jobs": jobs,
    }
    if v3_entry and v3_entry != "v3_wrapper.py":
        plan_doc["v3_entry"] = v3_entry
    if v3_env:
        plan_doc["v3_env"] = dict(v3_env)
    cfg = build_config(suite=suite, run_tag=run_tag or f"v3lb-{suite.replace('_', '-')}", plan_name=plan_name,
                       plan_doc=plan_doc, input_dir=input_dir, state_dir=state_dir)
    return plan_doc, cfg


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--suite", required=True, choices=SUITES)
    ap.add_argument("--run-tag", default=None, help="default v3lb-<suite>; the CLI --run-tag overrides it per wave")
    ap.add_argument("--budget", type=int, default=300)
    ap.add_argument("--seeds", type=int, nargs="+", default=None)
    ap.add_argument("--out-dir", type=Path, default=GHA_DIR)
    ap.add_argument("--variants", nargs="+", default=None,
                    help=f"single suites only: solver variants, one job each (default {V3_VARIANT}; "
                         "'v3s:a+b' = V3_STRATEGIES=a,b)")
    ap.add_argument("--v3-entry", default=None, choices=list(V3_ENTRIES),
                    help="script the v3 arm runs (v3_hybrid.py = Rust core + sparrow squeeze; pair suites only)")
    ap.add_argument("--v3-env", nargs="+", default=None, metavar="KEY=VALUE",
                    help="V3_* environment of the v3 arm for every job, e.g. V3_STRATEGIES=stack_fill,lattice_fill")
    args = ap.parse_args()
    if args.budget != 300 and args.suite != "thanh10_v3":
        print(f"warning: budget {args.budget} != 300 (the Go/No-Go waves use 300 s)", file=sys.stderr)
    env = None
    if args.v3_env:
        env = {}
        for kv in args.v3_env:
            if "=" not in kv:
                ap.error(f"--v3-env needs KEY=VALUE, got {kv!r}")
            k, v = kv.split("=", 1)
            env[k.strip()] = v.strip()
    plan_doc, cfg = build_suite(args.suite, run_tag=args.run_tag, budget=args.budget, seeds=args.seeds,
                                variants=args.variants, v3_entry=args.v3_entry, v3_env=env)
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    (out / f"plan_{args.suite}.json").write_text(json.dumps(plan_doc, indent=2) + "\n", encoding="utf-8")
    (out / f"config_{args.suite}.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    slots = sum(r["max_parallel"] for r in cfg["repos"])
    print(f"Wrote plan_{args.suite}.json ({len(plan_doc['jobs'])} {plan_doc['jobs'][0]['kind']} jobs) and "
          f"config_{args.suite}.json ({len(cfg['repos'])} accounts, {slots} slots/wave, "
          f"timeout {cfg['compute']['workflow_timeout_minutes']} min)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

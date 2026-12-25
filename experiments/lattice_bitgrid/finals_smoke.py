#!/usr/bin/env python
"""Finals-type smoke sweep of the v3 solver (Mode B/S, tilt, circles, W > L, long strips L = 12-15 m).

    python experiments/lattice_bitgrid/finals_smoke.py --batch 1      # jobs 1..6, then 2, 3, 4 (<= 3 minutes each)
    python experiments/lattice_bitgrid/finals_smoke.py --list
    python experiments/lattice_bitgrid/finals_smoke.py --png-only     # render the 3 lowest-utilization cases

Runs the jobs ONE AT A TIME through `v3_wrapper.py --budget 30 --seed 42` (the wrapper grades every output with
checker.py + margin_audit + the orientation check), reads the wrapper's JSON summary and the solver's events log,
runs `examples/prep_probe.rs` for the lattice prep time and bit-grid size, and merges one row per job into
`results/finals_smoke.json`. Per-job checks (`problems` lists everything that failed):

  valid, margin_ok, ori_ok            from the wrapper's grading (ori_checked must equal the number of non-circle pieces)
  wall_s <= budget                    wall time of the wrapper process
  solver used its time                events `done.t` within 1.5 s of `deadline_s`, unless n == ub
  prep_ms <= 1.5 s per big type       `prep_probe` (shared lattice prep, 5 big types at most)
  no crash / no empty output          solver exit code 0, n > 0

Reference n: wp22_final_z 300 s from `results/wallpaper_router/report_wp22_final_z_rg2_93pairs.json` (rg2 cases
only, same file ids; RealGarment-100 `real_*` cases have no stored result in the repo). Reads only
`bench/data/realgarment_v2`, `RealGarment-100`, `experiments/lattice_bitgrid/cases`.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RG100 = ROOT / "RealGarment-100"
RG2 = ROOT / "bench" / "data" / "realgarment_v2"
CASES = HERE / "cases"
RESULTS = HERE / "results"
OUT_JSON = RESULTS / "finals_smoke.json"
PNG_DIR = RESULTS / "finals_smoke_png"
WORK = ROOT / "bench" / "work" / "lattice_bitgrid" / "finals_smoke"
REF_REPORT = ROOT / "results" / "wallpaper_router" / "report_wp22_final_z_rg2_93pairs.json"
CORE = HERE / "rust_core"
BUDGET = 30.0
SEED = 42

THANH10 = [
    "real_001_jeans_classic_XS_rotZ", "real_005_blazer_women_M_rotZ", "real_030_denim_jacket_XXL_rotZ",
    "real_037_shirt_short_sleeve_XS_rotZ", "real_022_dress_midi_S_rotB", "real_029_denim_jacket_M_rotB",
    "real_048_bucket_hat_M_L_XL_rotB", "real_013_tshirt_basic_XS_rotS", "real_031_denim_jacket_M_L_rotS",
    "real_038_shirt_short_sleeve_L_rotS",
]


def job(jid: str, path: Path, tilt: float = 0.0, note: str = "") -> dict:
    return {"id": jid, "input": path, "tilt": tilt, "note": note}


def job_list() -> list[dict]:
    jobs = [job(t, RG100 / f"{t}.json") for t in THANH10]
    rg2 = [
        ("rg2_006_rg_shirt_raglan_S_M_rotZ", "Z, L=15 m, 14 types"),
        ("rg2_020_rg_cargo_pants_L_XL_rotZ", "Z, L=15 m, kit 19 %"),
        ("rg2_089_up_chair_pads_round_4_pads_rotZ", "Z, L=15 m, circles"),
        ("rg2_004_rg_blazer_women_S_M_L_rotB", "B, L=15 m"),
        ("rg2_012_rg_tshirt_uniform_r1S2M2L1XL_rotB", "B, L=15 m, W=1800"),
        ("rg2_023_rg_bucket_hat_r1S2M2L1XL_rotB", "B, L=12 m, W=1100, circles"),
        ("rg2_002_rg_jeans_classic_S_M_rotS", "S, L=15 m"),
        ("rg2_005_rg_shirt_raglan_XL_rotS", "S, L=15 m, W=1450"),
    ]
    jobs += [job(i, RG2 / f"{i}.json", note=n) for i, n in rg2]
    jobs.append(job("w_gt_l_1450x6000", CASES / "w_gt_l_1450x6000.json", note="W > L, wrapper rotates"))
    jobs.append(job("rg2_004_B_tilt1", RG2 / "rg2_004_rg_blazer_women_S_M_L_rotB.json", 1.0, "B tilt 1"))
    jobs.append(job("rg2_004_B_tilt2", RG2 / "rg2_004_rg_blazer_women_S_M_L_rotB.json", 2.0, "B tilt 2"))
    jobs.append(job("rg2_002_S_tilt1", RG2 / "rg2_002_rg_jeans_classic_S_M_rotS.json", 1.0, "S tilt 1"))
    jobs.append(job("rg2_002_S_tilt2", RG2 / "rg2_002_rg_jeans_classic_S_M_rotS.json", 2.0, "S tilt 2"))
    # many types / many vertices at L = 12-15 m (prep and bit-grid stress)
    for i, n in [("rg2_033_rg_dress_shirt_ls_S_M_rotB", "B, L=15 m, 28 types"),
                 ("rg2_066_fs_jacket_tailored_M_XL_rotB", "B, L=15 m, 30 types"),
                 ("rg2_084_fs_tshirt_r1S2M2L1XL_rotZ", "Z, L=15 m, W=1800, 87 vertices"),
                 ("rg2_063_fs_hoodie_raglan_L_rotZ", "Z, L=12 m, W=1800, 67 vertices")]:
        jobs.append(job(i, RG2 / f"{i}.json", note=n))
    return jobs


BATCH = 6  # 6 jobs x about 32 s = 3.2 minutes; the last one stops early when the budget is used up


def batches(jobs: list[dict]) -> list[list[dict]]:
    return [jobs[i:i + BATCH] for i in range(0, len(jobs), BATCH)]


def py_env() -> dict:
    env = dict(os.environ)
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        env[k] = "1"
    env.pop("BOLT_ORIENTATION_MODE", None)
    env.pop("V3_STRATEGIES", None)
    return env


def load_refs() -> dict[str, int]:
    if not REF_REPORT.exists():
        return {}
    rep = json.loads(REF_REPORT.read_text(encoding="utf-8"))
    return {r["case"]: int(r["new_n"]) for r in rep.get("rows", [])}


def read_events(path: Path) -> dict:
    ev: dict = {"improves": 0}
    if not path.exists():
        return ev
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        kind = e.get("event")
        if kind == "start":
            ev["deadline_s"] = e.get("deadline_s")
        elif kind == "improve":
            ev["improves"] += 1
            ev["first_improve_t"] = ev.get("first_improve_t", e.get("t"))
            ev["last_improve_t"] = e.get("t")
            ev["last_improve_n"] = e.get("n")
        elif kind == "done":
            ev["done_t"] = e.get("t")
            ev["attempts"] = (e.get("stats") or {}).get("attempts")
            ev["successes"] = (e.get("stats") or {}).get("successes")
        elif kind in ("reject", "write_error"):
            ev.setdefault("bad_events", []).append(kind)
    return ev


def prep_probe(inp: Path, mode: str, tilt: float, rotated: bool, tmp: Path) -> dict:
    """Lattice prep time + grid size. The wrapper rotates W > L sheets, so the probe gets the same rotated input."""
    path = inp
    if rotated:
        sys.path.insert(0, str(HERE))
        import v3_wrapper as vw
        data = json.loads(inp.read_text(encoding="utf-8-sig"))
        tmp.parent.mkdir(parents=True, exist_ok=True)
        path = tmp
        path.write_text(json.dumps(vw.rotate_instance_w_gt_l(data)), encoding="utf-8")
    cargo = Path(os.environ.get("USERPROFILE", "")) / ".cargo" / "bin"
    env = py_env()
    env["PATH"] = f"{cargo};{env.get('PATH', '')}"
    env["CARGO_BUILD_JOBS"] = "4"
    exe = CORE / "target" / "release" / "examples" / ("prep_probe.exe" if os.name == "nt" else "prep_probe")
    if not exe.is_file():  # build it once (cargo is looked up through PATH, which Popen reads from the parent)
        subprocess.run([str(cargo / ("cargo.exe" if os.name == "nt" else "cargo")), "build", "--release", "--quiet",
                        "--example", "prep_probe"], cwd=str(CORE), env=env, capture_output=True, text=True, timeout=900)
    p = subprocess.run([str(exe), str(path), mode, str(tilt)], cwd=str(CORE), env=env, capture_output=True, text=True,
                       timeout=300)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": (p.stdout + p.stderr)[-300:]}


def run_job(j: dict, refs: dict[str, int]) -> dict:
    WORK.mkdir(parents=True, exist_ok=True)
    jid = j["id"]
    out = WORK / f"{jid}.out.json"
    events = WORK / f"{jid}.events.jsonl"
    if events.exists():
        events.unlink()
    cmd = [sys.executable, str(HERE / "v3_wrapper.py"), str(j["input"]), str(out), "--budget", str(BUDGET), "--seed",
           str(SEED), "--mode", "auto", "--tilt", str(j["tilt"]), "--events", str(events)]
    t0 = time.time()
    p = subprocess.run(cmd, cwd=str(ROOT), env=py_env(), capture_output=True, text=True, timeout=BUDGET + 90)
    wall = time.time() - t0
    row: dict = {"id": jid, "case_file": str(Path(j["input"]).relative_to(ROOT)).replace("\\", "/"), "tilt": j["tilt"],
                 "note": j["note"], "rc": p.returncode, "wall_s": round(wall, 2)}
    try:
        s = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        row.update(n=0, valid=False, margin_ok=False, ori_ok=False, problems=["no wrapper summary: " + (p.stdout + p.stderr)[-300:]])
        return row
    data = json.loads(Path(j["input"]).read_text(encoding="utf-8-sig"))
    non_circle = sum(int(q.get("quantity", 1)) for q in data["pieces"] if not q.get("radius"))
    circles = sum(1 for q in data["pieces"] if q.get("radius"))
    st = s.get("solver_stats") or {}
    ev = read_events(events)
    row.update(mode=s["mode"], L=data["L"], W=data["W"], rotated_w_gt_l=s["rotated_w_gt_l"], types=len(data["pieces"]),
               circle_types=circles, n=s["n"], ub=s["ub"], util=s["utilization"], valid=s["valid"],
               margin_ok=s["margin_ok"], ori_ok=s["ori_ok"], ori_checked=s["ori_checked"],
               min_gap_lb_mm=s["min_gap_lb_mm"], solver_elapsed_s=st.get("elapsed_s"), best_strategy=st.get("best_strategy"),
               solver_stats={k: st.get(k) for k in ("attempts", "successes", "failures", "rejected", "max_x", "exit_code", "timed_out")},
               events=ev, ref_n=refs.get(jid), ref_src="wp22_final_z 300 s, report_wp22_final_z_rg2_93pairs.json" if jid in refs else None)
    row["prep"] = prep_probe(Path(j["input"]), s["mode"], float(j["tilt"]), bool(s["rotated_w_gt_l"]), WORK / f"{jid}.rot.json")
    problems = []
    for k in ("valid", "margin_ok", "ori_ok"):
        if not s[k]:
            problems.append(f"{k} false: {s.get('rejected')}")
    if s["ori_ok"] and s["ori_checked"] < non_circle * max(s["n"], 1) and s["mode"] in ("B", "S"):
        problems.append(f"ori_checked {s['ori_checked']} < non-circle pieces {non_circle * s['n']}")
    if s["n"] <= 0:
        problems.append("n == 0")
    if p.returncode != 0 or st.get("exit_code") not in (0, None) or st.get("timed_out"):
        problems.append(f"rc={p.returncode} exit_code={st.get('exit_code')} timed_out={st.get('timed_out')} err={s.get('solver_error')}")
    if wall > BUDGET:
        problems.append(f"wall {wall:.1f}s > budget {BUDGET}")
    dl = ev.get("deadline_s")
    if dl is not None and s["n"] < (s["ub"] or 0) and (ev.get("done_t") or 0) < dl - 1.5:
        problems.append(f"solver stopped early: done at {ev.get('done_t')} s, deadline {dl} s")
    if ev.get("bad_events"):
        problems.append(f"driver events {ev['bad_events']}")
    if st.get("rejected"):
        problems.append(f"driver rejected {st['rejected']} layouts (self_check)")
    big = min(5, max(1, row["prep"].get("plans", 1) or 1))
    if row["prep"].get("prep_ms", 0) > 1500 * big + 500:
        problems.append(f"prep {row['prep']['prep_ms']:.0f} ms for {big} big types")
    row["problems"] = problems
    return row


def save(rows_new: list[dict]) -> dict:
    RESULTS.mkdir(exist_ok=True)
    old = json.loads(OUT_JSON.read_text(encoding="utf-8")) if OUT_JSON.exists() else {"rows": []}
    by_id = {r["id"]: r for r in old.get("rows", [])}
    for r in rows_new:
        by_id[r["id"]] = r
    order = [j["id"] for j in job_list()]
    rows = [by_id[i] for i in order if i in by_id]
    res = {"budget_s": BUDGET, "seed": SEED, "threads": 3, "solver": "v3_wrapper.py -> rust_core release binary",
           "n_jobs": len(rows), "all_valid": all(r.get("valid") and r.get("margin_ok") and r.get("ori_ok") for r in rows),
           "jobs_with_problems": [r["id"] for r in rows if r.get("problems")], "rows": rows}
    OUT_JSON.write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def render_lowest(k: int = 3) -> None:
    res = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    rows = sorted([r for r in res["rows"] if r.get("valid")], key=lambda r: r.get("util", 1.0))[:k]
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    for r in rows:
        png = PNG_DIR / f"{r['id']}.png"
        cmd = [sys.executable, str(HERE / "render_png.py"), str(ROOT / r["case_file"]), str(WORK / f"{r['id']}.out.json"), str(png)]
        p = subprocess.run(cmd, cwd=str(ROOT), env=py_env(), capture_output=True, text=True, timeout=300)
        print("png", r["id"], r["util"], png.name, "ok" if p.returncode == 0 else (p.stdout + p.stderr)[-300:])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--batch", type=int, default=0, help="1-based batch (6 jobs, about 3 minutes); 0 = all")
    ap.add_argument("--only", nargs="*", default=None, help="run only these job ids")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--png-only", action="store_true")
    a = ap.parse_args()
    jobs = job_list()
    if a.list:
        for i, b in enumerate(batches(jobs), 1):
            print(i, [j["id"] + (f"@t{j['tilt']:g}" if j["tilt"] else "") for j in b])
        return 0
    if a.png_only:
        render_lowest()
        return 0
    chosen = jobs if a.batch == 0 else batches(jobs)[a.batch - 1]
    if a.only is not None:
        chosen = [j for j in jobs if j["id"] in a.only]
    refs = load_refs()
    rows = []
    for j in chosen:
        r = run_job(j, refs)
        rows.append(r)
        save([r])
        print(f"{r['id']:48s} {r.get('mode')} t{r['tilt']:g} n={r.get('n')} ub={r.get('ub')} util={r.get('util')} "
              f"v/m/o={r.get('valid')}/{r.get('margin_ok')}/{r.get('ori_ok')} wall={r['wall_s']} "
              f"prep_ms={(r.get('prep') or {}).get('prep_ms')} problems={r.get('problems')}", flush=True)
    res = save([])
    print(f"jobs in file {res['n_jobs']}, all_valid={res['all_valid']}, with problems: {res['jobs_with_problems']}")
    return 0 if not any(r.get("problems") for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())

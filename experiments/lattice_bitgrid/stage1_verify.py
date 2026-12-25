"""Stage-1 verification of the v3 wrapper on 8 fixed cases (Gate 1: 8/8 valid + margin_ok + ori_ok).

Cases: 5 DEV30 cases spanning ub 8..35 (min, ~25th pct, median, ~75th pct, max of the DEV30 cases with ub <= 35,
deterministic), RealGarment-100 `real_048_bucket_hat_M_L_XL_rotB` (Mode B), `real_038_shirt_short_sleeve_L_rotS`
(Mode S) and the synthetic `cases/w_gt_l_1450x6000.json` (W > L).

Mode convention (bs_pair_runner): B = {0, 180} deg, S = {0} deg, taken from the file's `rotation` field.

Run: python experiments/lattice_bitgrid/stage1_verify.py [--budget 20] [--binary PATH] [--threads 3]
Writes results/stage1_verify.json and results/stage1_png/<case>.png; exit 0 iff Gate 1 passes.
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import v3_wrapper as w  # noqa: E402

RESULTS_DIR = HERE / "results"
PNG_DIR = RESULTS_DIR / "stage1_png"
MAX_BUDGET_S = 30.0
MAX_PARALLEL = 2
UB_MAX = 35
QUANTILES = (0.0, 0.25, 0.5, 0.75, 1.0)
FIXED_CASES = [
    ("RealGarment-100/real_048_bucket_hat_M_L_XL_rotB.json", "real_048_bucket_hat_M_L_XL_rotB"),
    ("RealGarment-100/real_038_shirt_short_sleeve_L_rotS.json", "real_038_shirt_short_sleeve_L_rotS"),
    ("experiments/lattice_bitgrid/cases/w_gt_l_1450x6000.json", "w_gt_l_1450x6000"),
]


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def pick_dev30_cases() -> list[dict[str, Any]]:
    """Deterministic picks: DEV30 cases with ub <= 35 sorted by (ub, id); indices round(q * (n - 1))."""
    bc_dir = str(REPO_ROOT / "experiments" / "bolt_z300")
    if bc_dir not in sys.path:
        sys.path.insert(0, bc_dir)
    import build_configs as bc  # noqa: E402  (read-only import)

    jobs = bc.build_dev_plan(REPO_ROOT, seeds=[42], budget=300)["jobs"]
    rows = []
    for job in jobs:
        rel = f"bench/data/dev/{job['case']}.json"
        info = w.compute_ub(read_json(REPO_ROOT / rel))
        if info and info["ub"] <= UB_MAX:
            rows.append((info["ub"], job["case"], rel))
    rows.sort()
    n = len(rows)
    idx: list[int] = []
    for q in QUANTILES:
        i = int(q * (n - 1) + 0.5)
        if i not in idx:
            idx.append(i)
    return [{"file": rows[i][2], "case": rows[i][1], "ub": rows[i][0], "dev30_rank": i, "dev30_pool": n} for i in idx]


def run_wrapper(rel: str, out_path: Path, budget: float, binary: Path | None, threads: int) -> dict[str, Any]:
    cmd = [sys.executable, str(HERE / "v3_wrapper.py"), str(REPO_ROOT / rel), str(out_path), "--budget", str(budget),
           "--seed", "42", "--mode", "auto", "--threads", str(threads)]
    if binary is not None:
        cmd += ["--binary", str(binary)]
    env = dict(os.environ)
    env.pop("BOLT_ORIENTATION_MODE", None)  # mode must come from the file's `rotation` field
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
                          timeout=budget + 120)
    lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip().startswith("{")]
    if not lines:
        return {"valid": False, "margin_ok": False, "ori_ok": False, "error": f"no summary (exit {proc.returncode})",
                "stderr": (proc.stderr or "")[-500:]}
    summary = json.loads(lines[-1])
    if proc.stderr.strip():
        summary["wrapper_stderr"] = proc.stderr.strip()[-500:]
    return summary


def render_png(inp: dict[str, Any], sol: dict[str, Any], title: str, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon, Rectangle

    L, W = float(inp["L"]), float(inp["W"])
    long_side = 14.0
    fw, fh = (long_side, long_side * W / L) if L >= W else (long_side * L / W, long_side)
    fig, ax = plt.subplots(figsize=(max(fw, 6.0), fh + 1.0))
    ax.add_patch(Rectangle((0, 0), L, W, fill=False, edgecolor="black", linewidth=1.5))
    radius = {p["id"]: float(p["radius"]) for p in inp["pieces"] if p.get("radius")}
    cmap = plt.get_cmap("tab20")
    for pl in sol.get("placements", []):
        color = cmap(int(pl["set_id"]) % 20)
        if "center" in pl:
            ax.add_patch(Circle(tuple(pl["center"]), radius[pl["piece_id"]], facecolor=color, edgecolor="black",
                                linewidth=0.3, alpha=0.85))
        else:
            ax.add_patch(Polygon(pl["vertices"], closed=True, facecolor=color, edgecolor="black", linewidth=0.3,
                                 alpha=0.85))
    ax.set_xlim(-0.02 * L, 1.02 * L)
    ax.set_ylim(-0.02 * W, 1.02 * W)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=9)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=80, bbox_inches="tight")
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Stage-1 verification of the BOLT v3 wrapper (Gate 1)")
    ap.add_argument("--budget", type=float, default=20.0, help="Seconds per case (default 20, max 30)")
    ap.add_argument("--binary", type=Path, default=None, help="Rust binary (default: the wrapper's default)")
    ap.add_argument("--threads", type=int, default=3, help="Solver threads per run (default 3)")
    ap.add_argument("--out-json", type=Path, default=RESULTS_DIR / "stage1_verify.json")
    ap.add_argument("--png-dir", type=Path, default=PNG_DIR)
    args = ap.parse_args(argv)
    budget = min(float(args.budget), MAX_BUDGET_S)

    picks = pick_dev30_cases()
    cases = [dict(p, group="dev30") for p in picks]
    cases += [{"file": rel, "case": name, "group": "fixed"} for rel, name in FIXED_CASES]
    print("DEV30 picks (ub <= %d, pool of %d): %s" % (UB_MAX, picks[0]["dev30_pool"],
          ", ".join(f"{p['case']} (ub {p['ub']})" for p in picks)), flush=True)

    with tempfile.TemporaryDirectory(prefix="stage1_") as tmp:
        outs = {c["case"]: Path(tmp) / f"{c['case']}.json" for c in cases}
        with ThreadPoolExecutor(max_workers=MAX_PARALLEL) as pool:
            futs = [pool.submit(run_wrapper, c["file"], outs[c["case"]], budget, args.binary, args.threads)
                    for c in cases]
            summaries = [f.result() for f in futs]

        rows: list[dict[str, Any]] = []
        for c, s in zip(cases, summaries):
            inp = read_json(REPO_ROOT / c["file"])
            sol = read_json(outs[c["case"]]) if outs[c["case"]].is_file() else {"placements": []}
            ub = w.compute_ub(inp)["ub"]
            row = {"case": c["case"], "group": c["group"], "file": c["file"], "mode": s.get("mode"), "L": inp["L"],
                   "W": inp["W"], "ub": ub, "n": s.get("n", 0), "utilization": s.get("utilization", 0.0),
                   "valid": bool(s.get("valid")), "margin_ok": bool(s.get("margin_ok")),
                   "min_gap_lb_mm": s.get("min_gap_lb_mm"), "ori_ok": bool(s.get("ori_ok")),
                   "ori_checked": s.get("ori_checked", 0), "elapsed_s": s.get("elapsed_s"),
                   "binary_sha256": s.get("binary_sha256"), "rotated_w_gt_l": s.get("rotated_w_gt_l"),
                   "solver_stats": s.get("solver_stats")}
            for k in ("error", "solver_error", "output_replaced_with_empty", "rejected", "wrapper_stderr"):
                if k in s:
                    row[k] = s[k]
            rows.append(row)
            title = (f"{c['case']}  mode {row['mode']}  L={inp['L']:g} W={inp['W']:g}\n"
                     f"n={row['n']} / ub={ub}  coverage={100 * float(row['utilization']):.2f}%  "
                     f"valid={row['valid']} margin_ok={row['margin_ok']} ori_ok={row['ori_ok']}")
            render_png(inp, sol, title, args.png_dir / f"{c['case']}.png")

    passed = sum(1 for r in rows if r["valid"] and r["margin_ok"] and r["ori_ok"])
    gate = passed == len(rows) == 8
    result = {"gate1": "PASS" if gate else "FAIL", "passed": passed, "total": len(rows), "budget_s": budget,
              "dev30_picks": picks, "cases": rows}
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(result, indent=1), encoding="utf-8")

    print(f"{'case':36} {'mode':4} {'LxW':>10} {'ub':>3} {'n':>3} {'util':>7} {'valid':>5} {'margin':>6} {'ori':>9} {'t(s)':>6}")
    for r in rows:
        print(f"{r['case']:36} {str(r['mode']):4} {int(r['L'])}x{int(r['W']):>5} {r['ub']:>3} {r['n']:>3} "
              f"{float(r['utilization']):7.4f} {str(r['valid']):>5} {str(r['margin_ok']):>6} "
              f"{str(r['ori_ok']) + '/' + str(r['ori_checked']):>9} {float(r['elapsed_s'] or 0):6.1f}")
    print(f"GATE-1: {result['gate1']} ({passed}/{len(rows)} valid + margin_ok + ori_ok)")
    return 0 if gate else 1


if __name__ == "__main__":
    raise SystemExit(main())

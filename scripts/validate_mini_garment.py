#!/usr/bin/env python
"""Validate the Mini Real-Garment Suite: Gates 1-4 (Gate 0/5 are structural manifest checks).

  python scripts/validate_mini_garment.py                 # gates 1,2,3 (+ manifest/isolation checks)
  python scripts/validate_mini_garment.py --gates 1,2
  python scripts/validate_mini_garment.py --gate4 --spyrrow <patched_bj dir> --budget-z 60 --budget-bs 30 --jobs 2
  python scripts/validate_mini_garment.py --only mg_A01_trousers_m ...

Outputs: bench/data/mini_garment/validation_summary.json + validation_summary.md (+ gate4_results.json).
Exit code is non-zero if any selected gate fails for any problem.
Gate 3 here = render PNG previews + structural checks; the human/agent visual verdict is recorded in
bench/data/mini_garment/VALIDATION.md separately.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "bench" / "data" / "mini_garment"
PREVIEW_DIR = DATA_DIR / "previews"
MANIFEST = ROOT / "bench" / "splits" / "mini_garment_manifest.jsonl"
CHECKER_SHA = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"
SHEET_AREA = 6000 * 1500
FORBIDDEN = ("test_locked", "locked", "val")

for p in (ROOT / "checker", ROOT / "solver", ROOT / "experiments" / "hybrid_v1" / "frozen" / "vinh",
          ROOT / "experiments" / "wallpaper_router"):
    sys.path.insert(0, str(p))


def load_manifest() -> list[dict]:
    return [json.loads(x) for x in MANIFEST.read_text(encoding="utf-8").splitlines() if x.strip()]


def load_problem(row: dict) -> dict:
    return json.loads((ROOT / row["file"]).read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------
# Gate 1 / 2
# ------------------------------------------------------------------------------------------------


def gate1(problem: dict) -> list[str]:
    from shapely.geometry import Polygon
    import checker
    import validate_layout
    errs = []
    if set(problem) != {"L", "W", "pieces"}:
        errs.append(f"extra/missing top-level keys: {sorted(problem)}")
    try:
        validate_layout.read_problem(problem)
    except Exception as exc:  # noqa: BLE001
        errs.append(f"validate_layout.read_problem: {exc}")
    try:
        checker.parse_instance(problem)
    except Exception as exc:  # noqa: BLE001
        errs.append(f"checker.parse_instance: {exc}")
    for p in problem["pieces"]:
        v = p["vertices"]
        poly = Polygon(v)
        if not (poly.is_valid and poly.exterior.is_simple):
            errs.append(f"{p['id']}: not valid/simple")
        if poly.area <= 100:
            errs.append(f"{p['id']}: area {poly.area:.1f} <= 100")
        if len(v) > 150:
            errs.append(f"{p['id']}: {len(v)} vertices > 150")
        if not poly.exterior.is_ccw:
            errs.append(f"{p['id']}: not CCW")
        n = len(v)
        for i in range(n):
            a, b = v[i], v[(i + 1) % n]
            d = math.hypot(a[0] - b[0], a[1] - b[1])
            if d == 0:
                errs.append(f"{p['id']}: repeated consecutive vertex at {i}")
            elif d < 0.1:
                errs.append(f"{p['id']}: edge {i} shorter than 0.1 mm ({d:.4f})")
        if any(round(c, 4) != c for pt in v for c in pt):
            errs.append(f"{p['id']}: coordinates not rounded to 4 decimals")
        xs, ys = [q[0] for q in v], [q[1] for q in v]
        if min(xs) != 0 or min(ys) != 0:
            errs.append(f"{p['id']}: bbox not normalised to (0,0)")
    return errs


def piece_stats(problem: dict) -> dict:
    from shapely.geometry import Polygon
    out = {}
    for p in problem["pieces"]:
        poly = Polygon(p["vertices"])
        x0, y0, x1, y1 = poly.bounds
        out[p["id"]] = dict(w=x1 - x0, h=y1 - y0, area=poly.area, q=p["quantity"], nv=len(p["vertices"]),
                            conv=poly.area / poly.convex_hull.area,
                            rect=poly.area / ((x1 - x0) * (y1 - y0)))
    return out


def gate2(problem: dict, row: dict) -> list[str]:
    errs = []
    if problem["L"] != 6000 or problem["W"] != 1500:
        errs.append("sheet is not 6000 x 1500")
    st = piece_stats(problem)
    for pid, s in st.items():
        if s["h"] > 1485:
            errs.append(f"{pid}: height {s['h']:.1f} > 1485")
        if s["w"] > 5985:
            errs.append(f"{pid}: width {s['w']:.1f} > 5985")
    kit = sum(s["area"] * s["q"] for s in st.values())
    pct = 100.0 * kit / SHEET_AREA
    hi = 22.0 if row["group"] == "B" else 15.0
    if not 2.5 <= pct <= hi:
        errs.append(f"kit {pct:.2f}% outside [2.5, {hi}]")
    n_rect = sum(1 for s in st.values() if s["rect"] > 0.97)
    if n_rect > 0.5 * len(st):
        errs.append("more than half of the piece types are rectangles")
    if sum(s["q"] for s in st.values()) > 40:
        errs.append("more than 40 pieces per kit")
    if len(st) > 30:
        errs.append("more than 30 piece types")
    g = row["group"]
    f = row["features"]
    if g == "C":
        if not 20 <= f["pieces_per_kit"] <= 35:
            errs.append(f"group C pieces/kit {f['pieces_per_kit']} not in 20-35")
        if f["convexity_min"] > 0.70:
            errs.append(f"group C convexity_min {f['convexity_min']} > 0.70")
        if f["area_ratio"] <= 15:
            errs.append(f"group C area ratio {f['area_ratio']} <= 15")
        if not 50 <= f["vertices_max"] <= 150:
            errs.append(f"group C vertices_max {f['vertices_max']} not in 50-150")
    if g == "B" and not 8.0 <= pct <= 22.0:
        errs.append(f"group B kit {pct:.2f}% not in 8-22")
    return errs


# ------------------------------------------------------------------------------------------------
# Gate 3: preview rendering
# ------------------------------------------------------------------------------------------------


def render_preview(problem: dict, row: dict, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly

    st = piece_stats(problem)
    pieces = problem["pieces"]
    order = sorted(pieces, key=lambda p: -st[p["id"]]["w"] * st[p["id"]]["h"])
    row_w = 2800.0
    gap = 170.0
    label_h = 110.0
    x = y = 0.0
    rowh = 0.0
    place = []
    for p in order:
        s = st[p["id"]]
        if x > 0 and x + s["w"] > row_w:
            x = 0.0
            y += rowh + gap + label_h
            rowh = 0.0
        place.append((p, x, y))
        x += s["w"] + gap
        rowh = max(rowh, s["h"])
    total_h = y + rowh + label_h
    total_w = max(max(px + st[p["id"]]["w"] for p, px, _ in place), row_w * 0.55)
    fig_w = 15.0
    fig_h = max(4.0, fig_w * (total_h + 420) / (total_w + 200))
    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=80)
    ax.set_aspect("equal")
    for p, px, py in place:
        s = st[p["id"]]
        # y axis points down in the drawing: invert so panels read like the sheet from above? keep y-up.
        pts = [(vx + px, vy + py) for vx, vy in p["vertices"]]
        ax.add_patch(MPoly(pts, closed=True, facecolor="#f2c6d0", edgecolor="#333", linewidth=0.8))
        ax.text(px, py + s["h"] + 15, f"{p['id']}  x{p['quantity']}  {s['w']:.0f}x{s['h']:.0f} mm",
                fontsize=6, va="bottom", clip_on=False)
    # grain arrow, scale bar
    ax.annotate("", xy=(700, -150), xytext=(0, -150), arrowprops=dict(arrowstyle="->", lw=2, color="#0a5"))
    ax.text(0, -250, "0 deg ->  (grain = sheet X)", fontsize=9, color="#0a5", va="top")
    ax.plot([1000, 2000], [-150, -150], color="k", lw=3)
    ax.text(1500, -190, "1000 mm", fontsize=9, ha="center", va="top")
    f = row["features"]
    ax.set_title(f"{row['id']}  |  group {row['group']}  |  {row['garment']}  |  sizes {row['sizes']}  |  "
                 f"kit {f['kit_pct']:.2f}% of sheet  |  {f['pieces_per_kit']} pcs/kit  |  {f['types']} types",
                 fontsize=9)
    ax.set_xlim(-60, total_w + 60)
    ax.set_ylim(-420, total_h + 40)
    ax.set_xlabel("mm (x = grain / sheet length)")
    ax.grid(True, linewidth=0.2)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def render_layout(problem: dict, output: dict, out: Path, title: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly, Rectangle

    fig, ax = plt.subplots(figsize=(18, 5.2), dpi=70)
    ax.add_patch(Rectangle((0, 0), problem["L"], problem["W"], fill=False, edgecolor="k", linewidth=1))
    sets = sorted({pl["set_id"] for pl in output["placements"]})
    cmap = plt.get_cmap("tab20")
    for pl in output["placements"]:
        ax.add_patch(MPoly(pl["vertices"], closed=True, facecolor=cmap(pl["set_id"] % 20), alpha=0.8,
                           edgecolor="#222", linewidth=0.4))
    ax.set_xlim(-30, problem["L"] + 30)
    ax.set_ylim(-30, problem["W"] + 30)
    ax.set_aspect("equal")
    ax.set_title(title + f"  ({len(sets)} kits)", fontsize=9)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def gate3_structural(problem: dict, row: dict) -> list[str]:
    """Structural grain check: body/sleeve/band pieces must be wider than... (long axis sanity)."""
    errs = []
    st = piece_stats(problem)
    for pid, cls in row["piece_classes"].items():
        s = st[pid]
        if cls["class"] == "band" and s["w"] < s["h"]:
            errs.append(f"{pid}: band is taller than wide at 0 deg (grain not along long axis)")
    return errs


# ------------------------------------------------------------------------------------------------
# Gate 4
# ------------------------------------------------------------------------------------------------


def free_mb() -> float:
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("m", ctypes.c_ulong), ("tp", ctypes.c_ulonglong),
                        ("ap", ctypes.c_ulonglong), ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong),
                        ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ae", ctypes.c_ulonglong)]
        ms = MS()
        ms.l = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
        return ms.ap / 1048576.0
    except Exception:  # noqa: BLE001
        return 99999.0


def run_solver(row: dict, mode: str, budget: float, spyrrow: Path, work: Path, seed: int = 42):
    prob_path = ROOT / row["file"]
    tag = f"{row['id']}_{mode}"
    out = work / f"{tag}.out.json"
    ev = work / f"{tag}.events.jsonl"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(spyrrow) + os.pathsep + env.get("PYTHONPATH", "")
    env["BOLT_PER_VARIANT"] = "wp21_flat_only"
    env["BOLT_ORIENTATION_MODE"] = mode
    cmd = [sys.executable, "-B", str(ROOT / "experiments" / "wallpaper_router" / "trial_wallpaper.py"),
           str(prob_path), str(out), str(ev), str(budget), str(seed)]
    t0 = time.time()
    proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return proc, out, t0


def evaluate(problem: dict, out: Path, mode: str, rc: int, tail: str) -> dict:
    import checker
    import safety
    import bs_pair_runner
    res = {"mode": mode, "rc": rc}
    if rc != 0 or not out.exists():
        res.update(ok=False, n=0, error=f"rc={rc} output_exists={out.exists()} tail={tail[-300:]}")
        return res
    sol = json.loads(out.read_text(encoding="utf-8"))
    v = checker.check(problem, sol)
    res["valid"] = bool(v["valid"])
    res["n"] = int(v["n"])
    res["coverage"] = round(100.0 * float(v["utilization"]), 3)
    if not v["valid"]:
        res.update(ok=False, error=str(v["errors"][:2]))
        return res
    m = safety.margin_audit(problem, sol, required=1.0001)
    res["margin_ok"] = bool(m["margin_ok"])
    res["gap_lb"] = m["minimum_gap_lower_bound_mm"]
    o = bs_pair_runner.check_orientation_compliance(problem, sol, mode)
    res["orientation_ok"] = bool(o["ok"])
    res["ok"] = bool(res["margin_ok"] and res["orientation_ok"] and res["n"] >= 1)
    return res


def gate4(rows, spyrrow: Path, bz: float, bbs: float, jobs: int, work: Path) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    tasks = [(r, m, bz if m == "Z" else bbs) for r in rows for m in ("Z", "B", "S")]
    results: dict[str, dict] = {r["id"]: {} for r in rows}
    running = []
    problems = {r["id"]: load_problem(r) for r in rows}
    while tasks or running:
        while tasks and len(running) < min(jobs, 2):
            if free_mb() < 800:
                break
            row, mode, budget = tasks.pop(0)
            proc, out, t0 = run_solver(row, mode, budget, spyrrow, work)
            running.append((proc, row, mode, out, t0))
        time.sleep(1.0)
        for item in list(running):
            proc, row, mode, out, t0 = item
            if proc.poll() is None:
                continue
            running.remove(item)
            tail = proc.stdout.read() if proc.stdout else ""
            res = evaluate(problems[row["id"]], out, mode, proc.returncode, tail)
            res["wall_s"] = round(time.time() - t0, 1)
            results[row["id"]][mode] = res
            print(f"  gate4 {row['id']} {mode}: n={res.get('n')} cov={res.get('coverage')} ok={res.get('ok')}", flush=True)
            if mode == "Z" and out.exists():
                try:
                    render_layout(problems[row["id"]], json.loads(out.read_text(encoding="utf-8")),
                                  PREVIEW_DIR / f"{row['id']}_smokeZ.png", f"{row['id']} Mode Z smoke")
                except Exception as exc:  # noqa: BLE001
                    print("  smoke render failed", exc)
    return results


def gate4_verdict(res: dict) -> list[str]:
    errs = []
    for m in ("Z", "B", "S"):
        r = res.get(m)
        if not r:
            errs.append(f"mode {m} missing")
        elif not r.get("ok"):
            errs.append(f"mode {m}: {r.get('error') or 'failed (margin/orientation/n)'}")
    z = res.get("Z", {})
    if z.get("coverage") is not None and not 74.0 <= z["coverage"] <= 87.0:
        errs.append(f"mode Z coverage {z['coverage']} outside 74-87")
    return errs


# ------------------------------------------------------------------------------------------------
# Gate 0 / 5 structural
# ------------------------------------------------------------------------------------------------


def gate0(row: dict) -> list[str]:
    errs = []
    md = row.get("metadata", {})
    for k in ("source", "commit", "licence", "units", "seam_allowance_mm", "grain", "curve_tolerance_mm", "components"):
        if k not in md:
            errs.append(f"metadata.{k} missing")
    if md.get("source") != "GarmentCode" or md.get("commit") != "3b3c23c" or md.get("licence") != "MIT":
        errs.append("provenance source/commit/licence wrong")
    for comp in md.get("components", []):
        if not (ROOT / comp["source_spec"]).exists():
            errs.append(f"source spec missing: {comp['source_spec']}")
    return errs


def gate5(row: dict) -> list[str]:
    errs = []
    path = ROOT / row["file"]
    if not path.exists():
        return [f"missing file {row['file']}"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
        errs.append("sha256 mismatch")
    rel = Path(row["file"]).as_posix()
    if not rel.startswith("bench/data/mini_garment/") or any(f"/{x}/" in rel for x in FORBIDDEN):
        errs.append(f"file outside the isolated directory: {rel}")
    return errs


# ------------------------------------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gates", default="1,2,3")
    ap.add_argument("--gate4", action="store_true")
    ap.add_argument("--spyrrow", default="")
    ap.add_argument("--budget-z", type=float, default=60.0)
    ap.add_argument("--budget-bs", type=float, default=30.0)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--work", default=str(Path(os.environ.get("TEMP", ".")) / "mg_gate4"))
    ap.add_argument("--no-write", action="store_true", help="do not write summary files / manifest gates")
    args = ap.parse_args()

    import checker
    sha = hashlib.sha256((ROOT / "checker" / "checker.py").read_bytes()).hexdigest()
    if sha != CHECKER_SHA:
        print("FATAL: checker sha mismatch", sha)
        return 2
    gates = {int(g) for g in args.gates.split(",") if g}
    all_rows = load_manifest()
    rows = [r for r in all_rows if not args.only or r["id"] in args.only]
    fails = 0
    summary = {}
    for row in rows:
        problem = load_problem(row)
        res = {"gate0": gate0(row), "gate5": gate5(row)}
        if 1 in gates:
            res["gate1"] = gate1(problem)
        if 2 in gates:
            res["gate2"] = gate2(problem, row)
        if 3 in gates:
            res["gate3"] = gate3_structural(problem, row)
            render_preview(problem, row, PREVIEW_DIR / f"{row['id']}.png")
        summary[row["id"]] = res
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        print("duplicate ids")
        fails += 1
    if args.gate4:
        if not args.spyrrow:
            ap.error("--gate4 needs --spyrrow")
        g4 = gate4(rows, Path(args.spyrrow), args.budget_z, args.budget_bs, args.jobs, Path(args.work))
        for rid, r in g4.items():
            summary[rid]["gate4_results"] = r
            summary[rid]["gate4"] = gate4_verdict(r)
        if not args.no_write:
            gp = DATA_DIR / "gate4_results.json"
            merged = json.loads(gp.read_text(encoding="utf-8")) if args.only and gp.exists() else {}
            merged.update(g4)
            gp.write_text(json.dumps(merged, indent=1), encoding="utf-8")
    for rid, res in summary.items():
        bad = {k: v for k, v in res.items() if k.startswith("gate") and k != "gate4_results" and v}
        if bad:
            fails += 1
            print("FAIL", rid, json.dumps(bad)[:600])
    if not args.no_write:
        for row in rows:
            res = summary[row["id"]]
            row["gates"] = dict(row.get("gates", {}))
            for k in ("gate0", "gate1", "gate2", "gate3", "gate4", "gate5"):
                if k in res:
                    row["gates"][k] = "pass" if not res[k] else "FAIL"
            if "gate4_results" in res:
                row["gates"]["gate4_results"] = res["gate4_results"]
        # keep manifest in sync (only gates field changes)
        MANIFEST.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in all_rows), encoding="utf-8")
        if args.only and (DATA_DIR / "validation_summary.json").exists():
            old = json.loads((DATA_DIR / "validation_summary.json").read_text(encoding="utf-8"))
            old.update(summary)
            summary = old
        (DATA_DIR / "validation_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        lines = ["| id | " + " | ".join(f"g{g}" for g in range(0, 6)) + " |", "|---|" + "---|" * 6]
        for rid, res in summary.items():
            cells = []
            for g in range(0, 6):
                k = f"gate{g}"
                cells.append("-" if k not in res else ("pass" if not res[k] else "FAIL"))
            lines.append(f"| {rid} | " + " | ".join(cells) + " |")
        (DATA_DIR / "validation_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("problems:", len(rows), "failing:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())

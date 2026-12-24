#!/usr/bin/env python
"""Validate RealGarment v2: Gates 1-4 (Gate 5 is `pytest -q scripts/test_realgarment_v2.py`).

  python bench/data/realgarment_v2/tools/validate_rg2.py                  # Gates 1, 2, 3 (renders previews)
  python bench/data/realgarment_v2/tools/validate_rg2.py --gates 1,2      # no rendering
  python bench/data/realgarment_v2/tools/validate_rg2.py --gate4 --spyrrow <dir with spyrrow 0.10.0>

Gate 1  checker/checker.py parse_instance + simple/valid/CCW polygons, 1..30 types, <= 40 pieces/kit,
        no repeated / collinear / spike vertices, every piece fits L x W at 0 deg (legal in Z, B and S).
Gate 2  5 <= ub <= 35, factory roll sizes, longest piece side 40..1400 mm, finite positive areas.
Gate 3  PNG contact sheet per case in previews/ (+ overview sheets); the visual verdict is in README.md.
Gate 4  5 s smoke solve (tools/smoke_solve.py: the BOLT flat path, spyrrow tiles + tile_v2 chain DP) on
        one Z, one B, one S and one circle case; scored with checker/checker.py, solver/safety.margin_audit
        (>= 1.0001 mm) and the B/S orientation audit. Results: validation/gate4_smoke.json.
Exit code 0 only when every selected gate passes for every case.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rg2_common as C  # noqa: E402

VALID_DIR = C.DATA_DIR / "validation"
GATE4_CASES = {  # Z: hood + raglan curves; B: coverall with ankle-to-neck panels and a deep leg V;
    "Z": "fs_hoodie_raglan_L_rotZ",          # S: chinos with waistband / belt-loop strips; circle: the
    "B": "fs_coverall_S_M_rotB",             # RG-100 bucket hat bundle (BTC radius format), sheet fixed.
    "S": "fs_chinos_M_XL_rotS",
    "circle": "rg_bucket_hat_S_M_L_rotS",
}


# ------------------------------------------------------------------------------------------------
# Gate 3 rendering
# ------------------------------------------------------------------------------------------------


def _layout(pieces, row_w=2600.0, gap=120.0, label_h=90.0):
    dims = [C.piece_wh(p) for p in pieces]
    order = sorted(range(len(pieces)), key=lambda i: -dims[i][0] * dims[i][1])
    x = y = rowh = 0.0
    place = []
    for i in order:
        w, h = dims[i]
        if x > 0 and x + w > row_w:
            x, y, rowh = 0.0, y + rowh + gap + label_h, 0.0
        place.append((i, x, y))
        x += w + gap
        rowh = max(rowh, h)
    return place, dims, y + rowh + label_h


def render_case(case: dict, row: dict, out: Path, ax=None, compact=False) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon as MPoly

    pieces = case["pieces"]
    place, dims, total_h = _layout(pieces)
    total_w = max(x + dims[i][0] for i, x, _ in place)
    own = ax is None
    if own:
        fig_w = 11.0
        fig_h = max(3.2, min(16.0, fig_w * (total_h + 380) / (total_w + 160)))
        fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=72)
    ax.set_aspect("equal")
    colors = {"rg": "#f4c7c3", "fs": "#c6dbef", "up": "#d9ead3"}
    face = colors.get(row["family"], "#eeeeee")
    for i, px, py in place:
        p = pieces[i]
        w, h = dims[i]
        if "radius" in p:
            r = p["radius"]
            ax.add_patch(Circle((px + r, py + r), r, facecolor="#ffe599", edgecolor="#333", linewidth=0.7))
        else:
            ax.add_patch(MPoly([(vx + px, vy + py) for vx, vy in p["vertices"]], closed=True,
                               facecolor=face, edgecolor="#222", linewidth=0.6))
        if not compact:
            ax.text(px, py + h + 12, f"{p['id']} x{p['quantity']}  {w:.0f}x{h:.0f}", fontsize=5.5,
                    va="bottom", clip_on=False)
        else:
            ax.text(px, py + h + 10, f"{p['id']}x{p['quantity']}", fontsize=4, va="bottom", clip_on=False)
    ax.annotate("", xy=(600, -140), xytext=(0, -140), arrowprops=dict(arrowstyle="->", lw=1.6, color="#0a5"))
    ax.text(0, -190, "grain = sheet X (0 deg)", fontsize=6 if compact else 8, color="#0a5", va="top")
    ax.plot([900, 1900], [-140, -140], color="k", lw=2.5)
    ax.text(1400, -175, "1000 mm", fontsize=6 if compact else 8, ha="center", va="top")
    f = row["features"]
    title = (f"{row['id']}\n{row['garment']} | {'+'.join(row['sizes'])}{' ratio ' + row['ratio'] if row.get('ratio') else ''}"
             f" | mode {row['rotation']} | {row['L']}x{row['W']} {row['fabric']} | ub {row['ub']} | kit {f['kit_pct']:.2f}%"
             f" | {f['types']} types / {f['pieces_per_kit']} pcs")
    ax.set_title(title, fontsize=6.5 if compact else 8.5)
    ax.set_xlim(-60, max(total_w, 2000) + 60)
    ax.set_ylim(-330, total_h + 30)
    ax.tick_params(labelsize=5)
    if own:
        ax.grid(True, linewidth=0.2)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, bbox_inches="tight")
        plt.close(fig)


def render_overviews(rows: list) -> list:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    outs = []
    per = 6
    for k in range(0, len(rows), per):
        chunk = rows[k:k + per]
        fig, axes = plt.subplots(3, 2, figsize=(14, 15), dpi=64)
        for ax, row in zip(axes.flat, chunk):
            render_case(C.load_case(row), row, None, ax=ax, compact=True)
        for ax in list(axes.flat)[len(chunk):]:
            ax.axis("off")
        fig.tight_layout()
        out = C.PREVIEW_DIR / f"overview_{k // per + 1:02d}.png"
        fig.savefig(out)
        plt.close(fig)
        outs.append(out)
    return outs


def render_layout(case: dict, sol: dict, out: Path, title: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Polygon as MPoly, Rectangle

    fig, ax = plt.subplots(figsize=(16, 16 * case["W"] / case["L"] + 1.2), dpi=72)
    ax.add_patch(Rectangle((0, 0), case["L"], case["W"], fill=False, edgecolor="k", linewidth=1))
    cmap = plt.get_cmap("tab20")
    radius = {p["id"]: p.get("radius") for p in case["pieces"]}
    for pl in sol.get("placements", []):
        col = cmap(int(pl["set_id"]) % 20)
        if "center" in pl:
            ax.add_patch(Circle(tuple(pl["center"]), radius[pl["piece_id"]], facecolor=col, alpha=0.85,
                                edgecolor="#222", linewidth=0.4))
        else:
            ax.add_patch(MPoly(pl["vertices"], closed=True, facecolor=col, alpha=0.85, edgecolor="#222",
                               linewidth=0.4))
    ax.set_xlim(-20, case["L"] + 20)
    ax.set_ylim(-20, case["W"] + 20)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=9)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------------------------------------
# Gate 4 smoke solve
# ------------------------------------------------------------------------------------------------


def find_row(rows, suffix):
    hits = [r for r in rows if r["id"].endswith(suffix) or suffix in r["id"]]
    if len(hits) != 1:
        raise KeyError(f"gate4 case {suffix!r} matches {len(hits)} rows")
    return hits[0]


def smoke_one(row: dict, mode: str, budget: float, spyrrow: Path, work: Path, seed: int = 42) -> dict:
    sys.path.insert(0, str(C.ROOT / "checker"))
    sys.path.insert(0, str(C.ROOT / "solver"))
    sys.path.insert(0, str(C.ROOT / "experiments" / "wallpaper_router"))
    import checker
    import safety
    import bs_pair_runner

    work.mkdir(parents=True, exist_ok=True)
    out = work / f"{row['id']}.out.json"
    ev = work / f"{row['id']}.events.jsonl"
    for f in (out, ev):
        if f.exists():
            f.unlink()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(spyrrow) + os.pathsep + env.get("PYTHONPATH", "")
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        env[k] = "1"
    cmd = [sys.executable, "-B", str(Path(__file__).resolve().parent / "smoke_solve.py"),
           str(C.ROOT / row["file"]), str(out), mode, str(budget), str(seed)]
    t0 = time.time()
    flags = 0x00004000 if os.name == "nt" else 0  # BELOW_NORMAL_PRIORITY_CLASS
    proc = subprocess.run(cmd, cwd=str(C.ROOT), env=env, capture_output=True, text=True,
                          timeout=budget + 120, creationflags=flags)
    wall = time.time() - t0
    res = {"case": row["id"], "mode": mode, "budget_s": budget, "wall_s": round(wall, 2), "rc": proc.returncode,
           "solver": "tools/smoke_solve.py (spyrrow 0.10.0 tiles + tile_v2 chain DP)", "seed": seed}
    try:
        res["solver_info"] = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        pass
    if proc.returncode != 0 or not out.exists():
        res.update(ok=False, crash=True, tail=(proc.stdout + proc.stderr)[-800:])
        return res
    case = C.load_case(row)
    sol = json.loads(out.read_text(encoding="utf-8"))
    v = checker.check(case, sol)
    res.update(valid=bool(v["valid"]), n=int(v["n"]), utilization_pct=round(100 * v["utilization"], 3),
               ub=C.compute_ub(case), checker_errors=v["errors"][:3])
    m = safety.margin_audit(case, sol, required=1.0001)
    res.update(margin_ok=bool(m["margin_ok"]), gap_lower_bound_mm=m["minimum_gap_lower_bound_mm"])
    o = bs_pair_runner.check_orientation_compliance(case, sol, mode)
    res.update(orientation_ok=bool(o["ok"]), orientation_checked=o["checked"])
    res["crash"] = False
    res["ok"] = bool(res["valid"] and res["margin_ok"] and res["orientation_ok"] and res["n"] >= 1)
    try:
        render_layout(case, sol, C.PREVIEW_DIR / f"smoke_{row['id']}.png",
                      f"Gate 4 smoke {row['id']} mode {mode} {budget:g}s: n={res['n']} "
                      f"({res['utilization_pct']}%), ub {res['ub']}")
    except Exception as exc:  # noqa: BLE001
        res["render_error"] = str(exc)
    return res


# ------------------------------------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gates", default="1,2,3")
    ap.add_argument("--gate4", action="store_true")
    ap.add_argument("--spyrrow", default="")
    ap.add_argument("--budget", type=float, default=5.0)
    ap.add_argument("--work", default=str(Path(os.environ.get("KIROCREW_SCRATCH", os.environ.get("TEMP", "."))) / "rg2_gate4"))
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()

    if C.sha256_file(C.ROOT / "checker" / "checker.py") != C.CHECKER_SHA:
        print("FATAL: checker/checker.py SHA-256 changed")
        return 2
    gates = {int(g) for g in args.gates.split(",") if g}
    man = C.load_manifest()
    rows = man["rows"]
    summary, fails = {}, 0
    for row in rows:
        case = C.load_case(row)
        res = {}
        if C.sha256_file(C.ROOT / row["file"]) != row["sha256"]:
            res["sha256"] = ["file sha256 differs from manifest"]
        if 1 in gates:
            res["gate1"] = C.gate1_errors(case)
        if 2 in gates:
            res["gate2"] = C.gate2_errors(case, row)
        if 3 in gates:
            render_case(case, row, C.PREVIEW_DIR / f"{row['id']}.png")
            res["gate3"] = [] if (C.PREVIEW_DIR / f"{row['id']}.png").exists() else ["preview missing"]
        summary[row["id"]] = res
        bad = {k: v for k, v in res.items() if v}
        if bad:
            fails += 1
            print("FAIL", row["id"], json.dumps(bad)[:500])
    if 3 in gates:
        outs = render_overviews(rows)
        print("overview sheets:", len(outs))
    g4 = None
    if args.gate4:
        if not args.spyrrow:
            ap.error("--gate4 needs --spyrrow")
        g4 = {}
        for label, suffix in GATE4_CASES.items():
            row = find_row(rows, suffix)
            mode = row["rotation"]
            r = smoke_one(row, mode, args.budget, Path(args.spyrrow), Path(args.work))
            r["slot"] = label
            g4[label] = r
            print(f"gate4 {label:6s} {row['id']}: ok={r.get('ok')} n={r.get('n')} ub={r.get('ub')} "
                  f"util={r.get('utilization_pct')} gap>={r.get('gap_lower_bound_mm')} wall={r['wall_s']}s")
            if not r.get("ok"):
                fails += 1
    if not args.no_write:
        VALID_DIR.mkdir(parents=True, exist_ok=True)
        if gates & {1, 2, 3}:
            failing = sorted(cid for cid, res in summary.items() if any(res.values()))
            (VALID_DIR / "gates_1_3.json").write_text(json.dumps(
                {"cases": len(rows), "gates": sorted(gates & {1, 2, 3}), "failing": failing,
                 "results": summary}, indent=1) + "\n", encoding="utf-8")
        if g4 is not None:
            (VALID_DIR / "gate4_smoke.json").write_text(json.dumps(g4, indent=1) + "\n", encoding="utf-8")
    print("cases:", len(rows), "failing:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())

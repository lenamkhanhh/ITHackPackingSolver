"""Mini-smoke + demo co che cho cavity_lns (KHONG do thong ke).

python smoke_cavity.py <case.json> --seed 42 --base-s 10 --rr-s 20 [--inject-gap 600] [--gap-at 0.35] [--endcap-frac 0.20] --out out.json

Cac buoc: (1) dung layout co so N bo bang direct_full_n_solve; (2) tuy chon CHEN KHOANG RONG (dich moi manh co tam x > gap_at*extent
sang phai G mm; layout van hop le) = ca synthetic; (3) nhanh 'endcap_like': ghim het tru `endcap_frac` manh cuoi dai (tuong duong tap tu do cua
End-Cap, dung cung primitive, cung giay, cung seed); (4) nhanh 'cavity': cavity_ruin_recreate. Moi layout ra deu qua checker/checker.py.
"""
import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cavity_lns as cl  # noqa: E402

cl.ensure_paths()
sys.path.insert(0, str(cl.ROOT / "checker"))
from orientation import OrientationPolicy  # noqa: E402
import checker as checker_mod  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import wallpaper_lib as wl  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402


def check(problem, placed, pieces):
    layout, _, ext, _ = tv2._layout_from_placed_tuples(placed, pieces)
    out = {"placements": layout["placements"]}
    prob = {**problem, "L": int(math.ceil(ext) + 2)}
    v = checker_mod.check(prob, out)
    return bool(v.get("valid")), round(ext, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--base-s", type=int, default=10)
    ap.add_argument("--rr-s", type=int, default=20)
    ap.add_argument("--frac-ub", type=float, default=0.85)
    ap.add_argument("--inject-gap", type=float, default=0.0)
    ap.add_argument("--gap-at", type=float, default=0.35)
    ap.add_argument("--endcap-frac", type=float, default=0.20)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--control", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()

    data = json.load(open(a.case, encoding="utf-8-sig"))
    L, W, pieces = read_problem(data)
    area = sum(p.area * p.quantity for p in pieces.values())
    ub = math.floor(L * W / area + 1e-6)
    N = max(2, int(a.frac_ub * ub))
    spy, _ = tv2.init_spyrrow()
    policy = OrientationPolicy(mode="Z", tilt_deg=0.0)
    res = {"case": Path(a.case).stem, "seed": a.seed, "N": N, "inject_gap": a.inject_gap}

    t0 = time.monotonic()
    base, binfo = wl.direct_full_n_solve(spy, data, pieces, target_n=N, seconds=a.base_s, seed=a.seed,
                                         workers=a.workers, policy=policy, validate_fn=validate_layout, tag="cav_base")
    if base is None:
        res["error"] = f"base_failed {binfo}"
        print(json.dumps(res))
        return 2
    placed = list(base.placed[0])
    res["pcs"] = len(placed)
    res["base_ok"], res["base_ext"] = check(data, placed, pieces)
    base_placed = list(placed)
    variants = [("gap", a.inject_gap)] if a.inject_gap > 0 else [("natural", 0.0)]
    if a.inject_gap > 0 and a.control:
        variants = [("control", 0.0)] + variants
    for vname, G in variants:
        placed = list(base_placed)
        r = {"inject_gap": G}
        if G > 0:
            ext = cl.extent_of(placed, pieces)
            x0 = min(cl.piece_geom(*t, pieces)[1][0] for t in placed)
            xg = x0 + a.gap_at * ext
            placed = [(pid, ang, x + (G if 0.5 * sum(cl.piece_geom(pid, ang, x, y, pieces)[1][0::2]) > xg else 0.0), y)
                      for pid, ang, x, y in placed]
            r["gap_x"] = round(xg, 1)
        r["in_ok"], r["in_ext"] = check(data, placed, pieces)
        cx = sorted(range(len(placed)), key=lambda i: sum(cl.piece_geom(*placed[i], pieces)[1][0::2]))
        k = max(1, int(round(a.endcap_frac * len(placed))))
        fi = set(cx[-k:])
        pin = [t for i, t in enumerate(placed) if i not in fi]
        fre = [t for i, t in enumerate(placed) if i in fi]
        t1 = time.monotonic()
        nf, info = wl._run_one_pinned_cap_v2(spy, data, pieces, pin, fre, seconds=a.rr_s, seed=a.seed, workers=a.workers, policy=policy,
                                             start_relief=base.relief, flip_180=False, top_y=None, core_barrier_x=None, expl_pin=True, tag="endcap_like")
        if nf is None:
            r["endcap_like"] = {"ok": False, "reason": str(info.get("reason"))[:100]}
        else:
            ok, ext = check(data, pin + nf, pieces)
            r["endcap_like"] = {"valid": ok, "ext": ext, "gain": round(r["in_ext"] - ext, 3), "n_free": k, "s": round(time.monotonic() - t1, 1)}
        cfg = cl.CavityConfig(seconds=a.rr_s, seed=a.seed, workers=a.workers)
        t2 = time.monotonic()
        new, cinfo = cl.cavity_ruin_recreate(spy, data, pieces, placed, cfg=cfg, policy=policy, validate_fn=validate_layout, start_relief=base.relief)
        cres = {"returned": new is not None, "s": round(time.monotonic() - t2, 1), "info": cinfo, "events": cfg.events}
        if new is not None:
            ok, ext = check(data, new, pieces)
            cres.update(valid=ok, ext=ext, gain=round(r["in_ext"] - ext, 3))
        r["cavity"] = cres
        res[vname] = r
    print(json.dumps(res))
    if a.out:
        with open(a.out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(res) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


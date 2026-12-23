"""Probe P2 (huong b): Cavity Ruin-and-Recreate / Pinned-Window vs Razor + SLP tren CUNG layout.

Probe TUONG DOI, khong tai hien 9 ca GHA (JSON GHA khong co layout):
  1. Tu tao layout: giai thang N bo (N = floor(frac * ub)) bang `direct_full_n_solve` <= 40 s, 3 worker.
  2. Bai sat mep nhan tao: L' = extent - d (d = 3 mm). Thanh cong = extent cuoi <= L'.
  3. Ba nhanh, cung T giay, cung 3 worker, roi cung SLP 4 s (Phase 4):
     razor : whole-strip squeeze, SQUEEZE_OVERRIDES_RAZOR (dung y Phase 3.3 cua wp21_cleanfix)
     win   : Pinned-Window: ghim moi manh co tam x < x_a, mo khoa cua so duoi [x_a, end] chua `frac_free` so manh,
             giu nguyen vi tri ban dau (= nap phai sau hon ExplPin), `optimize_pinned_cap` explore-enabled
     lns   : nhu `win` nhung RUIN truoc: rut cac manh trong cua so ra, xep thanh 1 hang ben phai dai
             (thu tu xao tron theo seed), roi RECREATE bang `optimize_pinned_cap` explore-enabled.
Usage: python p2_cavity_lns.py <case.json> <seed> [frac_ub=0.85] [T=20] [d=3] [frac_free=0.2]
"""
import json
import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
P = os.environ.get("SPYRROW_PATCHED_DIR")
if P:
    sys.path.insert(0, P)
for sub in ("wallpaper_router", "bigjump_v3", "periodic_x", "bolt_z300", "hybrid_v1/frozen/checker", "hybrid_v1/frozen/solver", "hybrid_v1/frozen/vinh"):
    sys.path.insert(0, os.path.join(ROOT, "experiments", sub))

from orientation import OrientationPolicy  # noqa: E402
import slp_compact as slp  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import unroll_periodic as up  # noqa: E402
import wallpaper_lib as wl  # noqa: E402
from trial_wallpaper import SQUEEZE_OVERRIDES_RAZOR  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

case, seed = sys.argv[1], int(sys.argv[2])
frac_ub = float(sys.argv[3]) if len(sys.argv) > 3 else 0.85
T = int(sys.argv[4]) if len(sys.argv) > 4 else 20
d_mm = float(sys.argv[5]) if len(sys.argv) > 5 else 3.0
frac_free = float(sys.argv[6]) if len(sys.argv) > 6 else 0.20

data = json.load(open(case, encoding="utf-8-sig"))
L, W, pieces = read_problem(data)
A = sum(p.area * p.quantity for p in pieces.values())
ub = math.floor(L * W / A + 1e-6)
N = max(2, int(frac_ub * ub))
spy, _ = tv2.init_spyrrow()
policy = OrientationPolicy(mode="Z", tilt_deg=0.0)

t0 = time.monotonic()
base, binfo = wl.direct_full_n_solve(spy, data, pieces, target_n=N, seconds=40, seed=seed, workers=3, policy=policy, validate_fn=validate_layout, tag="p2base")
assert base is not None, binfo
E0 = base.extent
Lp = E0 - d_mm
print(f"case {os.path.basename(case)} N={N} ub={ub} base_ext={E0:.2f} L'={Lp:.2f} pcs={len(base.placed[0])} t={time.monotonic()-t0:.0f}s", flush=True)
prob_p = {**data, "L": Lp}


def finish(tuples, tag):
    """Validate + SLP 4 s (Phase 4 semantics: only when <= L' + 18)."""
    layout, norm, ext, _ = tv2._layout_from_placed_tuples(tuples, pieces)
    ok = bool(validate_layout({**data, "L": math.ceil(ext) + 2}, layout)["valid"])
    ext_slp = ext
    if ok and Lp < ext <= Lp + 18.0:
        st, e2, _ = slp.slp_compact_strip(norm, pieces, width=float(W), target_length=float(Lp), allow_rotation=True, max_iters=14, time_budget_s=4.0, target_gap=1.0006, min_accept_gap=1.0003)
        lay2, _, e3, _ = tv2._layout_from_placed_tuples(st, pieces)
        if e3 < ext - 0.01 and validate_layout({**data, "L": math.ceil(e3) + 2}, lay2)["valid"]:
            ext_slp = e3
    return {"ext": round(ext, 3), "ext_slp": round(ext_slp, 3), "valid": ok, "hit": bool(ok and ext_slp <= Lp + 1e-6)}


res = {"case": os.path.basename(case), "seed": seed, "N": N, "pcs": len(base.placed[0]), "base_ext": round(E0, 3), "L_art": round(Lp, 3), "T": T, "frac_free": frac_free}

# --- razor ---
t1 = time.monotonic()
sq, out = tv2.whole_strip_spyrrow_squeeze(spy, prob_p, pieces, [base], [0.0], [0], target_n=N, workers=3, seconds=T, seed=seed + 11, policy=policy, validate_fn=validate_layout, exploration_s=3, custom_overrides=SQUEEZE_OVERRIDES_RAZOR)
res["razor"] = finish(sq.placed[0], "razor") if sq is not None else {"ext": None, "hit": False}
res["razor"]["s"] = round(time.monotonic() - t1, 1)
print("razor", res["razor"], flush=True)

# --- window split by x-centre ---
tups = list(base.placed[0])
cx = [(0.5 * (up._piece_geom(*t, pieces)[2][0] + up._piece_geom(*t, pieces)[2][2]), i) for i, t in enumerate(tups)]
cx.sort()
n_free = max(4, int(round(frac_free * len(tups))))
free_idx = {i for _, i in cx[-n_free:]}
pinned = [t for i, t in enumerate(tups) if i not in free_idx]
free = [t for i, t in enumerate(tups) if i in free_idx]
x_a = cx[-n_free][0]
res["x_a"] = round(x_a, 1)

for name in ("win", "lns"):
    t1 = time.monotonic()
    f_in = list(free)
    if name == "lns":
        rnd = random.Random(seed)
        rnd.shuffle(f_in)
        xcur = E0 + 5.0
        moved = []
        for pid, ang, x, y in f_in:
            bb = up._piece_geom(pid, ang, x, y, pieces)[2]
            dx = xcur - bb[0]
            moved.append((pid, ang, x + dx, y))
            xcur += (bb[2] - bb[0]) + 2.5
        f_in = moved
    new_free, info = wl._run_one_pinned_cap_v2(spy, data, pieces, pinned, f_in, seconds=T, seed=seed + 21, workers=3, policy=policy, start_relief=base.relief, flip_180=False, top_y=None, core_barrier_x=None, expl_pin=True, tag=f"p2_{name}")
    if new_free is None:
        res[name] = {"ext": None, "hit": False, "reason": str(info.get("reason"))[:120]}
    else:
        res[name] = finish(pinned + new_free, name)
    res[name]["s"] = round(time.monotonic() - t1, 1)
    print(name, res[name], flush=True)

print("REC", json.dumps(res), flush=True)
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
with open(os.path.join(HERE, "out", "P2.jsonl"), "a", encoding="utf-8") as fh:
    fh.write(json.dumps(res) + "\n")

"""Probe P3 (huong 3a): Two-Stage Big-First + Small-Pocket-Filler vs xep 1 luot, tren rap Group C (area_ratio > 15x).

Cung N bo, cung tong thoi gian T_tot, cung 3 worker, cung mode:
  one   : `direct_full_n_solve` tat ca manh, T_tot giay.
  big1st: stage 1 `direct_full_n_solve` chi cac loai manh lon (tong >= big_frac dien tich bo), 0.6*T_tot;
          stage 2: ghim cac manh lon, xep cac manh nho thanh 1 hang ben phai dai (hop le), roi
          `optimize_pinned_cap` explore-enabled 0.4*T_tot de nhet chung vao hoc. Ket qua = do dai dai.
Usage: python p3_bigfirst.py <case.json> <seed> <mode Z|B|S> [N] [T_tot=60] [big_frac=0.80]
"""
import json
import math
import os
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
import tile_v2 as tv2  # noqa: E402
import unroll_periodic as up  # noqa: E402
import wallpaper_lib as wl  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

case, seed, mode = sys.argv[1], int(sys.argv[2]), sys.argv[3]
data = json.load(open(case, encoding="utf-8-sig"))
L, W, pieces = read_problem(data)
A = sum(p.area * p.quantity for p in pieces.values())
ub = math.floor(L * W / A + 1e-6)
N = int(sys.argv[4]) if len(sys.argv) > 4 and int(sys.argv[4]) > 0 else max(1, ub - 1)
T = int(sys.argv[5]) if len(sys.argv) > 5 else 60
big_frac = float(sys.argv[6]) if len(sys.argv) > 6 else 0.80
spy, _ = tv2.init_spyrrow()
policy = OrientationPolicy(mode=mode, tilt_deg=0.0)

order = sorted(pieces.items(), key=lambda kv: -kv[1].area)
big, acc = set(), 0.0
for pid, p in order:
    if acc >= big_frac * A:
        break
    big.add(pid)
    acc += p.area * p.quantity
small = [pid for pid in pieces if pid not in big]
res = {"case": os.path.basename(case), "seed": seed, "mode": mode, "N": N, "ub": ub, "T": T, "big_types": len(big), "small_types": len(small),
       "area_ratio": round(order[0][1].area / order[-1][1].area, 1), "big_area_frac": round(acc / A, 3)}

t0 = time.monotonic()
one, _ = wl.direct_full_n_solve(spy, data, pieces, target_n=N, seconds=T, seed=seed, workers=3, policy=policy, validate_fn=validate_layout, tag="p3one")
res["one"] = None if one is None else round(one.extent, 2)
res["one_s"] = round(time.monotonic() - t0, 1)
print("one", res["one"], flush=True)

# stage 1: big pieces only (custom inventory, sets=0 skips the whole-kit validation)
t0 = time.monotonic()
cnt_big = {pid: int(pieces[pid].quantity) * N for pid in big}
s1 = int(round(0.6 * T))
d_s = int(round(s1 * 0.62))
tb = tv2.build_tile_spyrrow(spy, data, pieces, cnt_big, sets=0, seconds=d_s, seed=seed, workers=3, policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag="p3big_d")
if tb is not None:
    tbs = tv2.squeeze_placed_spyrrow(spy, data, pieces, tb.placed[0], tb.extent, tb.counts, sets=0, seconds=max(4, s1 - d_s - 1), seed=seed + 101, workers=3, policy=policy, validate_fn=validate_layout, start_relief=tb.relief, exploration_s=3, tag="p3big_sq")
    tb = tbs if (tbs is not None and tbs.extent < tb.extent) else tb
res["big_only"] = None if tb is None else round(tb.extent, 2)
if tb is not None and small:
    pinned = list(tb.placed[0])
    xcur = tb.extent + 5.0
    free = []
    for pid in sorted(small, key=lambda q: -pieces[q].area):
        for _ in range(int(pieces[pid].quantity) * N):
            ang = 0.0
            bb = up._piece_geom(pid, ang, 0.0, 0.0, pieces)[2]
            free.append((pid, ang, xcur - bb[0], 2.0 - bb[1]))
            xcur += (bb[2] - bb[0]) + 2.5
    new_free, info = wl._run_one_pinned_cap_v2(spy, data, pieces, pinned, free, seconds=max(4, T - s1), seed=seed + 7, workers=3, policy=policy, start_relief=tb.relief, flip_180=False, top_y=None, core_barrier_x=None, expl_pin=True, tag="p3fill")
    if new_free is not None:
        layout, _, ext, _ = tv2._layout_from_placed_tuples(pinned + new_free, pieces)
        ok = bool(validate_layout({**data, "L": math.ceil(ext) + 2}, layout)["valid"])
        res["big1st"] = round(ext, 2) if ok else None
        res["big1st_valid"] = ok
    else:
        res["big1st"] = None
        res["big1st_reason"] = str(info.get("reason"))[:120]
res["big1st_s"] = round(time.monotonic() - t0, 1)
print("REC", json.dumps(res), flush=True)
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
with open(os.path.join(HERE, "out", "P3.jsonl"), "a", encoding="utf-8") as fh:
    fh.write(json.dumps(res) + "\n")

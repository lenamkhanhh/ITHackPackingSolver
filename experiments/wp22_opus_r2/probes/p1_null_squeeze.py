"""Probe P1: vi sao Track B / Deep-Rescue tra `after: null` sau Track W (p2 pin tile)?

Dung lai chinh duong Track W cua trial_wallpaper (build p2 -> squeeze p2 -> unroll OptCut -> pinned-cap -> whole-strip squeeze)
voi thoi gian ngan, bat ngoai le cua spyrrow `instance.solve` va in tung lan thu relief.
Chi do. Khong ghi vao module chung. Usage:
  python p1_null_squeeze.py <case.json> <seed> [build_s=20] [sq_s=12] [pin_s=12] [ws_s=8]
Env: SPYRROW_PATCHED_DIR.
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

import bigjump_lib as bj  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402
import tile_v2 as tv2  # noqa: E402
import wallpaper_lib as wl  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

case, seed = sys.argv[1], int(sys.argv[2])
build_s = int(sys.argv[3]) if len(sys.argv) > 3 else 20
sq_s = int(sys.argv[4]) if len(sys.argv) > 4 else 12
pin_s = int(sys.argv[5]) if len(sys.argv) > 5 else 12
ws_s = int(sys.argv[6]) if len(sys.argv) > 6 else 8

data = json.load(open(case, encoding="utf-8-sig"))
L, W, pieces = read_problem(data)
set_area = sum(p.area * p.quantity for p in pieces.values())
ub = math.floor(L * W / set_area + 1e-6)
spy, _ = tv2.init_spyrrow()
policy = OrientationPolicy(mode="Z", tilt_deg=0.0)
k = bj.choose_p2_k(pieces, W, L, ub)[0]
cnt = lambda kk: {pid: int(p.quantity) * kk for pid, p in pieces.items()}  # noqa: E731
print("case", os.path.basename(case), "ub", ub, "k_p2", k, flush=True)

# --- bat ngoai le solve ---
LOG = []
_orig = tv2._strip_instance_counts


class _Proxy:
    def __init__(self, inst):
        self._i = inst

    def solve(self, config, **kw):
        t = time.monotonic()
        try:
            r = self._i.solve(config, **kw)
            LOG.append(("ok", round(time.monotonic() - t, 2)))
            return r
        except Exception as e:  # noqa: BLE001
            LOG.append((type(e).__name__ + ": " + str(e)[:140], round(time.monotonic() - t, 2)))
            raise

    def __getattr__(self, n):
        return getattr(self._i, n)


tv2._strip_instance_counts = lambda *a, **k2: _Proxy(_orig(*a, **k2))

pt = bj.build_p2_tile_spyrrow(spy, data, pieces, cnt(k), sets=k, seconds=build_s, seed=seed, workers=1, policy=policy, tag="p1probe_p2")
psq = bj.squeeze_p2_tile_spyrrow(spy, data, pieces, pt, seconds=sq_s, seed=seed + 1, workers=1, policy=policy, exploration_s=3, tag="p1probe_sq") if pt else None
bp = psq or pt
print("p2 period", None if bp is None else round(bp.period, 2), "rho", None if bp is None else round(bp.sets * set_area / (bp.period * W), 4), "relief", bp.relief if bp else None, flush=True)
LOG.clear()
q = max(4, math.ceil((L + 1.0) / bp.period))
tn = q * bp.sets
rem_t = None
tile, info = wl.unroll_p2_optcut_to_target_tile(bp, pieces, target_n=tn, policy=policy, rem_tile=None, use_optcut=True)
copies = info.pop("copies")
sp = float(info.get("slice_period", bp.period))
print("target_n", tn, "unroll ext", round(tile.extent, 2), flush=True)
pin, pinfo = wl.pinned_core_endcap_flatten_v2(spy, data, pieces, bp, copies, slice_period=sp, target_n=tn, seconds=pin_s, workers=3, seed=seed + 2, policy=policy, validate_fn=validate_layout, rem_tile=None, cap_bump=0, expl_pin=True)
print("pin", None if pin is None else round(pin.extent, 2), "info", {k2: v for k2, v in pinfo.items() if k2 in ("ok", "relief")}, flush=True)
best = pin if (pin is not None and pin.extent < tile.extent) else tile
print("best tile ext", round(best.extent, 2), "relief", best.relief, "tag", best.tag, flush=True)
print("pin L/R relief", (pinfo.get("left") or {}).get("relief"), (pinfo.get("right") or {}).get("relief"), "gain", (pinfo.get("left") or {}).get("gain_mm"), (pinfo.get("right") or {}).get("gain_mm"), flush=True)
ys = [y for pl in best.variants[0]["placements"] for y in tv2._ys(pl, pieces)]
print("tile y-range", round(min(ys), 4), round(max(ys), 4), "W-HEIGHT_TRIM", W - tv2.HEIGHT_TRIM, flush=True)
try:
    import safety  # frozen solver/safety.py (read-only)
    au = safety.margin_audit({**data, "L": math.ceil(best.extent) + 2}, best.variants[0], required=1.0001)
    print("min gap lb", au.get("minimum_gap_lower_bound_mm"), flush=True)
except Exception as e:  # noqa: BLE001
    print("audit err", e)
# --- A/B: cung tile, cung seed, cung giay: squeeze cu (hop W-HEIGHT_TRIM) vs F1 (hop max(W-HT, dinh that)) ---
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
import zl_fixes as zl  # noqa: E402

rec = {"case": os.path.basename(case), "seed": seed, "k": k, "tn": tn, "tile_ext": round(best.extent, 3), "tile_top": round(max(ys), 4),
       "tile_relief": best.relief, "excess_top_mm": round(max(ys) - (W - tv2.HEIGHT_TRIM), 4)}
fine = best.extent <= L + 18
for name, fn in (("old", tv2.squeeze_placed_spyrrow), ("f1", zl.squeeze_placed_headroom)):
    saved = tv2.squeeze_placed_spyrrow
    tv2.squeeze_placed_spyrrow = fn
    for rev in (False, True):
        LOG.clear()
        t0 = time.monotonic()
        sq, out = tv2.whole_strip_spyrrow_squeeze(spy, data, pieces, [best], [0.0], [0], target_n=tn, workers=3, seconds=ws_s, seed=seed + 3, policy=policy, validate_fn=validate_layout, exploration_s=1, fine_overrides=fine, reverse_strip=rev)
        rec[f"{name}_{'rev' if rev else 'fwd'}"] = None if sq is None else round(out, 3)
        rec[f"{name}_{'rev' if rev else 'fwd'}_fails"] = sum(1 for x in LOG if x[0] != "ok")
        rec[f"{name}_{'rev' if rev else 'fwd'}_s"] = round(time.monotonic() - t0, 2)
    tv2.squeeze_placed_spyrrow = saved
print("REC", json.dumps(rec), flush=True)
out_dir = os.path.join(HERE, "out")
os.makedirs(out_dir, exist_ok=True)
with open(os.path.join(out_dir, "P1.jsonl"), "a", encoding="utf-8") as fh:
    fh.write(json.dumps(rec) + "\n")

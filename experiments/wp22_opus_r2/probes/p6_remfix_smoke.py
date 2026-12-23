"""Smoke P6 cho `wp22_remfix`: goi thang nhanh cong + dung tile phan du, khong qua Phase 2.

Phase 2 can con >= p2_sec + 36 s (trial_wallpaper.py:967), nen smoke <= 60 s khong toi duoc; hang 36.0 khong bi ha.
Lam y nhu trial tren set_000153: quick1 (3 s, 3 worker) -> TileLibrary -> best_for(rem_per=1) la quick1
-> `need_rem_tile` cu dong / remfix mo -> dung tile rk = 1 nhu `_p2_1cpu_flat_sup` (b_f = int(0.68 * 24) = 16 s,
1 worker, SEPARATION_BUILD) -> cham bang checker/checker.py + safety.margin_audit(1.0001).
Usage: python p6_remfix_smoke.py <case.json> <seed> [b_f=16]
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
P = os.environ.get("SPYRROW_PATCHED_DIR")
if P:
    sys.path.insert(0, P)
sys.path.insert(0, os.path.join(ROOT, "checker"))
sys.path.insert(0, os.path.join(ROOT, "solver"))
for sub in ("wallpaper_router", "bigjump_v3", "periodic_x", "bolt_z300", "hybrid_v1/frozen/vinh"):
    sys.path.insert(0, os.path.join(ROOT, "experiments", sub))

import checker as checker_mod  # noqa: E402  (repo checker/checker.py, read-only)
import safety  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402
import tile_v2 as tv2  # noqa: E402
from trial_wallpaper import VARIANT_PROFILES, need_rem_tile  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

sha = lambda: hashlib.sha256(open(os.path.join(ROOT, "checker", "checker.py"), "rb").read()).hexdigest()  # noqa: E731
sha0 = sha()
case, seed = sys.argv[1], int(sys.argv[2])
b_f = int(sys.argv[3]) if len(sys.argv) > 3 else 16
data = json.load(open(case, encoding="utf-8-sig"))
L, W, pieces = read_problem(data)
A = sum(p.area * p.quantity for p in pieces.values())
spy, _ = tv2.init_spyrrow()
policy = OrientationPolicy(mode="Z", tilt_deg=0.0)
cnt = lambda k: {pid: int(p.quantity) * k for pid, p in pieces.items()}  # noqa: E731
chain = tv2.ChainEngine(seam=tv2.SEAM)
lib_all = tv2.TileLibrary(chain, A, W, max_per_sets=5)

quick = tv2.build_tile_spyrrow(spy, data, pieces, cnt(1), sets=1, seconds=3, seed=seed, workers=3, policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag="quick1")
lib_all.add(quick)
k_win, best_n = 2, 28  # set_000153 GHA logs: k_win = 2, best_n = 28 entering Phase 2
rem_per = (best_n + 1) % k_win
best = lib_all.best_for(rem_per)
gate_old = need_rem_tile(rem_per, best, VARIANT_PROFILES["wp21_cleanfix"].get("rem_rebuild_quick", False))
gate_new = need_rem_tile(rem_per, best, VARIANT_PROFILES["wp22_remfix"]["rem_rebuild_quick"])
k1 = 4
rk = rem_per if gate_new else k1
res = {"case": os.path.basename(case), "seed": seed, "rem_per": rem_per, "best_tag": getattr(best, "tag", None),
       "quick_ext": round(quick.extent, 2), "gate_cleanfix": gate_old, "gate_remfix": gate_new, "rk": rk, "b_f": b_f}
tf = tv2.build_tile_spyrrow(spy, data, pieces, cnt(rk), sets=rk, seconds=b_f, seed=seed + 1, workers=1, policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag=f"p2f_d_k{rk}")
res["rem_tile_ext"] = None if tf is None else round(tf.extent, 2)
if tf is not None:
    out = tv2.combine_chain_to_contest([tf], [0.0], [0], pieces)
    prob = {**data, "L": int(tf.extent) + 2}
    v = checker_mod.check(prob, out)
    au = safety.margin_audit(prob, out, required=1.0001)
    res.update(checker_valid=bool(v.get("valid")), n=int(v.get("n", 0)), margin_ok=bool(au.get("margin_ok")), gap_lb=au.get("minimum_gap_lower_bound_mm"))
    lib_all.add(tf)
    res["best_for_after"] = getattr(lib_all.best_for(rem_per), "tag", None)
res["checker_sha_equal"] = sha0 == sha()
print("REC", json.dumps(res), flush=True)
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
with open(os.path.join(HERE, "out", "P6.jsonl"), "a", encoding="utf-8") as fh:
    fh.write(json.dumps(res) + "\n")

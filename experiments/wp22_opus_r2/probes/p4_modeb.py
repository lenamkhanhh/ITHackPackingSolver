"""Probe P4 (huong 3b): Mode B {0,180} khoa cung 0 deg tren Mini Garment v2 - p2 co vuot Flat manh khong?

Cung k bo, cung giay, 1 worker moi nhanh, chay song song (nhu Phase 1A cua wp21_cleanfix):
  flat: `tv2.build_tile_spyrrow` (k bo)       p2: `bj.build_p2_tile_spyrrow` (k bo, 180-alternating periodic)
Bao rho cua moi nhanh va so bo uoc tinh tren ban L x W (floor(rho * L * W / A)). Chi chung minh co che + do lech mat do;
khoa goc kiem doc lap bang `bs_pair_runner.check_orientation_compliance` tren tile Flat.
Usage: python p4_modeb.py <case.json> <seed> [sec=25]
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
P = os.environ.get("SPYRROW_PATCHED_DIR")
if P:
    sys.path.insert(0, P)
for sub in ("wallpaper_router", "bigjump_v3", "periodic_x", "bolt_z300", "hybrid_v1/frozen/checker", "hybrid_v1/frozen/solver", "hybrid_v1/frozen/vinh"):
    sys.path.insert(0, os.path.join(ROOT, "experiments", sub))

import bigjump_lib as bj  # noqa: E402
from bs_pair_runner import check_orientation_compliance  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402
import tile_v2 as tv2  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

case, seed = sys.argv[1], int(sys.argv[2])
sec = int(sys.argv[3]) if len(sys.argv) > 3 else 25
data = json.load(open(case, encoding="utf-8-sig"))
L, W, pieces = read_problem(data)
A = sum(p.area * p.quantity for p in pieces.values())
ub = math.floor(L * W / A + 1e-6)
spy, _ = tv2.init_spyrrow()
policy = OrientationPolicy(mode="B", tilt_deg=0.0)
k2 = bj.choose_p2_k(pieces, W, L, ub)
res = {"case": os.path.basename(case), "seed": seed, "L": L, "ub": ub, "per_set": sum(p.quantity for p in pieces.values()), "k_p2": k2, "sec": sec}
if k2 is None:
    res["note"] = "choose_p2_k=None: p2 tat (k*per_set ngoai [10,56])"
else:
    k = k2[0]
    cnt = {pid: int(p.quantity) * k for pid, p in pieces.items()}
    jobs = [
        lambda: tv2.build_tile_spyrrow(spy, data, pieces, cnt, sets=k, seconds=sec, seed=seed, workers=1, policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag="p4_flat"),
        lambda: bj.build_p2_tile_spyrrow(spy, data, pieces, cnt, sets=k, seconds=sec, seed=seed + 1, workers=1, policy=policy, tag="p4_p2"),
    ]
    tf, tp = tv2.run_parallel_jobs(jobs)
    chain = tv2.ChainEngine(seam=tv2.SEAM)
    if tf is not None:
        rf = k * A / (chain.self_pitch(tf) * W)
        res["flat_rho"] = round(rf, 4)
        res["flat_n_est"] = math.floor(rf * L * W / A)
        ori = check_orientation_compliance(data, tf.variants[0], "B", tilt_deg=0.0)
        res["flat_ori_ok"] = bool(ori.get("ok"))
    if tp is not None:
        rp = tp.sets * A / (tp.period * W)
        res["p2_rho"] = round(rp, 4)
        res["p2_n_est"] = math.floor(rp * L * W / A)
    if tf is not None and tp is not None:
        res["gap_pp"] = round(100 * (res["p2_rho"] - res["flat_rho"]), 2)
print("REC", json.dumps(res), flush=True)
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
with open(os.path.join(HERE, "out", "P4.jsonl"), "a", encoding="utf-8") as fh:
    fh.write(json.dumps(res) + "\n")

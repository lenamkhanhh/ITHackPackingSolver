"""Probe P5 (huong a, set_000153): kho Flat 1 co k (wp21_cleanfix Phase 1A: CPU0 = Flat(guess)) vs 3 co k
(wp21_flat_only Phase 1A: Flat(guess), Flat(guess+1), Flat(guess-1)) - DP noi chuoi cho N bo.

Cung giay, 3 tile xay song song 1 worker moi tile (dung nhu Phase 1A), cong them tile quick1 (1 bo) nhu trial.
In do dai DP `chain.dp_global` cho m = N-1, N, N+1. Usage: python p5_flat_k.py <case.json> <seed> [sec=25] [N=29]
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

from orientation import OrientationPolicy  # noqa: E402
import tile_v2 as tv2  # noqa: E402
from validate_layout import read_problem, validate_layout  # noqa: E402

case, seed = sys.argv[1], int(sys.argv[2])
sec = int(sys.argv[3]) if len(sys.argv) > 3 else 25
N = int(sys.argv[4]) if len(sys.argv) > 4 else 29
data = json.load(open(case, encoding="utf-8-sig"))
L, W, pieces = read_problem(data)
A = sum(p.area * p.quantity for p in pieces.values())
per_set = sum(p.quantity for p in pieces.values())
ub = math.floor(L * W / A + 1e-6)
guess = max(1, min(ub, round(tv2.ITEMS_PER_TILE / max(1, per_set))))
spy, _ = tv2.init_spyrrow()
policy = OrientationPolicy(mode="Z", tilt_deg=0.0)
cnt = lambda k: {pid: int(p.quantity) * k for pid, p in pieces.items()}  # noqa: E731
ks = [guess, min(ub, guess + 1), max(1, guess - 1)]
quick = tv2.build_tile_spyrrow(spy, data, pieces, cnt(1), sets=1, seconds=3, seed=seed, workers=3, policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag="quick1")
jobs = [(lambda k=k, i=i: tv2.build_tile_spyrrow(spy, data, pieces, cnt(k), sets=k, seconds=sec, seed=seed + 10 + i, workers=1, policy=policy, validate_fn=validate_layout, separation=tv2.SEPARATION_BUILD, tag=f"p5_k{k}")) for i, k in enumerate(ks)]
tiles = tv2.run_parallel_jobs(jobs)
chain = tv2.ChainEngine(seam=tv2.SEAM)


def dp_for(tl):
    lib = tv2.TileLibrary(chain, A, W, max_per_sets=4)
    for t in tl:
        if t is not None:
            lib.add(t)
    dp = chain.dp_global(lib.active_pool(max_total=16), ub)
    return {m: (round(dp[m][0], 1) if m in dp else None) for m in (N - 1, N, N + 1)}


res = {"case": os.path.basename(case), "seed": seed, "sec": sec, "guess": guess, "ks": ks, "N": N,
       "rho": {f"k{t.sets}": round(t.sets * A / (chain.self_pitch(t) * W), 4) for t in tiles if t is not None},
       "one_k": dp_for([quick, tiles[0]]), "three_k": dp_for([quick] + list(tiles))}
print("REC", json.dumps(res), flush=True)
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
with open(os.path.join(HERE, "out", "P5.jsonl"), "a", encoding="utf-8") as fh:
    fh.write(json.dumps(res) + "\n")

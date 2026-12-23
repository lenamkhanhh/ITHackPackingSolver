import sys, time
from common import *
import math, tile_v2
from orientation import OrientationPolicy
spy, cs = tile_v2.init_spyrrow()
print("spyrrow", spy.__file__, "squeeze", cs, flush=True)
FAMS = ["set_000153", "set_000673", "set_000836"]
res = []
outp = os.path.join(OUT, "E1.json")
for fam in FAMS:
    fid, data, L, W, pieces = load(os.path.join(ROOT, "bench", "data", "dev", fam + ".json"))
    per_set = sum(p.quantity for p in pieces.values()); sa = sum(p.area * p.quantity for p in pieces.values())
    ub = math.floor(L * W / sa + tile_v2.EPSILON); k = max(1, min(ub, round(tile_v2.ITEMS_PER_TILE / max(1, per_set))))
    counts = {pid: p.quantity * k for pid, p in pieces.items()}
    for mode in ["S", "B", "Z"]:
        pol = OrientationPolicy(mode)
        for secs in [10, 20, 40]:
            t0 = time.time()
            jobs = [(lambda sd=sd: tile_v2.build_tile_spyrrow(spy, data, pieces, counts, sets=k, seconds=secs, seed=sd, workers=1,
                     policy=pol, validate_fn=validate_layout.validate_layout, separation=tile_v2.SEPARATION_BUILD, tag="probe")) for sd in (1, 2, 3)]
            tiles = tile_v2.run_parallel_jobs(jobs)
            eng = tile_v2.ChainEngine(seam=tile_v2.SEAM)
            for sd, t in zip((1, 2, 3), tiles):
                if t is None: res.append(dict(family=fam, k=k, mode=mode, secs=secs, seed=sd, extent=None)); continue
                try: pitch = eng.self_pitch(t)
                except Exception as e: pitch = None
                res.append(dict(family=fam, k=k, mode=mode, secs=secs, seed=sd, extent=t.extent,
                                dens_extent=k * sa / (t.extent * W), dens_pitch=(k * sa / (pitch * W)) if pitch else None, pitch=pitch))
            print(fam, mode, secs, round(time.time() - t0, 1), "s", [round(r['dens_extent'], 4) if r.get('extent') else None for r in res[-3:]], flush=True)
            json.dump(res, open(outp, "w"), indent=1)

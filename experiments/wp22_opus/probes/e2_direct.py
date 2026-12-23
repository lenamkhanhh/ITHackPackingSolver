import sys, time, subprocess
from common import *
import math, tile_v2
from orientation import OrientationPolicy
spy, cs = tile_v2.init_spyrrow()
SC = os.path.join(SCRATCH, "probe_e2"); os.makedirs(SC, exist_ok=True)
FAMS = ["set_000153", "set_000673", "set_000836"]
res = []; outp = os.path.join(OUT, "E2.json")
for fam in FAMS:
    inp = os.path.join(ROOT, "bench", "data", "dev", fam + ".json")
    fid, data, L, W, pieces = load(inp)
    sa = sum(p.area * p.quantity for p in pieces.values())
    for mode in ["S", "B"]:
        env = dict(os.environ, PYTHONPATH=PATCHED, BOLT_PER_VARIANT="wp21_flat_only", BOLT_ORIENTATION_MODE=mode)
        ev = os.path.join(SC, f"{fam}_{mode}_events.jsonl"); outl = os.path.join(SC, f"{fam}_{mode}_out.json")
        if os.path.exists(ev): os.remove(ev)
        t0 = time.time()
        pr = subprocess.run([sys.executable, "-B", r"experiments\wallpaper_router\trial_wallpaper.py", inp, outl, ev, "60", "42"],
                            cwd=ROOT, env=env, capture_output=True, text=True, timeout=400)
        t_smoke = time.time() - t0
        done = None
        for line in (open(ev, encoding="utf-8") if os.path.exists(ev) else []):
            r = json.loads(line)
            if r.get("event") == "done": done = r
        rec = dict(family=fam, mode=mode, smoke_s=round(t_smoke, 1), rc=pr.returncode, L=L)
        if done: rec.update(best_n=done.get("best_n"), best_next_len=done.get("best_next_len"), done_keys={k: v for k, v in done.items() if k not in ("t",)})
        else: rec["stderr"] = pr.stderr[-500:]
        if done and done.get("best_n"):
            k = int(done["best_n"]) + 1
            pol = OrientationPolicy(mode)
            counts = {pid: p.quantity * k for pid, p in pieces.items()}
            t1 = time.time()
            tile = tile_v2.build_tile_spyrrow(spy, data, pieces, counts, sets=k, seconds=60, seed=7, workers=3, policy=pol,
                                              validate_fn=validate_layout.validate_layout, separation=tile_v2.SEPARATION_BUILD, tag="probe")
            rec.update(direct_k=k, direct_s=round(time.time() - t1, 1), direct_extent=(tile.extent if tile else None),
                       direct_density=(k * sa / (tile.extent * W) if tile else None), direct_fits_L=(bool(tile.extent <= L) if tile else None))
        res.append(rec); print(rec, flush=True)
        json.dump(res, open(outp, "w"), indent=1)


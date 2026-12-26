"""UNTESTED (never run). Step 3: real finite markers, plain strip nest of n sets against k periodic copies with flattened ends, same time.

python experiments/periodic_finals/finite.py OUT.jsonl --lengths 10,20,30 --time 60 --seeds 0,1
Periodic: half of the time for the tile, a quarter for each end. The number of sets is the same for both.
"""
import argparse, json, random, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from decide import CASES, ratio_of

# table length (m) -> (tile sets, copies)
SHAPE = {10: (4, 3), 20: (6, 4), 30: (6, 7)}


def run(job):
    case, mode, metres, kind, seed, secs, workers = job
    import plib
    from finals_core.schema import load_instance, marker_length
    inst = load_instance(str(Path(__file__).resolve().parents[2] / "finals_data" / f"{case}.json"))
    ts, k = SHAPE[metres]
    r = ratio_of(case, ts)
    rec = dict(case=case, mode=mode, metres=metres, sets=ts * k, tile_sets=ts, k=k, kind=kind, seed=seed, secs=secs)
    t0 = time.perf_counter()
    try:
        if kind == "plain":
            res = plib.E.nest_marker(inst, plib.E.NestRequest(ratio={s: c * k for s, c in r.items()}, mode=mode,
                                                             time_s=secs, seed=seed, sep_mm=plib.SEP, workers=workers))
            rec.update(eff=100 * res.efficiency, length=res.length)
        else:
            t = plib.best_cut(inst, plib.solve_tile(inst, r, mode, kind, secs // 2, seed, workers))
            raw, rk = plib.unroll(inst, t, k)
            pls, rk, info = plib.finite_marker(inst, t, k, secs - secs // 2, seed, workers)
            bad = plib.strict_errors(inst, rk, mode, pls)
            L = marker_length(pls)
            rec.update(eff=plib.efficiency(inst, rk, L), length=L, raw=plib.efficiency(inst, rk, marker_length(raw)),
                       period_eff=plib.efficiency(inst, r, t.period), info=info, valid=not bad, bad=bad[:2])
    except Exception as exc:
        rec["error"] = repr(exc)[:300]
    rec["wall"] = time.perf_counter() - t0
    return rec


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seeds", default="0,1")
    ap.add_argument("--time", type=int, default=60)
    ap.add_argument("--lengths", default="10,20,30")
    ap.add_argument("--cases", default=",".join(CASES))
    ap.add_argument("--modes", default="one_way,free_180")
    ap.add_argument("--kinds", default="plain,p1,p2")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    jobs = []
    for seed in map(int, a.seeds.split(",")):
        block = [(c, m, int(n), k, seed, a.time, a.workers) for c in a.cases.split(",") for m in a.modes.split(",")
                 for n in a.lengths.split(",") for k in a.kinds.split(",") if not (k == "p2" and m == "one_way")]
        random.Random(seed).shuffle(block)
        jobs += block
    with ProcessPoolExecutor(a.jobs, max_tasks_per_child=1) as ex, open(a.out, "a") as f:
        for fu in as_completed([ex.submit(run, j) for j in jobs]):
            r = fu.result()
            f.write(json.dumps(r) + "\n"); f.flush()
            print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)

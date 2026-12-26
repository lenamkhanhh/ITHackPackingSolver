"""Step 2: density of the period (tile area / (W x P)) against plain strip efficiency, same build, seconds, threads.

python experiments/periodic_finals/decide.py OUT.jsonl --seeds 0,1 --time 20 [--sets 6,4,3] [--cases ...] [--jobs 2]
"""
import argparse, json, random, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

RATIO = {
    "default": {6: "2,2,1,1", 4: "1,1,1,1", 3: "1,1,1,0"},
    "mid": {6: "1,2,2,1", 4: "1,1,1,1", 3: "0,1,1,1"},
}
MID = {"9968", "V3207-BLUE"}
CASES = ["9968", "228", "V3207-BLUE", "PPJ-QJM-002-100CT"]


def ratio_of(case, sets):
    v = RATIO["mid" if case in MID else "default"][sets].split(",")
    return {s: int(c) for s, c in zip(("S", "M", "L", "XL"), v) if int(c)}


def run(job):
    case, mode, sets, kind, seed, secs, workers = job
    import plib
    from finals_core.schema import load_instance, marker_length
    inst = load_instance(str(Path(__file__).resolve().parents[2] / "finals_data" / f"{case}.json"))
    r = ratio_of(case, sets)
    rec = dict(case=case, mode=mode, sets=sets, kind=kind, seed=seed, secs=secs)
    t0 = time.perf_counter()
    try:
        if kind == "plain":
            res = plib.E.nest_marker(inst, plib.E.NestRequest(ratio=r, mode=mode, time_s=secs, seed=seed,
                                                             sep_mm=plib.SEP, workers=workers))
            rec.update(eff=100 * res.efficiency, length=res.length, engine=res.engine)
        else:
            t = plib.best_cut(inst, plib.solve_tile(inst, r, mode, kind, secs, seed, workers))
            pl1, _ = plib.unroll(inst, t, 1)
            pls, r3 = plib.unroll(inst, t, 3)
            bad = plib.strict_errors(inst, r3, mode, pls)
            L3 = marker_length(pls)
            rec.update(eff=plib.efficiency(inst, r, t.period), period=t.period, span1=marker_length(pl1), len3=L3,
                       eff3=plib.efficiency(inst, r3, L3), valid=not bad, bad=bad[:2], placed=t.placed)
    except Exception as exc:
        rec["error"] = repr(exc)[:300]
    rec["wall"] = time.perf_counter() - t0
    return rec


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seeds", default="0,1")
    ap.add_argument("--time", type=int, default=20)
    ap.add_argument("--sets", default="6,4,3")
    ap.add_argument("--cases", default=",".join(CASES))
    ap.add_argument("--modes", default="one_way,free_180")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    jobs = []
    for seed in map(int, a.seeds.split(",")):
        block = [(c, m, int(s), k, seed, a.time, a.workers) for c in a.cases.split(",") for m in a.modes.split(",")
                 for s in a.sets.split(",") for k in (["plain", "p1"] + (["p2"] if m == "free_180" else []))]
        random.Random(seed).shuffle(block)   # machine noise hits all variants alike
        jobs += block
    with ProcessPoolExecutor(a.jobs, max_tasks_per_child=1) as ex, open(a.out, "a") as f:
        for fu in as_completed([ex.submit(run, j) for j in jobs]):
            r = fu.result()
            f.write(json.dumps(r) + "\n"); f.flush()
            print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items() if k != "placed"}, flush=True)

"""Orders as in the hidden tests: a given table, at most 80 plies, fabric of at most 1450 mm.

python random_limits.py OUT.jsonl oracle            both base angles, 30 s, 2 workers
python random_limits.py OUT.jsonl theta ROOT NAME   the angle choose_theta of the code in ROOT picks in 36 s, 4 workers"""
import json, os, random, sys, time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CASES = "228 232161 282626 44720 54304 9968 IN51 PPJ-QJM-002-100CT V3207-BLUE Z80252".split()


def configs(n=15, seed=2026):
    rng = random.Random(seed)
    modes = ("one_way", "bundle_one_way", "free_180")
    return [(CASES[i % 10], modes[i % 3], rng.choice((1450, 1450, 1400, 1300, 1200)), rng.randrange(2000, 8001, 250)) for i in range(n)]


def job(a):
    root, what, (case, mode, W, table), theta, name = a
    sys.path.insert(0, root)
    from finals_core.pipeline import choose_theta, solve_order
    from finals_core.schema import Limits, load_instance, rotate_instance
    inst = replace(load_instance(os.path.join(HERE, "finals_data", case + ".json")), W=float(W))
    lim, row = Limits(80, None, float(table)), dict(case=case, mode=mode, W=W, table=table)
    if what == "theta":
        t = time.perf_counter()
        return dict(row, arm=name, theta=choose_theta(inst, mode, lim, time_s=36.0, seed=5, workers=4)[0], wall=round(time.perf_counter() - t, 1))
    turned = rotate_instance(inst, theta)
    if any(p.bbox[3] - p.bbox[1] > W or p.bbox[2] - p.bbox[0] > table for s in turned.sizes() for p in turned.pieces_of(s)):
        return dict(row, arm=f"at{theta:.0f}", eta=None)
    r = solve_order(turned, mode, lim, profile="max", time_budget_s=30.0, seed=5, options={"workers": 2})
    return dict(row, arm=f"at{theta:.0f}", eta=round(r.best.efficiency_pct, 2) if r.best.valid else None, plans=len(r.plans))


if __name__ == "__main__":
    dst, what = sys.argv[1:3]
    root, name = (os.path.abspath(sys.argv[3]), sys.argv[4]) if what == "theta" else (HERE, "")
    jobs = [(root, what, c, t, name) for c in configs() for t in ((None,) if what == "theta" else (0.0, 90.0))]
    with ProcessPoolExecutor(3 if what == "theta" else 5) as ex, open(dst, "a") as fh:
        for r in ex.map(job, jobs):
            fh.write(json.dumps(r) + "\n"); fh.flush()

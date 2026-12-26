"""dirs.py ROOT OUT SEEDS NSETS CASES SECONDS : every direction class of one ratio, nested on its own."""
import itertools, json, os, random, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, sys.argv[1])
from concurrent.futures import ProcessPoolExecutor
def classes(r):
    out = []
    for v in itertools.product(*[range(c + 1) for c in r.values()]):
        m = tuple(c - k for c, k in zip(r.values(), v))
        if v <= m: out.append(dict(zip(r, v)))
    return out
def prop(inst, n):
    from finals_core.pipeline import _Run, Search
    run = _Run(inst, "bundle_one_way", None, profile="max", seed=0, custom_piece_angles=None, time_budget_s=60, progress=None, options={"workers": 2})
    return dict(Search(run, 60).proportional(n))
def job(a):
    root, case, k, seed, sec, r = a
    from finals_core import nesting
    from finals_core.optimizer import ENGINE, FIRST_SEP_MM
    from finals_core.schema import load_instance
    inst = load_instance(os.path.join(root, "finals_data", case + ".json"))
    try:
        x = nesting.nest_marker(inst, nesting.NestRequest(ratio=r, mode="bundle_one_way", time_s=sec, seed=seed, sep_mm=FIRST_SEP_MM, workers=2, bundle_k=k, spyrrow_kwargs=ENGINE))
        return dict(case=case, k=list(k.values()), r=list(r.values()), seed=seed, eta=round(100 * inst.ratio_area(r) / (x.length * inst.W), 4))
    except Exception as e:
        return dict(case=case, k=list(k.values()), r=list(r.values()), seed=seed, eta=None, why=repr(e)[:200])
if __name__ == "__main__":
    root, dst, seeds, n, cases, sec = sys.argv[1:7]
    from finals_core.schema import load_instance
    jobs = []
    for c in cases.split(","):
        r = prop(load_instance(os.path.join(root, "finals_data", c + ".json")), int(n))
        jobs += [(root, c, k, int(s), float(sec), r) for k in classes(r) for s in seeds.split(",")]
    random.Random(1).shuffle(jobs); print(len(jobs), "nests")
    with ProcessPoolExecutor(5) as ex, open(dst, "a") as fh:
        for x in ex.map(job, jobs): fh.write(json.dumps(x) + "\n"); fh.flush()

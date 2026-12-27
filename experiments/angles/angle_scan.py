"""angles.py ROOT OUT.jsonl SECONDS SEEDS CASES MODES ANGLES|- : one marker of 4 sets at many base angles."""
import json, os, random, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, sys.argv[1])
from concurrent.futures import ProcessPoolExecutor
def job(a):
    root, case, mode, ang, seed, sec = a
    from finals_core.pipeline import _Run, Search
    from finals_core.schema import load_instance, rotate_instance
    base = load_instance(os.path.join(root, "finals_data", case + ".json"))
    inst = rotate_instance(base, ang)
    out = dict(case=case, mode=mode, angle=ang, seed=seed, eta=None)
    if any(p.bbox[3] - p.bbox[1] > inst.W for s in inst.sizes() for p in inst.pieces_of(s)):
        return dict(out, why="too tall")
    try:
        run = _Run(inst, mode, None, profile="max", seed=seed, custom_piece_angles=None, time_budget_s=sec + 20, progress=None, options={"workers": 2})
        s = Search(run, sec)
        key = s.proportional(4)
        t = time.perf_counter()
        r = s.nest(inst, key, sec, seed)
        ok, why, _ = run.check_marker(dict(key), r.placements)
        return dict(out, eta=round(100 * inst.ratio_area(dict(key)) / (r.length * inst.W), 4) if ok else None, ok=ok, why=str(why)[:200], key=str(key), length=r.length, wall=round(time.perf_counter() - t, 1))
    except Exception as e:
        return dict(out, why=repr(e)[:300])
if __name__ == "__main__":
    root, dst, sec, seeds, cases, modes, angles = sys.argv[1:8]
    jobs = [(root, c, m, float(a), int(s), float(sec)) for s in seeds.split(",") for c in cases.split(",") for m in modes.split(",") for a in angles.split(",")]
    random.Random(1).shuffle(jobs)
    with ProcessPoolExecutor(4) as ex, open(dst, "a", encoding="utf-8") as fh:
        for r in ex.map(job, jobs):
            fh.write(json.dumps(r) + "\n"); fh.flush()

"""Whole orders, 240 s, 4 workers: the two lists of set directions, both arms of a pair at the same time.

python experiments/directions/orders.py OUT.jsonl MODE SEEDS CASES     (pairs already in OUT are skipped)"""
import json, os, subprocess, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)


def one(case, mode, seed, arm):
    from finals_core import optimizer
    from finals_core.checker import check_solution
    from finals_core.pipeline import solve_order
    from finals_core.schema import load_instance
    optimizer.BALANCED_SPLITS = arm == "balanced"
    inst = load_instance(os.path.join(ROOT, "finals_data", case + ".json"))
    t = time.perf_counter()
    res = solve_order(inst, mode, profile="max", time_budget_s=240.0, seed=seed, options={"workers": 4})
    wall = time.perf_counter() - t
    b = res.best
    rep = res.engine if isinstance(getattr(res, "engine", None), dict) else {}
    print(json.dumps(dict(case=case, mode=mode, seed=seed, arm=arm, eta=round(b.efficiency_pct, 4), fabric_mm=round(b.fabric_mm, 2),
                          area=inst.order_area, W=inst.W, ok=check_solution(inst, b.solution.to_output_json(), mode).ok,
                          wall=round(wall, 1), nests=rep.get("n_nests"), errors=len(rep.get("errors", [])),
                          markers=[[m.ratio, round(m.length, 1), m.plies] for m in b.solution.markers])))


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        one(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5])
        raise SystemExit
    dst, mode, seeds, cases = sys.argv[1:5]
    done = {(r["case"], r["mode"], r["seed"]) for r in map(json.loads, open(dst))} if os.path.exists(dst) else set()
    for seed in map(int, seeds.split(",")):
        for case in cases.split(","):
            if (case, mode, seed) in done:
                continue
            ps = [subprocess.Popen([sys.executable, __file__, "--one", case, mode, str(seed), a], stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True) for a in ("plain", "balanced")]
            outs = [p.communicate() for p in ps]
            for o, e in outs:
                line = o.strip().splitlines()[-1] if o.strip() else json.dumps(dict(case=case, mode=mode, seed=seed, error=e[-600:]))
                with open(dst, "a") as fh:
                    fh.write(line + "\n")
                print(line[:170], flush=True)

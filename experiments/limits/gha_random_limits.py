"""python run.py INDEX old|new : orders like the hidden tests (table given, at most 80 plies, fabric at most 1450 mm)."""
import json, os, random, subprocess, sys
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
CASES = "228 232161 282626 44720 54304 9968 IN51 PPJ-QJM-002-100CT V3207-BLUE Z80252".split()
MODES = ("one_way", "bundle_one_way", "free_180")


def configs(n=20, seed=4):
    rng = random.Random(seed)
    return [(CASES[i % 10], MODES[(i + i // 10) % 3], rng.choice((1450, 1450, 1450, 1400, 1300, 1200)), rng.randrange(2500, 8001, 250)) for i in range(n)]


def one(version, i, seconds, seed):
    sys.path.insert(0, os.path.join(HERE, version))
    import time
    from dataclasses import replace
    from finals_core import optimizer
    from finals_core.checker import check_solution
    from finals_core.nesting import engine_info
    from finals_core.pipeline import choose_theta, solve_order
    from finals_core.schema import Limits, load_instance, rotate_instance
    case, mode, W, table = configs()[i]
    pools, plans = [], optimizer.Search.plans
    optimizer.Search.plans = lambda self: (pools.append((self.measured(), self.columns, self.run.eff)), plans(self))[1]
    lim = Limits(80, None, float(table))
    inst = replace(load_instance(os.path.join(HERE, "finals_data", case + ".json")), W=float(W))
    t = time.perf_counter()
    theta, start = choose_theta(inst, mode, lim, time_s=36.0, seed=seed, workers=4)
    inst = rotate_instance(inst, theta)
    r = solve_order(inst, mode, lim, profile="max", time_budget_s=seconds - (time.perf_counter() - t), seed=seed, options={"workers": 4}, start=start)
    wall = time.perf_counter() - t
    b = r.best
    show = lambda p: dict(name=p.strategy, eta=round(p.efficiency_pct, 3), markers=len(p.solution.markers), plies=sum(m.plies for m in p.solution.markers),
                          tables=sum(len(m.spreads) for m in p.solution.markers), ok=check_solution(inst, p.solution.to_output_json(), mode, lim).ok)
    print(json.dumps(dict(i=i, case=case, mode=mode, W=W, table=table, version=version, seconds=seconds, seed=seed, theta=theta, eta=round(b.efficiency_pct, 4),
                          area=inst.order_area, valid=b.valid, wall=round(wall, 1), native=bool(engine_info().get("native")), nests=r.engine.get("n_nests"), errors=r.engine.get("errors", [])[:3],
                          top=round(max(100 * inst.ratio_area(m.ratio) / (m.length * W) for m in b.solution.markers), 3), pool=len(pools[-1][0]) if pools else None,
                          plans=[show(p) for p in r.plans], markers=[(dict(m.ratio), round(m.length, 1), m.spreads) for m in b.solution.markers])))


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        one(sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5]))
        raise SystemExit
    i, what = int(sys.argv[1]), sys.argv[2]
    short = float(os.environ.get("SHORT", "240"))
    runs = [(what, short, 11)]
    os.makedirs("out", exist_ok=True)
    for v, s, seed in runs:
        p = subprocess.run([sys.executable, __file__, "--one", v, str(i), str(s), str(seed)], capture_output=True, text=True)
        line = p.stdout.strip().splitlines()[-1] if p.returncode == 0 and p.stdout.strip() else json.dumps(dict(i=i, version=v, error=p.stderr[-800:]))
        print(line, flush=True)
        with open(f"out/{what}-{i}.jsonl", "a") as fh:
            fh.write(line + "\n")

"""How much fabric fewer markers cost, on the layouts one 240 s run has found (4 workers, 80 plies, W <= 1450, fixed table).

python tradeoff.py OUT.jsonl [SECONDS] [RUN,RUN,...]   (more than 240 s only to see how far away the ceiling is)"""
import json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, HERE)
RUNS = [("9968", "one_way", 1450, 6000), ("228", "bundle_one_way", 1450, 5000), ("V3207-BLUE", "free_180", 1400, 4000),
        ("44720", "free_180", 1300, 5000), ("PPJ-QJM-002-100CT", "one_way", 1450, 4000), ("Z80252", "bundle_one_way", 1200, 3000),
        ("IN51", "free_180", 1450, 8000), ("54304", "bundle_one_way", 1350, 3500), ("232161", "one_way", 1450, 3000)]


def job(run):
    from finals_core import optimizer
    from finals_core.cop.milp_planner import solve_cop_milp
    from finals_core.pipeline import choose_theta, solve_order
    from finals_core.schema import Limits, load_instance, rotate_instance
    (case, mode, W, table), seconds = run
    pools = []
    plans = optimizer.Search.plans
    optimizer.Search.plans = lambda self: (pools.append((self.measured(), self.columns, self.run.eff)), plans(self))[1]
    lim = Limits(80, None, float(table))
    inst = replace(load_instance(os.path.join(HERE, "finals_data", case + ".json")), W=float(W))
    theta, start = choose_theta(inst, mode, lim, time_s=36.0, seed=7, workers=4)
    inst = rotate_instance(inst, theta)
    r = solve_order(inst, mode, lim, profile="max", time_budget_s=seconds - 36.0, seed=7, options={"workers": 4}, start=start)
    have, columns, eff = pools[-1]
    cols = [replace(columns[k], real_len=v) for k, v in have.items() if k in columns]
    sheet = []
    for most in range(1, 9):
        p = solve_cop_milp(inst, cols, eff, marker_cost_mm=0.0, max_markers=most, time_limit_s=10.0, mip_rel_gap=1e-5, prune=400)
        if p and p.feasible and len(p.markers) <= most:
            sheet.append((most, round(100 * p.est_eff, 3), sum(m.plies for m in p.markers), sum(len(m.spreads) for m in p.markers)))
    best = r.best.solution.markers
    free = optimizer.least_fabric(inst, cols, eff, seconds=10.0, gap=1e-6, name="x")
    return dict(case=case, mode=mode, W=W, table=table, seconds=seconds, theta=theta, valid=r.best.valid, eta=round(r.best.efficiency_pct, 3), pool=len(cols),
                before_finish=round(100 * free.est_eff, 3), sheet=sheet, top_marker=round(max(100 * inst.ratio_area(m.ratio) / (m.length * W) for m in best), 2),
                markers=[(dict(m.ratio), round(m.length), m.plies, len(m.spreads)) for m in best],
                plans=[(p.strategy, round(p.efficiency_pct, 2), len(p.solution.markers), sum(m.plies for m in p.solution.markers), sum(len(m.spreads) for m in p.solution.markers)) for p in r.plans])


if __name__ == "__main__":
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 240.0
    runs = [RUNS[int(i)] for i in sys.argv[3].split(",")] if len(sys.argv) > 3 else RUNS
    with ProcessPoolExecutor(3) as ex, open(sys.argv[1], "a") as fh:
        for r in ex.map(job, [(x, seconds) for x in runs]):
            fh.write(json.dumps(r) + "\n"); fh.flush()
            print(json.dumps(r), flush=True)

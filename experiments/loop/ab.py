"""ab.py CASE MODE SEED ARM,ARM.. [SECONDS] : whole orders on one machine, one arm after the other.
An arm is NAME or attr=value+attr=value set on finals_core.optimizer ("plain" = defaults)."""
import json, os, subprocess, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
def one(case, mode, seed, arm, sec):
    name, v = arm, "tip"
    if "@" in arm: arm, v = arm.split("@")
    sys.path.insert(0, "v_" + v)
    from finals_core import optimizer
    from finals_core.checker import check_solution
    from finals_core.pipeline import solve_order
    from finals_core.schema import load_instance
    for kv in ([] if arm == "plain" else arm.split("+")):
        k, v = kv.split("=")
        assert hasattr(optimizer, k), k
        setattr(optimizer, k, json.loads(v))
    inst = load_instance(f"finals_data/{case}.json"); t = time.perf_counter()
    res = solve_order(inst, mode, profile="max", time_budget_s=sec, seed=seed, options={"workers": 4})
    wall = time.perf_counter() - t; b = res.best; e = res.engine if isinstance(res.engine, dict) else {}
    out = b.solution.to_output_json()
    row = dict(case=case, mode=mode, seed=seed, arm=name, eta=round(b.efficiency_pct, 4), fabric_mm=round(b.fabric_mm, 2), area=inst.order_area, W=inst.W,
               ok=check_solution(inst, out, mode).ok, wall=round(wall, 1), nests=e.get("n_nests"), errors=e.get("errors", [])[:5], layouts=e.get("layouts"), trace=e.get("trace"),
               markers=[[m.ratio, round(m.length, 1), m.plies, round(100 * inst.ratio_area(m.ratio) / (m.length * inst.W), 3)] for m in b.solution.markers])
    os.makedirs("out", exist_ok=True)
    json.dump(out, open(f"out/{case}__{mode}__{seed}__{arm.replace('=', '_').replace(chr(34), '')}.sol.json", "w"))
    open(f"out/{case}__{mode}__{seed}.jsonl", "a").write(json.dumps(row) + "\n")
    print({k: v for k, v in row.items() if k not in ("layouts", "trace")}, flush=True)
if __name__ == "__main__":
    if sys.argv[1] == "--one": one(sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5], float(sys.argv[6])); raise SystemExit
    case, mode, seed, arms = sys.argv[1:5]; sec = sys.argv[5] if len(sys.argv) > 5 else "240"
    arms = arms.split(",")
    k = int(seed) % len(arms)
    for a in arms[k:] + arms[:k]:
        subprocess.run([sys.executable, __file__, "--one", case, mode, seed, a, sec])

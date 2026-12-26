"""Compare spyrrow builds through finals_core (run from the root of the main branch checkout).

throughput: bench_engine.py tp  <case> <mode> <out.json> name=dir ...
quality:    bench_engine.py q   <case> <mode> <ratio> <seeds> <seconds> <out.json> name=dir ...
All arms of one seed run side by side (2 at a time), each in its own process.
"""
import json, os, subprocess, sys, threading, time
sys.path.insert(0, os.getcwd())
ENGINE = {"poly_simpl_tolerance": 1e-4}     # what finals_core/optimizer.py passes


def ratio(text):
    return {t.split(":")[0]: int(t.split(":")[1]) for t in text.split(",")}


def child(kind, case, mode, rat, seed, seconds, workers, extra):
    from finals_core.nesting import spyrrow_engine as E
    from finals_core.schema import load_instance
    inst = load_instance(f"finals_data/{case}.json")
    row = {"case": case, "mode": mode, "ratio": rat, "seed": seed, "workers": workers}
    if kind == "q":
        r = E.nest_marker(inst, E.NestRequest(ratio(rat), mode, seconds, seed=seed, workers=workers, spyrrow_kwargs={**ENGINE, **extra}))
        row.update(eff=100 * r.efficiency, engine_s=r.meta["spyrrow_s"], attempts=r.meta["attempts"], module=r.meta["engine_info"]["module"])
        if seconds < 10:   # warm start, as the solver does it: continue the engine's own result
            try:
                c = E.nest_marker(inst, E.NestRequest(ratio(rat), mode, 2, seed=seed, workers=workers, continue_from=r, spyrrow_kwargs=ENGINE))
                row.update(warm_eff=100 * c.efficiency, warm_attempts=c.meta["attempts"])
            except E.NestError as exc:
                row["warm_error"] = str(exc)[:300]
    else:
        sp = E._load_spyrrow()
        items = [sp.Item(s.item_id, [tuple(v) for v in inst.piece(s.size, s.piece_id).vertices], s.demand, [float(a) for a in s.angles])
                 for s in E.build_specs(inst, ratio(rat), mode)]
        q, ev, stop = sp.ProgressQueue(detailed=True, max_events=1000000), [], threading.Event()
        cfg = sp.StripPackingConfig(min_items_separation=0.01, total_computation_time=int(seconds), num_workers=workers, seed=seed, early_termination=False, **ENGINE)
        sol = sp.StripPackingInstance("tp", float(inst.W), items).solve(cfg, q)
        ev = [e for e in q.drain_events() if isinstance(e, sp.SeparationResultEvent)]
        n, t = sum(e.total_evals for e in ev), sum(e.elapsed_seconds for e in ev)
        row.update(evals=n, sep_s=t, evals_per_s=n / t, dropped=q.dropped_events, density=100 * sol.density)
    print(json.dumps(row))


def spawn(arm, *a, extra=None):
    env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "PYTHONUTF8": "1", "FINALS_SPYRROW_DIR": arm[1]}
    return subprocess.Popen([sys.executable, os.path.abspath(__file__), "child", *map(str, a), json.dumps(extra or {})], env=env, stdout=subprocess.PIPE, text=True)


def collect(arm, p, rows, out):
    o, _ = p.communicate()
    if p.returncode or not o.strip():
        rows.append({"arm": arm[0], "failed": p.returncode})
    else:
        rows.append({"arm": arm[0], **json.loads(o.strip().splitlines()[-1])})
    print(json.dumps(rows[-1]), flush=True)
    json.dump(rows, open(out, "w"))


def main(v):
    if v[0] == "child":
        return child(v[1], v[2], v[3], v[4], int(v[5]), float(v[6]), int(v[7]), json.loads(v[8]))
    rows = []
    if v[0] == "tp":
        case, mode, out, arms = v[1], v[2], v[3], [a.split("=", 1) for a in v[4:]]
        for workers in (1, 2):
            for seed in range(3):
                for arm in (arms if seed % 2 else arms[::-1]):   # alone on the machine, order alternates
                    collect(arm, spawn(arm, "tp", case, mode, "S:1,M:1,L:1,XL:1", seed, 5, workers), rows, out)
    elif v[0] == "w":       # same 4 CPUs and same wall time: 4 x 1, 2 x 2, 1 x 3 or 1 x 4 workers
        case, mode, rat, seeds, seconds, out, arm = *v[1:7], v[7].split("=", 1)
        for seed in range(int(seeds)):
            for name, n, w in (("w1", 4, 1), ("w2", 2, 2), ("w3", 1, 3), ("w4", 1, 4)):
                run = [spawn(arm, "q", case, mode, rat, 10 * seed + i, seconds, w) for i in range(n)]
                for p in run:
                    collect((name, 0), p, rows, out)
    elif v[0] == "p":       # one engine, one changed setting per arm
        case, mode, rat, seeds, seconds, out, arm = *v[1:7], v[7].split("=", 1)
        arms = [("base", {}), ("simpl1e-3", {"poly_simpl_tolerance": 1e-3}), ("simpl3e-4", {"poly_simpl_tolerance": 3e-4}),
                ("cont25", {"n_container_samples": 25}), ("cont100", {"n_container_samples": 100}),
                ("foc12", {"n_focussed_samples": 12}), ("foc50", {"n_focussed_samples": 50}), ("base_again", {})]
        for seed in range(int(seeds)):
            k = seed % len(arms)
            order = arms[k:] + arms[:k]         # neighbours stay the same, the position in time rotates
            for i in range(0, len(order), 2):
                run = [(a, spawn(arm, "q", case, mode, rat, seed, seconds, 2, extra=a[1])) for a in order[i:i + 2]]
                for a, p in run:
                    collect(a, p, rows, out)
    else:
        case, mode, rat, seeds, seconds, out, arms = *v[1:7], [a.split("=", 1) for a in v[7:]]
        for seed in range(int(seeds)):
            for i in range(0, len(arms), 2):
                run = [(a, spawn(a, "q", case, mode, rat, seed, seconds, 2)) for a in arms[i:i + 2]]
                for a, p in run:
                    collect(a, p, rows, out)
    return int(any("failed" in r for r in rows))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

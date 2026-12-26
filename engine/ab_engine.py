"""Small engine checks through finals_core (run from the repository root, pinned to CPUs 8-11 by the caller).

  ab_engine.py det  <case> <mode> <ratio> <seed> <max_evals> name=dir ...     same seed + max_evaluations -> same layout?
  ab_engine.py tp   <case> <mode> <seconds> <seeds> <out.json> name=dir ...    evaluations per second (sparrow's own counter)
  ab_engine.py ab   <case> <mode> <ratio> <seconds> <seeds> <out.json> name=dir ...   equal wall time, paired by seed;
                    every layout goes through finals_core nest_marker (strict checker), 2 workers
Arms run one at a time (each in its own process) so that wall-time budgets are not disturbed.
"""
import json, os, subprocess, sys, threading, time
sys.path.insert(0, os.getcwd())
ENGINE = {"poly_simpl_tolerance": 1e-4}


def ratio(text):
    return {t.split(":")[0]: int(t.split(":")[1]) for t in text.split(",")}


def child(kind, case, mode, rat, seed, seconds, extra):
    from finals_core.nesting import spyrrow_engine as E
    from finals_core.schema import load_instance
    inst = load_instance(f"finals_data/{case}.json")
    row = {"case": case, "mode": mode, "ratio": rat, "seed": seed}
    if kind in ("det", "ab"):
        kw = {**ENGINE, **extra}
        r = E.nest_marker(inst, E.NestRequest(ratio(rat), mode, seconds, seed=seed, workers=2, spyrrow_kwargs=kw))
        sol = r.meta["solution"]
        row.update(eff=100 * r.efficiency, length=r.length, width=float(sol.width), engine_s=r.meta["spyrrow_s"],
                   attempts=r.meta["attempts"], module=r.meta["engine_info"]["module"],
                   sig=sum(round(p.translation[0] * 7 + p.translation[1] * 13, 2) for p in sol.placed_items))
    else:
        sp = E._load_spyrrow()
        items = [sp.Item(s.item_id, [tuple(v) for v in inst.piece(s.size, s.piece_id).vertices], s.demand, [float(a) for a in s.angles])
                 for s in E.build_specs(inst, ratio(rat), mode)]
        q = sp.ProgressQueue(detailed=True, max_events=1000000)
        cfg = sp.StripPackingConfig(min_items_separation=0.01, total_computation_time=int(seconds), num_workers=2, seed=seed,
                                    early_termination=False, **ENGINE)
        sol = sp.StripPackingInstance("tp", float(inst.W), items).solve(cfg, q)
        ev = [e for e in q.drain_events() if isinstance(e, sp.SeparationResultEvent)]
        n, t = sum(e.total_evals for e in ev), sum(e.elapsed_seconds for e in ev)
        row.update(evals=n, sep_s=t, evals_per_s=n / t, density=100 * sol.density, module=sp.__file__)
    print(json.dumps(row))


def spawn(arm, *a, extra=None):
    folder, *more = arm[1].split("|")            # "dir|VAR=value|VAR2=value": extra environment of this arm
    env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "PYTHONUTF8": "1",
           "FINALS_SPYRROW_DIR": folder, **dict(m.split("=", 1) for m in more)}
    p = subprocess.run([sys.executable, os.path.abspath(__file__), "child", *map(str, a), json.dumps(extra or {})],
                       env=env, capture_output=True, text=True)
    if p.returncode or not p.stdout.strip():
        return {"arm": arm[0], "failed": p.returncode, "err": p.stderr[-400:]}
    return {"arm": arm[0], **json.loads(p.stdout.strip().splitlines()[-1])}


def main(v):
    if v[0] == "child":
        return child(v[1], v[2], v[3], v[4], int(v[5]), float(v[6]), json.loads(v[7]))
    rows = []
    if v[0] == "det":
        case, mode, rat, seed, mev, arms = v[1], v[2], v[3], int(v[4]), int(v[5]), [a.split("=", 1) for a in v[6:]]
        for arm in arms * 2:
            rows.append(spawn(arm, "det", case, mode, rat, seed, 60, extra={"max_evaluations": mev}))
            print(json.dumps(rows[-1]), flush=True)
    elif v[0] == "tp":
        case, mode, sec, seeds, out, arms = v[1], v[2], v[3], int(v[4]), v[5], [a.split("=", 1) for a in v[6:]]
        for seed in range(seeds):
            for arm in (arms if seed % 2 else arms[::-1]):
                rows.append(spawn(arm, "tp", case, mode, "S:1,M:1,L:1,XL:1", seed, sec))
                print(json.dumps(rows[-1]), flush=True)
                json.dump(rows, open(out, "w"))
    else:
        case, mode, rat, sec, seeds, out, arms = v[1], v[2], v[3], v[4], int(v[5]), v[6], [a.split("=", 1) for a in v[7:]]
        for seed in range(int(os.environ.get("AB_SEED0", "0")), int(os.environ.get("AB_SEED0", "0")) + seeds):
            for arm in (arms if seed % 2 == 0 else arms[::-1]):
                rows.append(spawn(arm, "ab", case, mode, rat, seed, sec))
                print(json.dumps(rows[-1]), flush=True)
                json.dump(rows, open(out, "w"))
    json.dump(rows, open(v[-1] if False else os.devnull, "w"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

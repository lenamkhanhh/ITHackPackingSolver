"""oneway.py SHARD N SECONDS_SCALE SEED0 [ratios] : best one_way marker of each ratio of 9968, legs first.

legs alone, 6 seeds -> the two shortest -> small pieces into the holes -> engine on everything -> exact LP + engine"""
import itertools, json, os, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from finals_core import nesting
from finals_core.nesting.fallback import check_one_marker
from finals_core.nesting.finisher import finish_marker
from finals_core.nesting.lns import START_SEP_MM, _fill, split_big
from finals_core.optimizer import ENGINE, FIRST_SEP_MM
from finals_core.schema import Marker, load_instance
NL, NF = int(os.environ.get("NL", 6)), int(os.environ.get("NF", 2))
S = ["S", "M", "L", "XL"]
INST = load_instance("finals_data/9968.json")
def eta(r, L): return round(100 * INST.ratio_area(r) / (L * INST.W), 3)
def legs(a):
    r, seed, sec = a
    big = split_big(INST, r)
    only = replace(INST, pieces=tuple(p for p in INST.pieces if (p.size, p.id) in big))
    try: return nesting.nest_marker(only, nesting.NestRequest(ratio=r, mode="one_way", time_s=sec, seed=seed, sep_mm=FIRST_SEP_MM, workers=2, spyrrow_kwargs=ENGINE))
    except Exception as e: return repr(e)[:200]
def full(a):
    r, sk, seed, sec = a
    try:
        req = nesting.NestRequest(ratio=r, mode="one_way", time_s=sec, seed=seed, sep_mm=FIRST_SEP_MM, workers=2)
        start = _fill(INST, req, r, split_big(INST, r), sk.placements, time.perf_counter() + 20)
        return nesting.nest_marker(INST, replace(req, sep_mm=START_SEP_MM, warm_start=start, spyrrow_kwargs={**ENGINE, "poly_simpl_tolerance": None}))
    except Exception as e: return repr(e)[:200]
if __name__ == "__main__":
    shard, n, f, seed0 = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
    if len(sys.argv) > 5: ks = [tuple(map(int, k)) for k in sys.argv[5].split(",")]
    else: ks = [k for m in range(6, 0, -1) for k in itertools.product(range(m + 1), repeat=4) if sum(k) == m]
    os.makedirs("out", exist_ok=True)
    with ThreadPoolExecutor(2) as ex:
        for k in ks[shard::n] * int(os.environ.get("REP", 1)):
            seed0 += 1000
            r = {s: c for s, c in zip(S, k) if c}; t = time.time()
            a = list(ex.map(legs, [(r, seed0 + i, 20 * f) for i in range(NL)]))
            errs = [x for x in a if isinstance(x, str)]
            a = sorted((x for x in a if not isinstance(x, str)), key=lambda x: x.length)
            b = list(ex.map(full, [(r, x, seed0 + 50 + i, 45 * f) for i, x in enumerate(a[:NF])]))
            errs += [x for x in b if isinstance(x, str)]
            b = sorted((x for x in b if not isinstance(x, str)), key=lambda x: x.length)
            row = dict(k=k, seed0=seed0, legs=[round(x.length, 2) for x in a], eta_free=eta(r, a[0].length) if a else None, errors=errs)
            if b:
                m = min((finish_marker(INST, Marker(1, r, [1], [replace(p, marker_id=1) for p in x.placements]), "one_way", time_s=max(4, 25 * f), workers=4, seed=seed0) for x in b[:2]), key=lambda m: m.length)
                ok = check_one_marker(INST, r, m.placements, "one_way", None, marker_id=1, spreads=[1]).ok
                row.update(warm=[x.meta.get("warm_start") for x in b], full=[round(x.length, 2) for x in b], L=m.length, eta=eta(r, m.length), ok=ok,
                           pl=[[p.set_id, p.size, p.piece_id, p.angle, p.tx, p.ty] for p in m.placements])
            row["wall"] = round(time.time() - t, 1)
            with open(f"out/{shard}.jsonl", "a") as fh: fh.write(json.dumps(row) + "\n")
            print({x: y for x, y in row.items() if x != "pl"}, flush=True)

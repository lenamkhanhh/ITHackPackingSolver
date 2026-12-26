"""finish_marker with and without the jumps, paired: python experiments/refill/pairs.py BEST.json OUT.jsonl BASE_DIR CASES

Both arms start from the same marker, already finished for 10 s, and get the same wall time (15 s, 4 workers) and seed."""
import json, os, sys, time
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from concurrent.futures import ProcessPoolExecutor


def job(a):
    case, mode, path = a
    from finals_core.nesting import finisher
    from finals_core.nesting.fallback import check_one_marker
    from finals_core.schema import Solution, load_instance, marker_length, read_json, rotate_instance
    base = load_instance(os.path.join(ROOT, "finals_data", case + ".json"))
    for theta in (0.0, 90.0):
        inst = rotate_instance(base, theta)
        try:
            m = max(Solution.from_output_json(inst, read_json(path)).markers, key=lambda k: k.plies * k.length)
            break
        except Exception as e:
            why = repr(e)[:200]
    else:
        return [dict(case=case, mode=mode, error=why)]
    start, out = finisher.finish_marker(inst, m, mode, time_s=10, workers=4, seed=0), []
    for seed in (1, 2):
        row = dict(case=case, mode=mode, seed=seed, theta=theta, start_mm=round(marker_length(start.placements), 3))
        for on in ((False, True) if seed % 2 else (True, False)):
            finisher.REFILL = on
            t = time.perf_counter()
            r = finisher.finish_marker(inst, start, mode, time_s=15, workers=4, seed=seed * 100)
            q = finisher.finish_marker.last
            row["refill" if on else "plain"] = dict(mm=round(marker_length(r.placements), 3), wall=round(time.perf_counter() - t, 1), jumps=q.get("jumps"), error=q.get("error"),
                ok=check_one_marker(inst, r.ratio, r.placements, mode, None, marker_id=r.marker_id, spreads=r.spreads).ok)
        out.append(row)
    return out


if __name__ == "__main__":
    best, dst, base, cases = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], sys.argv[4].split(",")
    jobs = [(c, m, os.path.join(base, best[f"{c}|{m}"])) for c in cases for m in ("one_way", "bundle_one_way", "free_180")]
    with ProcessPoolExecutor(2) as ex, open(dst, "a") as fh:
        for rows in ex.map(job, jobs):
            for r in rows:
                fh.write(json.dumps(r) + "\n")
                print(json.dumps(r), flush=True)

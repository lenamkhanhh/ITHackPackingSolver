"""Read only the four frozen, nonlocked phase tables. No solver imports."""

import json
import subprocess
from pathlib import Path
from statistics import mean

I1 = "40777b41d819c33b1502d0a2eb82d204cafbece0"
OLD = "db30f6ca6999c6889b99a17d9919d468ebb032e1"


def load(rev, table, count):
    raw = subprocess.check_output(
        ["git", "show", rev + ":results/" + table + "_ROWS.jsonl"]
    )
    rows = []
    for r in map(json.loads, raw.splitlines()):
        if r["method"] != ("parity_i1" if rev == I1 else "parity"):
            continue
        assert r["accepted"]
        e = r["c3_initial_excess"]
        n = r["n"]
        branch = "r2" if r["c1_extended"] else "C3" if r["c3_ran"] else "other"
        if e is None or r["source_stage"] == "baseline":
            first = n
        elif rev == OLD:
            info = r["c2_info"]
            first = max(info[k]["n"] for k in ("r1", "r1_plus1") if k in info)
        elif branch == "C3":
            first = r["c3_events"][0]["target"] - 1
        else:
            # r2 target was recorded after re-composition, not at entry.
            first = None
        assert first is None or first <= n
        wall = r["wall_seconds"]
        cut = wall - r["timings"]["c3_s"]
        assert cut >= 0
        rows.append(
            {
                "table": table,
                "case": r["case_id"],
                "seed": r["seed"],
                "branch": branch,
                "excess": e,
                "first": first,
                "n": n,
                "gain": n - first if first is not None else None,
                "wall": wall,
                "cut": round(cut, 4),
            }
        )
    assert len(rows) == len({(x["case"], x["seed"]) for x in rows}) == count
    return rows


def summarize(rows):
    bins = []
    for a, b in [(-1, 0.005), (0.005, 0.01), (0.01, 0.02), (0.02, float("inf"))]:
        z = [x for x in rows if x["excess"] is not None and a < x["excess"] <= b]
        bins.append(
            [
                len(z),
                sum(bool(x["gain"]) for x in z),
                sum(x["gain"] or 0 for x in z),
                sum(x["gain"] is None for x in z),
            ]
        )
    thresholds = []
    for t in [0.005, 0.01, 0.015, 0.02]:
        stop = [x for x in rows if x["excess"] is not None and x["excess"] > t]
        times = [x["cut"] if x in stop else x["wall"] for x in rows]
        thresholds.append(
            [
                100 * t,
                len(stop),
                sum(x["gain"] or 0 for x in stop),
                sum(x["gain"] is None for x in stop),
                round(mean(times), 3),
                sum(w < 65 for w in times),
                round(
                    mean(
                        x["cut"] if x in stop and x["branch"] == "C3" else x["wall"]
                        for x in rows
                    ),
                    3,
                ),
            ]
        )
    return {
        "count": len(rows),
        "original": round(mean(r["wall"] for r in rows), 3),
        "bins": bins,
        "thresholds": thresholds,
    }


if __name__ == "__main__":
    groups = {
        p: load(rev, p, n)
        for rev, p, n in [
            (I1, "i1/REF33x3", 99),
            (I1, "i1/DEV40", 40),
            (OLD, "parity/REF33", 33),
            (OLD, "parity/DEV40", 40),
        ]
    }
    allrows = sum(groups.values(), [])
    groups["I1"] = allrows[:139]
    groups["parity"] = allrows[139:]
    out = {k: summarize(v) for k, v in groups.items()}
    print(json.dumps(out, indent=None))
    Path("results/early_exit/sample.json").write_text(
        json.dumps({"summary": out, "rows": allrows}, indent=2) + "\n", newline="\n"
    )

"""Summarize only the complete, uniform run. Input: root of gh artifact downloads."""

import json
import subprocess as sp
import sys
from collections import Counter
from pathlib import Path

import numpy as np

rev = "db30f6ca6999c6889b99a17d9919d468ebb032e1"


def old(table):
    return list(
        map(
            json.loads,
            sp.check_output(
                ["git", "show", rev + ":results/" + table + "_ROWS.jsonl"]
            ).splitlines(),
        )
    )


def paired(delta):
    d = np.array(delta)
    samples = np.random.default_rng(0).choice(d, (10000, len(d))).mean(axis=1)
    return np.round([d.mean(), *np.quantile(samples, [0.025, 0.975])], 4).tolist()


def summarize(rows):
    t1 = {r["case"]: r for r in old("t1/T1") if r["variant"] == "V0"}
    ref = {
        r["case_id"]: r["c3_initial_excess"]
        for r in old("parity/REF33") + old("parity/DEV40")
        if r["method"] == "parity" and r["c3_initial_excess"] is not None
    }
    low = [c for c in t1 if ref.get(c, t1[c]["initial_excess"]) <= 0.01]
    actual = [c for c in t1 if t1[c]["initial_excess"] <= 0.01]
    assert (len(rows), len(t1), len(low), len(actual)) == (90, 30, 19, 8)
    data = {}
    for r in rows:
        c = r["case"]
        assert abs(t1[c]["start_len"] - r["start_len"]) < 0.001
        assert r["target_n"] == t1[c]["target_n"]
        assert not r["fits"] or r["valid"]
        assert not r["valid"] or r["min_gap_lb"] >= 1.0001
        r.update(t1_run=t1[c]["run_id"], reference_excess=ref.get(c), in19=c in low)
        data[c, r["variant"]] = r
    for tag in ["E0", "E1", "E2"]:
        group = [data[c, tag] for c in t1]
        print(
            tag,
            "valid",
            sum(r["valid"] for r in group),
            "wall max",
            max(r["wall"] for r in group),
            "exact",
            Counter(
                p["exact_confirmed"] for r in group for p in r["phases"] if p["exact"]
            ),
            "stops",
            Counter(p["stop"] for r in group for p in r["phases"]),
            "invalid",
            Counter(str(r["reason"])[:60] for r in group if not r["valid"]),
        )
        for subset in [low, t1, actual]:
            print(
                len(subset),
                sum(data[c, tag]["fits"] for c in subset),
                paired(
                    [
                        data[c, tag]["saved_mm"] - data[c, "E0"]["saved_mm"]
                        for c in subset
                    ]
                ),
            )
    out = Path("results/c3_exact/rows.jsonl")
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(
        b"".join((json.dumps(data[k]) + "\n").encode() for k in sorted(data))
    )


if __name__ == "__main__":
    summarize(
        [
            json.loads(line)
            for f in sorted(Path(sys.argv[1]).rglob("rows.jsonl"))
            for line in f.read_text().splitlines()
        ]
    )

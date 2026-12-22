"""Freeze a balanced 25-case plan using saved geometry, without solving."""
import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

METHODS = ("hybrid", "continuous_tile", "coarse_to_fine", "columns", "periodic")

def build(rows, seed=20261222):
    bins = [[] for _ in range(5)]
    for row in rows:
        n = int(row["n"])
        b = 0 if n <= 10 else 1 if n <= 15 else 2 if n <= 20 else 3 if n <= 30 else 4
        bins[b].append(row)
    rng = random.Random(seed)
    chosen = []
    for group, bucket in enumerate(bins):
        bucket.sort(key=lambda r: (float(r["concavity"]), r["case"]))
        for stratum in range(5):
            pool = bucket[len(bucket)*stratum//5:len(bucket)*(stratum+1)//5]
            row = rng.choice(pool)
            chosen.append(dict(case_id=row["case"], group=group,
                               concavity_stratum=stratum, population=len(pool),
                               weight=len(pool)/1000, n=int(row["n"]),
                               concavity=float(row["concavity"])))
    assert len({r["case_id"] for r in chosen}) == 25
    jobs = []
    for i, case in enumerate(chosen):
        for j in range(5):
            method = METHODS[(i+j) % 5]
            jobs.append(dict(**case, method=method, seed=42, budget_s=1800,
                             cpus=3, job=f"p{i:02}_{method}", owner_slot=len(jobs) % 6))
    return dict(sampling_seed=seed, cases=chosen, jobs=jobs,
                max_parallel_per_owner=20,
                note="BTC already inspected. This sample is exploratory, not a blind holdout.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--geometry", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.geometry.read_bytes()
    plan = build(list(csv.DictReader(raw.decode("utf-8-sig").splitlines())))
    plan["geometry_sha256"] = hashlib.sha256(raw).hexdigest()
    if args.output.exists():
        raise SystemExit("Refusing to overwrite frozen plan")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(plan, indent=2), encoding="utf8")

if __name__ == "__main__":
    main()

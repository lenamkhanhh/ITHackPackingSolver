"""Write a benchmark plan (JSONL) from results/landscape/cases.csv.

    python bench/xp/make_plan.py --ids set_000000,morph_0434 --out plan.jsonl
    python bench/xp/make_plan.py --per-group 6 --seed 7 --exclude-locked --out strat.jsonl

Stratified sampling is deterministic: cases are ordered by SHA-256 of (seed, case_id) inside each group.
"""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="")
    ap.add_argument("--ids-file", type=Path)
    ap.add_argument("--per-group", type=int, default=0)
    ap.add_argument("--btc", type=int, default=None, help="cases for the BTC group (default per-group)")
    ap.add_argument("--groups", default="", help="comma list; default all")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--exclude-ids-file", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    rows = list(csv.DictReader(open(REPO / "results/landscape/cases.csv", encoding="utf-8")))
    by_id = {r["case_id"]: r for r in rows}
    chosen = []
    ids = [x for x in args.ids.split(",") if x]
    if args.ids_file:
        ids += [l.strip() for l in args.ids_file.read_text().splitlines() if l.strip()]
    for i in ids:
        chosen.append(by_id[i])
    if args.per_group:
        skip = set()
        if args.exclude_ids_file:
            skip = {l.strip() for l in args.exclude_ids_file.read_text().splitlines() if l.strip()}
        groups = defaultdict(list)
        for r in rows:
            if r["case_id"] in skip:
                continue
            if args.groups and r["group"] not in args.groups.split(","):
                continue
            if r["group"] == "BTC" and r["split"] not in ("dev_val", ""):
                continue  # never sample metadata-locked BTC cases
            groups[r["group"]].append(r)
        for g, rs in sorted(groups.items()):
            rs.sort(key=lambda r: hashlib.sha256(f"{args.seed}:{r['case_id']}".encode()).hexdigest())
            k = args.btc if (g == "BTC" and args.btc is not None) else args.per_group
            chosen.extend(rs[:k])
    seen = set()
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in chosen:
            if r["case_id"] in seen:
                continue
            seen.add(r["case_id"])
            fh.write(json.dumps(dict(case_id=r["case_id"], path=str(REPO / r["path"]), group=r["group"], part=r["part"],
                                     H=int(r["H"]), best_other=r["best_other"], best_src=r["best_other_src"])) + "\n")
    print("wrote", args.out, len(seen))


if __name__ == "__main__":
    main()

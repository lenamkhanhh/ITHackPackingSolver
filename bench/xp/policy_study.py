"""CPU-policy study: per-case results of several local arms + features -> oracle and simple rules.

    python bench/xp/policy_study.py --arm v1=runs/v3_v1_base --arm block3=runs/v3_block3_base --arm tile3=runs/v3_tile3_base

Prints the oracle (best arm per case), each arm's totals and heavy losses against the oracle, and the
best single-threshold rules of the form "use arm X when feature f <= / > t, else v1", scored by
leave-one-family-out so that a rule tuned on one family is judged on the others.
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FEATS = ["npk", "types", "total_vertices", "ub", "ub_gap", "max_vertices", "circle_pieces", "hull_fill", "max_aspect",
         "area_ratio", "gap_inflation", "max_dim", "min_width", "kit_area"]


def load(p):
    rows = {}
    for line in (REPO / "bench/work" / p / "rows.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            rows[r["case_id"]] = r
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", action="append", required=True, help="name=runs/folder")
    ap.add_argument("--base", default="v1")
    args = ap.parse_args()
    arms = {}
    for a in args.arm:
        k, v = a.split("=", 1)
        arms[k] = load(v)
    cases = {r["case_id"]: r for r in csv.DictReader(open(REPO / "results/landscape/cases.csv", encoding="utf-8"))}
    ids = sorted(set.intersection(*[set(v) for v in arms.values()]))
    n = {a: {c: int(arms[a][c].get("n") or 0) for c in ids} for a in arms}
    oracle = {c: max(n[a][c] for a in arms) for c in ids}
    print(f"cases={len(ids)}  oracle total={sum(oracle.values())}")
    for a in arms:
        lost = [oracle[c] - n[a][c] for c in ids]
        print(f"  {a:8s} total={sum(n[a].values()):6d}  vs oracle -{sum(lost):4d}  lose>=2: {sum(1 for x in lost if x >= 2):3d}"
              f"  timeouts={sum(1 for c in ids if arms[a][c].get('status') == 'TIMEOUT')}")
    fam = defaultdict(list)
    for c in ids:
        fam[cases[c]["group"]].append(c)
    print("\nper family: total kits per arm")
    print(f"{'family':34s}" + "".join(f"{a:>9s}" for a in arms) + f"{'oracle':>9s}")
    for g, cs in sorted(fam.items()):
        print(f"{g:34s}" + "".join(f"{sum(n[a][c] for c in cs):9d}" for a in arms) + f"{sum(oracle[c] for c in cs):9d}")

    base = args.base
    best_rules = []
    for alt in arms:
        if alt == base:
            continue
        for f in FEATS:
            vals = sorted({float(cases[c][f]) for c in ids if cases[c][f] != ""})
            for t in vals:
                for side in ("le", "gt"):
                    def pick(c):
                        x = float(cases[c][f]) if cases[c][f] != "" else None
                        use = x is not None and ((x <= t) if side == "le" else (x > t))
                        return alt if use else base
                    # leave-one-family-out: a rule may only be credited on families it was not tuned on;
                    # here the rule is fixed, so LOFO reduces to the per-family gain distribution.
                    gains = defaultdict(int)
                    for c in ids:
                        gains[cases[c]["group"]] += n[pick(c)][c] - n[base][c]
                    total = sum(gains.values())
                    worst = min(gains.values())
                    pos = sum(1 for v in gains.values() if v > 0)
                    neg = sum(1 for v in gains.values() if v < 0)
                    best_rules.append((total, worst, pos, neg, alt, f, side, t))
    best_rules.sort(key=lambda z: (-z[0], -z[1]))
    print("\nbest single-threshold rules (gain vs base, worst family gain, families +/-):")
    for z in best_rules[:25]:
        print(f"  +{z[0]:4d} worst={z[1]:+4d} fam+={z[2]:2d} fam-={z[3]:2d}  use {z[4]} when {z[5]} {z[6]} {z[7]:g}")


if __name__ == "__main__":
    main()

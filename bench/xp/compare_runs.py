"""Paired comparison of local runs (and the stored full5010 V1 rows).

    python bench/xp/compare_runs.py A B [--raw] [--min-diff 2]

A and B are run folders (rows.jsonl) or the word 'full' (results/hybrid/full5010/rows.jsonl).
Scored n counts a timeout or invalid output as 0; --raw compares raw_n (geometry only).
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def load(name):
    p = REPO / "results/hybrid/full5010/rows.jsonl" if name == "full" else Path(name) / "rows.jsonl"
    rows = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            rows[r["case_id"]] = r
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--min-diff", type=int, default=2)
    args = ap.parse_args()
    A, B = load(args.a), load(args.b)
    key = "raw_n" if args.raw else "n"
    common = sorted(set(A) & set(B))
    fam = defaultdict(lambda: [0, 0, 0, 0, 0, 0])  # cases, sumA, sumB, win, tie, loss
    big = []
    tA = tB = 0
    for c in common:
        a, b = A[c], B[c]
        na, nb = int(a.get(key) or 0), int(b.get(key) or 0)
        g = b.get("group") or a.get("group")
        f = fam[g]
        f[0] += 1
        f[1] += na
        f[2] += nb
        f[3 if nb > na else 4 if nb == na else 5] += 1
        tA += a.get("status") == "TIMEOUT"
        tB += b.get("status") == "TIMEOUT"
        if abs(nb - na) >= args.min_diff:
            big.append((nb - na, c, g, na, nb, a.get("status"), b.get("status")))
    tot = [sum(f[i] for f in fam.values()) for i in range(6)]
    print(f"{'family':34s} {'N':>4} {'A':>6} {'B':>6} {'B-A':>5}  W/T/L (B vs A)")
    for g, f in sorted(fam.items()):
        print(f"{g:34s} {f[0]:4d} {f[1]:6d} {f[2]:6d} {f[2]-f[1]:+5d}  {f[3]}/{f[4]}/{f[5]}")
    print(f"{'TOTAL':34s} {tot[0]:4d} {tot[1]:6d} {tot[2]:6d} {tot[2]-tot[1]:+5d}  {tot[3]}/{tot[4]}/{tot[5]}   timeouts A={tA} B={tB}")
    for d, c, g, na, nb, sa, sb in sorted(big):
        print(f"  {d:+3d} {c:28s} {g:30s} A={na}({sa}) B={nb}({sb})")


if __name__ == "__main__":
    main()

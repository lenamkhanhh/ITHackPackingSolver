"""Table of decide.py results: python summary.py OUT.jsonl"""
import json, sys
from collections import defaultdict
from statistics import mean

d = defaultdict(list)
for f in sys.argv[1:]:
    for l in open(f):
        r = json.loads(l)
        if "error" in r or r.get("valid") is False:
            print("BAD", {k: v for k, v in r.items() if k != "placed"}); continue
        d[r["case"], r["mode"], r["sets"], r["secs"], r["kind"]].append(r)
keys = sorted({k[:4] for k in d}, key=str)
print("| case | mode | sets | s | seeds | plain mean / best | p1 mean / best | p2 mean / best | p1 - plain (mean / best) | p2 - plain (mean / best) | overhang p1 / p2 mm |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
G = defaultdict(list)
for k in keys:
    e = {x: [r["eff"] for r in d[(*k, x)]] for x in ("plain", "p1", "p2") if d.get((*k, x))}
    if "plain" not in e: continue
    c = lambda x: f"{mean(e[x]):.2f} / {max(e[x]):.2f}" if x in e else "-"
    g = lambda x: f"{mean(e[x]) - mean(e['plain']):+.2f} / {max(e[x]) - max(e['plain']):+.2f}" if x in e else "-"
    ov = lambda x: f"{mean(r['len3'] - 3 * r['period'] for r in d[(*k, x)]):.0f}" if x in e else "-"
    print(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {len(e['plain'])} | {c('plain')} | {c('p1')} | {c('p2')} | {g('p1')} | {g('p2')} | {ov('p1')} / {ov('p2')} |")
    for x in e:
        if x != "plain":
            v = (mean(e[x]) - mean(e["plain"]), max(e[x]) - max(e["plain"]))
            for q in ((k[1], k[2], x), (k[1], "all", x)): G[q].append(v)
for q in sorted(G, key=str):
    print(q, f"mean {mean(v[0] for v in G[q]):+.2f}  best {mean(v[1] for v in G[q]):+.2f}  n={len(G[q])}")

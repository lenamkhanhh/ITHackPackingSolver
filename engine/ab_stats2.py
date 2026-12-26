"""Paired-seed stats of ab_engine.py ab runs: ab_stats2.py <prefix> <arm> [dir]   e.g.  ab_stats2.py part10 part
Reads <dir>/ab_<prefix>_<case>.json (default dir E:/r4rust); delta = arm - base per seed, in efficiency pp."""
import json, math, os, statistics as st, sys
prefix, arm = sys.argv[1], sys.argv[2]
folder = sys.argv[3] if len(sys.argv) > 3 else "E:/r4rust"
allp = []
for case in ["9968", "228", "V3207-BLUE"]:
    by = {}
    for pre in prefix.split(","):             # several prefixes (e.g. extra seeds) are merged
        p = f"{folder}/ab_{pre}_{case}.json"
        if os.path.exists(p):
            for r in json.load(open(p)):
                if "eff" in r:
                    by.setdefault(r["seed"], {})[r["arm"]] = r["eff"]
    d = [v[arm] - v["base"] for v in by.values() if arm in v and "base" in v]
    if len(d) < 2:
        continue
    allp += d
    se = st.stdev(d) / math.sqrt(len(d))
    print(prefix, case, "n", len(d), "mean delta %.3f se %.3f" % (st.mean(d), se), "wins", sum(x > 1e-9 for x in d), "losses", sum(x < -1e-9 for x in d),
          "base mean %.2f" % st.mean(v["base"] for v in by.values() if "base" in v and arm in v))
if len(allp) > 2:
    se = st.stdev(allp) / math.sqrt(len(allp))
    print(prefix, "POOLED n", len(allp), "mean %.3f se %.3f  (%.1f se)" % (st.mean(allp), se, st.mean(allp) / se))

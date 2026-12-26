import json, sys, math, os, statistics as st
arm = sys.argv[1]
extra = sys.argv[2:]          # more file prefixes, e.g. tail2
allp = []
for case in ["9968", "228", "V3207-BLUE"]:
    rows = []
    for pre in [arm] + extra:
        p = f"E:/r4rust/ab_{pre}_{case}.json"
        if os.path.exists(p):
            rows += json.load(open(p))
    by = {}
    for r in rows:
        by.setdefault(r["seed"], {})[r["arm"]] = r["eff"]
    d = [v[arm] - v["base"] for v in by.values() if arm in v and "base" in v]
    allp += d
    se = st.stdev(d) / math.sqrt(len(d))
    print(case, "n", len(d), "mean delta %.3f se %.3f" % (st.mean(d), se), "changed", sum(abs(x) > 1e-9 for x in d),
          "wins", sum(x > 1e-9 for x in d), "losses", sum(x < -1e-9 for x in d))
se = st.stdev(allp) / math.sqrt(len(allp))
print("ALL n", len(allp), "mean %.3f se %.3f" % (st.mean(allp), se))

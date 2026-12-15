"""Validate downloaded artifact coverage and print paired counts for reporting."""

import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
abis = {f.read_bytes() for f in root.rglob("abi.txt")}
assert len(list(root.rglob("abi.txt"))) == 14
assert len(abis) == 1, "Mixed binary versions"
rows = [
    json.loads(line)
    for f in root.rglob("measure.jsonl")
    for line in f.read_text().splitlines()
]
assert len(rows) == 36
plan = json.loads(Path("bench/plans/E2E/ROUND2/LARGE_BTC_PLAN.json").read_text())
cases = [x["id"] for x in plan["cases"] if x["split"] == "external_nonlocked"][:10]
table = {(r["entry"], r["case"], r["mode"]): r for r in rows}
assert len(table) == 36
images = ["ubuntu:20.04", "ubuntu:22.04", "ubuntu:24.04", "debian:12"]
pairs = [(img, c) for img in images for c in cases[:2]] + [
    (str(i), c) for i, c in enumerate(cases)
]
for entry, c in pairs:
    x, y = [table[entry, c, m] for m in ("main", "portable")]
    assert (
        x["run"] == y["run"] and x["libc"] == y["libc"] and x["python"] == y["python"]
    )
    ok = all(r["rc"] == 0 and r["margin_ok"] and r["valid"] for r in (x, y))
    delta = y["n"] - x["n"] if ok else None
    if entry in images:
        label = "loader / shelf" if x["shelf"] else "native"
    else:
        label = "OK" if ok and abs(delta) <= 1 else "CHECK"
    print(
        entry,
        c,
        x["libc"][1],
        x["n"],
        x["source"],
        y["n"],
        y["source"],
        delta,
        label,
    )
out = Path("results/portable_bin")
out.mkdir(exist_ok=True)
(out / "abi.txt").write_bytes(abis.pop())
(out / "rows.jsonl").write_bytes(
    b"".join((json.dumps(table[k]) + "\n").encode() for k in sorted(table))
)

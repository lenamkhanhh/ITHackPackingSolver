"""Print the stored wp22_final_z (and V1-300s) results for given DEV cases (read-only, no solver run).

    python experiments/lattice_bitgrid/wp22_ref.py set_000432 set_000598 ...
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROWS = ROOT / "results" / "wallpaper_router" / "rows_wp22_final_z_btc1000_s42.jsonl"


def load_rows() -> dict[str, dict]:
    out = {}
    for line in ROWS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        cid = r.get("case_id") or r.get("case") or r.get("id")
        out[str(cid)] = r
    return out


def main() -> int:
    rows = load_rows()
    keys = sys.argv[1:] or sorted(rows)[:5]
    for k in keys:
        r = rows.get(k)
        if r is None:
            print(k, "not in", ROWS.name)
            continue
        flat = {kk: vv for kk, vv in r.items() if not isinstance(vv, (dict, list))}
        nested = {kk: vv for kk, vv in r.items() if isinstance(vv, dict)}
        print(k, json.dumps(flat)[:400])
        for kk, vv in nested.items():
            print("   ", kk, json.dumps({a: b for a, b in vv.items() if not isinstance(b, (dict, list))})[:300])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

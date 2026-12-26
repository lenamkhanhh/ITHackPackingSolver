"""Materialise the validity set `finals_data_ext/` (round 4, task V).

    python tools/r4bench/make_validity_set.py [--min-pieces 14] [--all-cohorts]

Sources (read with `git show`, nothing is fetched from the network):
  * origin/finalgarment-100:FinalGarment-100/tests/*.json   100 real-garment orders in the official schema
  * origin/e2e-phan-tich:docs/research/bolt-r4/cohorts.csv  one row per FinalGarment-100 order (split, family,
                                                            pieces_per_set, W, gcd, type)
  * origin/e2e-phan-tich:docs/research/bolt-r4/odd_orders.csv  10 variants of the official orders (same W, shapes and
                                                            total, quantities moved so that gcd(S, M, L, XL) = 1)

Output:
  finals_data_ext/cohort/<final_NNN_*.json>   the "many pieces" cohort = orders with pieces_per_set >= --min-pieces
                                              (the official orders have 12-23 pieces per set)
  finals_data_ext/odd/odd-<case>.json         the 10 odd orders: finals_data/<case>.json with `order` replaced
  finals_data_ext/index.csv                   name, kind, W, sizes, order, pieces/set, piece rows, products, ...
  finals_data_ext/cohorts.csv, odd_orders.csv the two source tables (copied verbatim)

Every file is loaded with finals_core.schema.load_instance. Run it with the same interpreter as the pipeline.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import subprocess
import sys
from math import gcd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from finals_core.schema import load_instance  # noqa: E402

FG_REF = "origin/finalgarment-100"
TBL_REF = "origin/e2e-phan-tich"
TBL_DIR = "docs/research/bolt-r4"
SIZES = ["S", "M", "L", "XL"]


def git_show(ref: str, path: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), "show", f"{ref}:{path}"], capture_output=True, check=True).stdout


def table(name: str) -> tuple[bytes, list[dict]]:
    raw = git_show(TBL_REF, f"{TBL_DIR}/{name}")
    return raw, list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def dump(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")


def describe(path: Path, kind: str, extra: dict) -> dict:
    inst = load_instance(path)
    per_set = sum(p.quantity for p in inst.pieces_of(inst.sizes()[0]))
    qty = {s: inst.order.get(s, 0) for s in SIZES}
    pieces = sum(inst.order[p.size] * p.quantity for p in inst.pieces if p.size in inst.order)
    sizes = [s for s in SIZES if qty[s] > 0]
    g = 0
    for v in qty.values():
        g = gcd(g, v)
    return dict(name=path.stem, kind=kind, W=inst.W, sizes="".join(f"{s} " for s in sizes).strip(),
                order="/".join(str(qty[s]) for s in SIZES), products=sum(qty.values()), gcd=g,
                pieces_per_set=per_set, piece_rows=len(inst.pieces), pieces_total=pieces,
                bytes=path.stat().st_size, **extra)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-pieces", type=int, default=14, help="cohort = FinalGarment-100 orders with >= this many pieces/set")
    ap.add_argument("--all-cohorts", action="store_true", help="materialise all 100 FinalGarment-100 orders")
    ap.add_argument("--out", default=str(ROOT / "finals_data_ext"))
    a = ap.parse_args()
    out = Path(a.out)
    rows: list[dict] = []
    raw_c, coh = table("cohorts.csv")
    raw_o, odd = table("odd_orders.csv")
    (out).mkdir(parents=True, exist_ok=True)
    (out / "cohorts.csv").write_bytes(raw_c)
    (out / "odd_orders.csv").write_bytes(raw_o)
    for r in coh:
        if not a.all_cohorts and int(r["pieces_per_set"]) < a.min_pieces:
            continue
        doc = json.loads(git_show(FG_REF, f"FinalGarment-100/tests/{r['id']}").decode("utf-8-sig"))
        p = out / "cohort" / r["id"]
        dump(p, doc)
        rows.append(describe(p, "cohort", dict(split=r["split"], family=r["family"], type=r["type"])))
    for r in odd:
        base = json.loads((ROOT / "finals_data" / f"{r['case']}.json").read_text(encoding="utf-8-sig"))
        new = {s: int(r[s]) for s in SIZES if int(r[s]) > 0}
        assert int(r["W"]) == base["W"], r
        assert sum(new.values()) == sum(base["order"].values()), r
        assert gcd(*new.values()) == 1, r
        doc = {"W": base["W"], "order": new, "pieces": base["pieces"]}
        p = out / "odd" / f"odd-{r['case']}.json"
        dump(p, doc)
        rows.append(describe(p, "odd", dict(split="", family="", type="")))
    keys = list(rows[0])
    with open(out / "index.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    n_c = sum(r["kind"] == "cohort" for r in rows)
    print(f"{n_c} cohort + {len(rows) - n_c} odd orders, {sum(r['bytes'] for r in rows) / 1e6:.2f} MB -> {out}")
    for r in rows:
        print(f"{r['name']:46s} {r['kind']:6s} W={r['W']} order={r['order']:>16s} products={r['products']:5d} "
              f"pcs/set={r['pieces_per_set']:2d} pieces={r['pieces_total']:6d} gcd={r['gcd']}")


if __name__ == "__main__":
    main()

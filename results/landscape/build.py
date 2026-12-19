"""Cross-solver landscape on BTC1000 + NestBench (5,010 eligible cases).

Reads only stored rows (ours and the public per-case result files of other teams) and
the input JSON files. Never runs a solver. Writes cases.csv, families.csv and figures.

    python results/landscape/build.py

Inputs outside the repo (fetched by the commands in README.md) live under bench/work/.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
WORK = ROOT / "bench" / "work"
NEST = WORK / "thanh" / "NestBench-4100"
COMP = WORK / "comp"


def jl(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def rcsv(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def stem(name):
    return Path(name).stem


# ----------------------------------------------------------------------------- inputs
def input_paths():
    paths = {}
    for p in (ROOT / "bench" / "data" / "btc").glob("set_*.json"):
        paths[p.stem] = p
    for p in NEST.rglob("*.json"):
        if p.parent.name in ("BoundStress-1000", "Syn-Adv-2000", "Syn-Disk-100", "Syn-Morph-1000") and p.stem in ("manifest", "checker-cases", "vi_du_input"):
            continue
        paths.setdefault(p.stem, p)
    return paths


def features(data):
    """Cheap descriptive geometry. Area bound with and without the 1 mm gap."""
    from shapely.geometry import Polygon, Point

    L, W = float(data["L"]), float(data["W"])
    kit_area = kit_area_gap = 0.0
    npk = 0
    types = len(data["pieces"])
    max_v = 0
    circles = 0
    areas = []
    hull_fill_num = hull_fill_den = 0.0
    max_aspect = 1.0
    max_dim = 0.0
    min_width_piece = 1e18
    for p in data["pieces"]:
        q = int(p["quantity"])
        npk += q
        if "radius" in p:
            r = float(p["radius"])
            a = math.pi * r * r
            per = 2 * math.pi * r
            circles += q
            hull = a
            asp = 1.0
            dims = (2 * r, 2 * r)
        else:
            poly = Polygon(p["vertices"])
            if not poly.is_valid:
                poly = poly.buffer(0)
            a = poly.area
            per = poly.length
            hull = poly.convex_hull.area
            max_v = max(max_v, len(p["vertices"]))
            mrr = poly.minimum_rotated_rectangle
            xs, ys = mrr.exterior.coords.xy
            e1 = math.hypot(xs[1] - xs[0], ys[1] - ys[0])
            e2 = math.hypot(xs[2] - xs[1], ys[2] - ys[1])
            lo, hi = sorted((e1, e2))
            asp = hi / max(lo, 1e-9)
            dims = (lo, hi)
        areas.append(a)
        kit_area += q * a
        # Minkowski sum with a disk of radius 0.5 mm: A + 0.5 P + pi/4.
        kit_area_gap += q * (a + 0.5 * per + math.pi * 0.25)
        hull_fill_num += q * a
        hull_fill_den += q * hull
        max_aspect = max(max_aspect, asp)
        max_dim = max(max_dim, dims[1])
        min_width_piece = min(min_width_piece, dims[0])
    ub = int(math.floor(L * W / kit_area + 1e-9)) if kit_area > 0 else 0
    ub_gap = int(math.floor((L + 1) * (W + 1) / kit_area_gap + 1e-9)) if kit_area_gap > 0 else 0
    return dict(
        L=L, W=W, types=types, npk=npk, kit_area=round(kit_area, 4), ub=ub, ub_gap=min(ub, ub_gap),
        max_vertices=max_v, circle_pieces=circles, hull_fill=round(hull_fill_num / max(hull_fill_den, 1e-9), 5),
        max_aspect=round(max_aspect, 2), area_ratio=round(max(areas) / max(min(areas), 1e-9), 2),
        max_dim=round(max_dim, 1), min_width=round(min_width_piece, 3),
        gap_inflation=round(kit_area_gap / kit_area, 4),
        total_vertices=sum(len(p.get("vertices", [])) * int(p["quantity"]) for p in data["pieces"]),
    )


# ----------------------------------------------------------------------------- results
def load_results():
    """Return {source: {case_id: dict(n=int|None, valid=bool, extra...)}} for every source."""
    res = defaultdict(dict)

    for r in jl(ROOT / "results/hybrid/full5010/rows.jsonl"):
        d = r.get("details") or {}
        res["H"][r["case_id"]] = dict(
            n=int(r["n"]), valid=bool(r["valid"]), wall=r["wall_s"], status=r["status"], raw_n=r["raw_n"],
            sha=r["sha256"], part=r["part"], group=r["group"], winner=d.get("winner"), u_n=d.get("u_n"),
            tile_n=d.get("tile_n"), u_cpu=d.get("u_cpu"), source=d.get("source"), split=r.get("split"))

    for r in jl(ROOT / "results/g2/nest4100/rows.jsonl"):
        res["G2"][r["case_id"]] = dict(n=int(r["n"]) if r["valid"] else 0, valid=bool(r["valid"]), wall=r["wall_s"], sha=r["sha256"])

    # Other H runs (repeat observations, same frozen code) for variance.
    reps = defaultdict(list)
    for name in ("mini310/rows.jsonl", "hard72/all_rows.jsonl", "v2/rows.jsonl", "contact36/rows.jsonl",
                 "rust_r1/rows.jsonl", "adaptive_partial/rows.jsonl"):
        p = ROOT / "results/hybrid" / name
        if not p.exists():
            continue
        for r in jl(p):
            if r.get("method") == "H" and "n" in r:
                reps[r["case_id"]].append(int(r["n"]) if r.get("valid", True) else 0)
    for cid, v in reps.items():
        res["H_rep"][cid] = dict(n=max(v), n_min=min(v), runs=len(v), valid=True)

    # Minh and Vinh HV72 measured by our team on the same runner (stability comparisons).
    for r in rcsv(ROOT / "results/hybrid/stability/comparisons.csv"):
        cid = r.get("case_id") or r.get("\ufeffcase_id")
        src = r["source"]
        if src in ("G2",):
            continue
        n = int(r["other"]) if r["other"] not in ("", None) else None
        ok = r["other_valid"] in ("True", "external")
        key = {"Minh_REF33": "Minh", "Minh_MIN31": "Minh", "Vinh_HV72": "Vinh_HV72", "Vinh_public": "VinhTg", "G2_MIN31": "G2_rep"}[src]
        if key == "VinhTg":
            continue  # replaced below by the per-case public file (same run 50298557324)
        cur = res[key].get(cid)
        val = n if ok else 0
        if cur is None:
            res[key][cid] = dict(n=val, n_min=val, runs=1, valid=ok)
        else:
            cur["n"] = max(cur["n"], val)
            cur["n_min"] = min(cur["n_min"], val)
            cur["runs"] += 1

    def ok120(valid, seconds):
        return bool(valid) and seconds is not None and float(seconds) <= 120.0

    for r in jl(COMP / "vinhtg/benchmark-btc-1000-2026-12-18.jsonl"):
        good = ok120(r["valid"], r["seconds"])
        res["VinhTg"][r["test"]] = dict(n=int(r["n"]) if good else 0, valid=good, wall=r["seconds"])
    for r in jl(COMP / "vinhtg/benchmark-luyen-tap-1000-2026-12-18.jsonl"):
        good = ok120(r["valid"], r["seconds"])
        res["VinhTg"][r["test"]] = dict(n=int(r["n"]) if good else 0, valid=good, wall=r["seconds"], sha=r.get("input_sha256"))
    for r in jl(COMP / "vinhtg/benchmark-tilesqueeze-minhkoytech-100-2026-12-18.jsonl"):
        good = ok120(r["valid"], r["seconds"])
        key = "Minh" if r["solver"] == "minhkoy" else "VinhTg_rep"
        val = int(r["n"]) if good else 0
        cur = res[key].get(r["test"])
        if cur is None:
            res[key][r["test"]] = dict(n=val, n_min=val, runs=1, valid=good)
        else:
            cur["n"] = max(cur["n"], val)
            cur["n_min"] = min(cur["n_min"], val)
            cur["runs"] += 1

    def thanh(path, key):
        for r in rcsv(path):
            good = r["valid"] == "True" and r.get("within_120s", "True") == "True"
            res[key][stem(r["test"])] = dict(n=int(r["n"]) if good else 0, valid=good, wall=float(r["elapsed"]))

    T = WORK / "thanh"
    thanh(T / "nest9/benchmark_results/train_1000/train_1000_benchmark.csv", "Thanh96")
    thanh(T / "demo_ver_7/benchmark_results/train_1000_benchmark.csv", "Thanh8")
    thanh(T / "demo_ver_7/benchmark_results/vinhtg_1000/vinhtg_1000_benchmark.csv", "Thanh8")
    thanh(T / "demo_ver_7/benchmark_results/dpvinh_vinhtg_1000/dpvinh_vinhtg_1000_benchmark.csv", "dpvinh")
    return res


OTHERS = ["G2", "VinhTg", "Minh", "Thanh96", "Thanh8", "dpvinh", "Vinh_HV72"]
EXTERNAL = ["VinhTg", "Minh", "Thanh96", "Thanh8", "dpvinh", "Vinh_HV72"]


def main():
    paths = input_paths()
    res = load_results()
    H = res["H"]
    rows = []
    sha_mismatch = Counter()
    for cid, h in H.items():
        p = paths[cid]
        raw = p.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        assert sha == h["sha"], cid
        vt = res["VinhTg"].get(cid)
        if vt and vt.get("sha") and vt["sha"] != sha:
            sha_mismatch["VinhTg"] += 1
            res["VinhTg"].pop(cid)
        data = json.loads(raw)
        f = features(data)
        row = dict(case_id=cid, part=h["part"], group=h["group"], split=h.get("split") or "", **f,
                   H=h["n"], H_valid=h["valid"], H_wall=h["wall"], H_status=h["status"], H_raw=h["raw_n"],
                   H_winner=h["winner"], H_block=h["u_n"], H_tile=h["tile_n"], H_block_cpu=h["u_cpu"],
                   H_source=h["source"])
        hr = res["H_rep"].get(cid)
        row["H_rep_max"] = hr["n"] if hr else ""
        row["H_rep_min"] = hr["n_min"] if hr else ""
        row["H_rep_runs"] = hr["runs"] if hr else 0
        best, best_src = None, ""
        best_ext, best_ext_src = None, ""
        for s in OTHERS:
            o = res[s].get(cid)
            row[s] = o["n"] if o else ""
            if o:
                if best is None or o["n"] > best:
                    best, best_src = o["n"], s
                elif o["n"] == best:
                    best_src += "|" + s
                if s in EXTERNAL:
                    if best_ext is None or o["n"] > best_ext:
                        best_ext, best_ext_src = o["n"], s
                    elif o["n"] == best_ext:
                        best_ext_src += "|" + s
        row["best_other"] = best if best is not None else ""
        row["best_other_src"] = best_src
        row["best_ext"] = best_ext if best_ext is not None else ""
        row["best_ext_src"] = best_ext_src
        row["n_sources"] = sum(1 for s in OTHERS if res[s].get(cid))
        if best is not None:
            row["deficit"] = best - h["n"]
            row["rel_deficit"] = round((best - h["n"]) / best, 5) if best > 0 else 0.0
        else:
            row["deficit"] = row["rel_deficit"] = ""
        if best_ext is not None:
            row["deficit_ext"] = best_ext - h["n"]
            row["rel_deficit_ext"] = round((best_ext - h["n"]) / best_ext, 5) if best_ext > 0 else 0.0
        else:
            row["deficit_ext"] = row["rel_deficit_ext"] = ""
        row["H_cov"] = round(h["n"] * f["kit_area"] / (f["L"] * f["W"]), 6)
        row["best_cov"] = round(best * f["kit_area"] / (f["L"] * f["W"]), 6) if best is not None else ""
        row["H_over_ubgap"] = round(h["n"] / f["ub_gap"], 4) if f["ub_gap"] else ""
        row["path"] = str(p.relative_to(ROOT)).replace("\\", "/")
        rows.append(row)
    rows.sort(key=lambda r: (r["part"], r["group"], r["case_id"]))
    out = HERE / "cases.csv"
    keys = list(rows[0].keys())
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)

    # Families.
    fam = defaultdict(list)
    for r in rows:
        fam[(r["part"], r["group"])].append(r)
    frows = []
    for (part, group), rs in sorted(fam.items()):
        cmp_ = [r for r in rs if r["best_other"] != ""]
        ext = [r for r in rs if r["best_ext"] != ""]
        def cnt(pred, sub):
            return sum(1 for r in sub if pred(r))
        fr = dict(part=part, group=group, cases=len(rs),
                  H_cov=round(100 * sum(r["H_cov"] for r in rs) / len(rs), 3),
                  H_kits=sum(r["H"] for r in rs),
                  cmp_cases=len(cmp_),
                  best_cov=round(100 * sum(r["best_cov"] for r in cmp_) / len(cmp_), 3) if cmp_ else "",
                  H_cov_on_cmp=round(100 * sum(r["H_cov"] for r in cmp_) / len(cmp_), 3) if cmp_ else "",
                  loss1=cnt(lambda r: r["deficit"] >= 1, cmp_), loss2=cnt(lambda r: r["deficit"] >= 2, cmp_),
                  win1=cnt(lambda r: r["deficit"] <= -1, cmp_),
                  kits_lost=sum(max(0, r["deficit"]) for r in cmp_),
                  kits_won=sum(max(0, -r["deficit"]) for r in cmp_),
                  worst_rel=round(max([r["rel_deficit"] for r in cmp_] or [0]), 4),
                  ext_cases=len(ext),
                  ext_loss1=cnt(lambda r: r["deficit_ext"] >= 1, ext), ext_loss2=cnt(lambda r: r["deficit_ext"] >= 2, ext),
                  ext_win1=cnt(lambda r: r["deficit_ext"] <= -1, ext),
                  ext_kits_lost=sum(max(0, r["deficit_ext"]) for r in ext),
                  ext_kits_won=sum(max(0, -r["deficit_ext"]) for r in ext),
                  H_over_ubgap=round(sum(r["H_over_ubgap"] for r in rs if r["H_over_ubgap"] != "") / len(rs), 4),
                  tile_wins=sum(1 for r in rs if r["H_winner"] == "tile"),
                  sources=",".join(s for s in OTHERS if any(r[s] != "" for r in rs)))
        frows.append(fr)
    with open(HERE / "families.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(frows[0].keys()))
        w.writeheader()
        w.writerows(frows)

    totals = Counter()
    for r in rows:
        for s in OTHERS:
            if r[s] != "":
                totals[s + "_cases"] += 1
    print("sha mismatches dropped:", dict(sha_mismatch))
    print("coverage of sources:", dict(totals))
    print("wrote", out, len(rows), "rows;", len(frows), "families")


if __name__ == "__main__":
    main()

"""Đối chiếu bộ kiểm tra của web (js/plan.js) với finals_core/checker.py.

    python finals_web/tools/parity.py            chạy từ gốc repo, cần Node và shapely

Mỗi ca được chấm ba lần: web, finals_core với dung sai 0,01 mm của đề, và finals_core ở chế độ strict.
Thoát mã 1 khi web khác bản dung sai của đề. Hai ngoại lệ được chấp nhận và vẫn in ra: số lớp không phải số nguyên
(finals_core dùng int() nên nhận 30.5 và "30"), và cặp chỉ chồng cỡ dung sai mà web chấm chặt hơn. Chạy lại mỗi khi một trong hai bộ kiểm tra thay đổi.
"""

import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

WEB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEB.parent))
sys.stdout.reconfigure(encoding="utf-8")

from shapely.geometry import Polygon  # noqa: E402

from finals_core.checker import STRICT_AREA_MM2, check_solution  # noqa: E402
from finals_core.schema import TOL_MM, Limits, load_instance, transform  # noqa: E402

LOOSE_IN_CORE = {"số lớp lẻ 0,5", "số lớp là chuỗi"}
MODES = {"one": "one_way", "set": "bundle_one_way", "free": "free_180"}


def judge(instance, row, strict):
    s = row["settings"]
    try:
        report = check_solution(instance, row["result"], MODES[s["mode"]], Limits(s["maxLayers"], s["maxSets"], s["tableLength"]),
                                s["angles"] or None, strict=strict)
        return report.ok, sorted({v.code for v in report.violations}), report.metrics
    except Exception as error:  # Checker văng lỗi cũng là một khác biệt cần thấy.
        return None, [f"{type(error).__name__}: {error}"], {}


def kpi_gap(web, core):
    """Chênh lệch tương đối lớn nhất giữa các chỉ tiêu của hai bên."""
    pairs = [(web["fabric"], core["total_fabric_m"]), (web["efficiency"], core["order_efficiency_pct"]), (web["waste"], core["waste_m"]),
             (web["average"], core["consumption_avg_m_per_product"]), (web["spreads"], core["n_spreads"]),
             *zip(web["lengths"], core["marker_length_m"].values()), *zip(web["effs"], core["marker_efficiency_pct"].values()),
             *((value, core["consumption_per_size_m"][size]) for size, value in web["sizes"].items())]
    return max(abs(a - b) / max(abs(b), 1e-9) for a, b in pairs)


def compare(path):
    """Chạy hết các ca của một mã hàng; mỗi mã một tiến trình."""
    instance = load_instance(path)
    lines = subprocess.run(["node", str(WEB / "tools/parity-cases.js"), str(path)], capture_output=True, encoding="utf-8", check=True).stdout.splitlines()
    rows = [json.loads(line) for line in lines]
    for row in rows:
        if row["kind"] == "pair":
            row["core"] = pair_core(instance.pieces, row)
            row["keys"] = [instance.pieces[i].key for i in row["ids"]]
        else:
            row["core"] = judge(instance, row, False), judge(instance, row, True)[:2]
            del row["result"]
    return path, rows


def pair_core(pieces, row):
    polys = [Polygon(transform(pieces[i].vertices, 180 if p["turned"] else 0, p["x"], p["y"])) for i, p in zip(row["ids"], (row["a"], row["b"]))]
    polys = [p if p.is_valid else p.buffer(0) for p in polys]
    a, b = (p.buffer(-TOL_MM / 2, join_style="mitre") for p in polys)
    return a.intersection(b).area > 1e-9, polys[0].intersection(polys[1]).area


def main():
    total, differ, strict_only, pairs, pair_differ = 0, [], Counter(), Counter(), []
    gap = 0.0
    with ProcessPoolExecutor(4) as pool:
        for path, rows in pool.map(compare, sorted((WEB / "data").glob("*.json"))):
            for row in rows:
                if row["kind"] == "pair":
                    core, area = row["core"]
                    pairs[row["near"]] += 1
                    if core != row["web"]:
                        pair_differ.append((path.stem, row["near"], row["web"], area, row["keys"]))
                    continue
                total += 1
                (ok, codes, metrics), (strict, strict_codes) = row["core"]
                if ok != row["web"]["ok"]:
                    differ.append((row["name"], row["web"]["ok"], row["web"]["errors"], ok, codes, path.stem))
                elif ok:
                    gap = max(gap, kpi_gap(row["web"]["kpi"], metrics))
                    if not strict:
                        strict_only[(row["name"].split(": ", 1)[1], ",".join(strict_codes))] += 1
    print(f"Kết quả trọn vẹn: {total} ca, {len(differ)} ca khác nhau. Chỉ tiêu lệch nhiều nhất {gap:.2e} (tương đối).")
    groups = {}
    for name, web, errors, core, codes, file in differ:
        groups.setdefault((name, web, core), []).append((file, errors, codes))
    for (name, web, core), items in groups.items():
        print(f"  {name}: web={web} core={core} ở {len(items)} mã; web: {items[0][1][:2]}; core: {items[0][2]}")
    print(f"Từng cặp: {sum(pairs.values())} cặp, {len(pair_differ)} cặp khác nhau.")
    for near, count in Counter(near for _, near, *_ in pair_differ).items():
        print(f"  cách ngưỡng của web {near} mm: {count}/{pairs[near]}")
    for item in sorted(pair_differ, key=lambda item: -item[3])[:8]:
        print("   ", item)
    print("Đạt theo đề nhưng strict của finals_core loại:")
    for (name, codes), count in strict_only.items():
        print(f"  {name}: {count} ca ({codes})")
    # Web nói chồng còn finals_core nói không thì chỉ chấp nhận trong khoảng dung sai; chiều ngược lại là lỗi.
    bad = [d for d in differ if d[0].split(": ", 1)[1] not in LOOSE_IN_CORE]
    bad += [p for p in pair_differ if not p[2] or p[1] is None or abs(p[1]) > 0.05]
    print("KHỚP" if not bad else f"LỆCH: {len(bad)} ca cần xem")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

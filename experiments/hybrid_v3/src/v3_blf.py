"""NFP-BLF branch for frame-dominated kits (see nfpblf.py), with an optional Sparrow squeeze.

    python v3_blf.py <input.json> <output.json> <deadline_epoch_s> [seed]

1. nfpblf.solve: portfolio of BLF variants for the largest kit count n that fits.
2. If BOLT_BLF_SQUEEZE=1 and time is left: BLF lays out n+1 kits of the host pieces in a longer
   strip and Sparrow compresses that strip (warm start, compression only) toward the sheet length.
   Guests (tiny circles) are left out of Sparrow and dropped on free lattice points afterwards.
Every improvement is checked with the frozen checker and the 1.0001 mm margin audit before it is
written atomically together with <output>.meta.json, so the orchestrator can trust the file.
"""
import json
import math
import os
import sys
import time
from pathlib import Path as P

HERE = P(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "checker"), str(HERE / "solver"), str(HERE / "solver" / "parity_i1")]
import nfpblf  # noqa: E402
from checker import check  # noqa: E402
from safety import margin_audit  # noqa: E402

inp, dst, deadline_epoch = sys.argv[1:4]
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
dst = P(dst)
data = json.loads(P(inp).read_bytes())
t_end = time.perf_counter() + (float(deadline_epoch) - time.time())
state = {"n": 0}


def log(*a):
    print(f"[{time.time():.2f}]", *a, flush=True)


def keep(lay, n):
    if n <= state["n"]:
        return
    v = check(data, lay)
    if not v.get("valid") or int(v.get("n", 0)) != n:
        log("rejected by checker", n, v.get("errors", [])[:2])
        return
    a = margin_audit(data, lay, required=1.0001)
    if not a.get("margin_ok"):
        log("rejected by margin", n, a.get("minimum_gap_lower_bound_mm"))
        return
    tmp = dst.with_suffix(".new")
    tmp.write_text(json.dumps(lay))
    tmp.replace(dst)
    meta = dst.with_suffix(".meta.json")
    mt = meta.with_suffix(".new")
    mt.write_text(json.dumps({"n": n, "t": time.time()}))
    mt.replace(meta)
    state["n"] = n
    log("keep", n)


def squeeze(blf_seconds):
    """BLF strip of best+1 host kits, compressed by Sparrow from that warm start."""
    import parity_i1 as api  # noqa: E402  (frozen block code: Sparrow runner, warm docs, relabel)

    hosts = [t for t, p in enumerate(data["pieces"]) if not ("radius" in p and nfpblf.piece_area(p) < nfpblf.GUEST_FRAC * nfpblf.kit_area(data))]
    hdata = dict(data, pieces=[data["pieces"][t] for t in hosts])
    blf = nfpblf.BLF(hdata)
    ft = nfpblf.frame_type(hdata)
    if ft is None:
        return
    folder = dst.parent / "blf_squeeze"
    folder.mkdir(exist_ok=True)
    attempt = 0
    while time.perf_counter() < t_end - 6:
        n1 = state["n"] + 1
        order = []
        for t, p in enumerate(hdata["pieces"]):
            order += [t] * (int(p["quantity"]) * n1)
        order.sort(key=lambda t: (t != ft, -blf.kinds[t][0].area))
        res = blf.run(order, 1.6 * blf.L, t_end - 6, "right")
        if res is None:
            return
        placed, _ = res
        if len(placed) < len(order):
            return
        items = [dict(item_id=k.t, transformation=dict(rotation=float(k.angle), translation=[float(x), float(y)]))
                 for k, x, y in placed]
        doc = api.st.warm_doc(hdata, items, n1)
        seconds = t_end - time.perf_counter() - 2
        if seconds < 4:
            return
        attempt += 1
        result, info = api.parity.run_sparrow_deadline(doc, folder / f"a{attempt}", seconds, seed + attempt,
                                                       workers=max(1, len(os.sched_getaffinity(0))), compress_only=True)
        width = (result or {}).get("solution", {}).get("strip_width")
        log("squeeze", n1, "width", width, info)
        if result is None or width is None or width > float(data["L"]):
            return
        out_h = api.sb.to_output(hdata, result)
        # Re-map host-only piece indices back to the full instance and drop the guests.
        lay = with_guests(out_h, n1)
        if lay is None:
            return
        keep(lay, n1)


def with_guests(out_h, n):
    import shapely
    from shapely.geometry import Point, Polygon

    ka = nfpblf.kit_area(data)
    geoms = []
    for pl in out_h["placements"]:
        if "center" in pl:
            r = next(p["radius"] for p in data["pieces"] if p["id"] == pl["piece_id"])
            geoms.append(Point(pl["center"]).buffer(r * nfpblf.ARC_ADJ, quad_segs=4))
        else:
            geoms.append(Polygon(pl["vertices"]))
    hosts = shapely.union_all(geoms)
    placements = list(out_h["placements"])
    taken = []
    L, W = float(data["L"]), float(data["W"])
    import numpy as np
    from shapely.geometry import box
    for p in data["pieces"]:
        if not ("radius" in p and nfpblf.piece_area(p) < nfpblf.GUEST_FRAC * ka):
            continue
        r, need = float(p["radius"]), int(p["quantity"]) * n
        D2 = 2 * nfpblf.D
        free = box(r, r, L - r, W - r).difference(hosts.buffer((r + D2) * nfpblf.ARC_ADJ, quad_segs=4))
        if taken:
            free = free.difference(shapely.union_all([Point(x, y).buffer((r0 + r + D2) * nfpblf.ARC_ADJ, quad_segs=4)
                                                      for x, y, r0 in taken]))
        pitch = 2 * r + D2 + 1e-4
        minx, miny, maxx, maxy = free.bounds
        xs = np.arange(minx, maxx + 1e-9, pitch)
        ys = np.arange(miny, maxy + 1e-9, pitch * math.sqrt(0.75))
        gx, gy = np.meshgrid(xs, ys)
        gx = gx + (np.arange(len(ys))[:, None] % 2) * pitch / 2
        gx, gy = gx.ravel(), gy.ravel()
        ok = shapely.contains_xy(free, gx, gy)
        pts = sorted(zip(gx[ok].tolist(), gy[ok].tolist()))[:need]
        if len(pts) < need:
            return None
        for i, (x, y) in enumerate(pts):
            placements.append({"piece_id": p["id"], "set_id": i // int(p["quantity"]) + 1, "center": [x, y]})
        taken += [(x, y, r) for x, y in pts]
    # relabel (frozen) numbers host kits 1..n per type; guests use the same range, so kits are complete.
    return {"placements": placements}


if nfpblf.frame_type(data) is not None and t_end - time.perf_counter() > 1:
    squeeze_on = os.environ.get("BOLT_BLF_SQUEEZE", "0") != "0"
    total = t_end - time.perf_counter()
    blf_s = total * (0.45 if squeeze_on else 1.0) - 0.5
    nfpblf.solve(data, blf_s, keep, log=lambda *a: None, seed=seed)
    if squeeze_on and state["n"] > 0:
        try:
            squeeze(blf_s)
        except Exception as exc:  # noqa: BLE001
            log("squeeze error", repr(exc)[:300])

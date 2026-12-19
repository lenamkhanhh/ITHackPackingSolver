"""Tile branch (VinhTg TileSqueeze, vendored at vinh/) for HYBRID V3.

    python v3_tile.py <input.json> <output.json> <deadline_epoch_s> [known_file]

Same search as V1's hv_tile.py. Differences: the deadline is a wall-clock epoch, converted here to
this process's perf_counter, so it does not depend on clocks agreeing across processes; every kept
layout is written atomically together with <output>.meta.json (n, time) for the orchestrator.
If known_file is given, the branch reads the other branch's best kit count from it (search pruning).
"""
import json
import os
import sys
import time
from pathlib import Path as P

inp, dst, deadline_epoch = sys.argv[1:4]
known_file = P(sys.argv[4]) if len(sys.argv) > 4 else None
dst = P(dst)
sys.path.insert(0, str(P(__file__).resolve().parent / "vinh"))
from algorithms.tile_layout import search_tiles, CAN_SQUEEZE  # noqa: E402

assert CAN_SQUEEZE
data = json.loads(P(inp).read_bytes())
deadline = time.perf_counter() + (float(deadline_epoch) - time.time())


def keep(pair):
    doc, v = pair
    tmp = dst.with_suffix(".new")
    tmp.write_text(json.dumps(doc))
    tmp.replace(dst)
    meta = dst.with_suffix(".meta.json")
    mt = meta.with_suffix(".new")
    mt.write_text(json.dumps({"n": int(v["n"]), "t": time.time()}))
    mt.replace(meta)
    print(time.time(), v["n"], flush=True)


def known():
    if known_file is None:
        return 0
    try:
        return int(json.loads(known_file.read_text())["n"])
    except Exception:  # noqa: BLE001
        return 0


try:
    workers = len(os.sched_getaffinity(0))
except AttributeError:
    workers = os.cpu_count() or 1
search_tiles(data, deadline, keep, known_count=known if known_file else (lambda: 0), workers=workers)

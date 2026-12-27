"""One job in its own process: the request as one JSON line on stdin, one JSON event per line on stdout. A second line,
"finish", ends the search: the plans found so far are completed and sent.

A separate process is what makes a job cancellable: the nesting engine cannot be interrupted from Python.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from typing import Any

from finals_core import nesting
from finals_core.pipeline import THETA_SHARE, choose_theta, nest_single_marker, solve_order
from finals_core.schema import Marker, rotate_instance, size_sort_key

from .bridge import Request, RequestError, marker_to_renest, parse_request, web_piece, web_plan, why_failed, why_impossible

_LOCK = threading.Lock()
_OUT = sys.stdout
STOP = threading.Event()


def send(event: dict[str, Any]) -> None:
    with _LOCK:
        _OUT.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")
        _OUT.flush()


def find_theta(req: Request) -> None:
    """Propose the base angle first, then turn the patterns."""
    send({"event": "angle", "on": True})
    t = time.perf_counter()
    req.theta, req.start = choose_theta(req.instance, req.mode, req.limits, time_s=THETA_SHARE * req.seconds,
                                        custom_piece_angles=req.angles)
    req.instance = rotate_instance(req.instance, req.theta)
    req.seconds -= time.perf_counter() - t
    send({"event": "angle", "on": False})


def solve(req: Request) -> None:
    def listen(ev: dict[str, Any]) -> None:
        if ev["event"] == "incumbent":
            send({"event": "best", "efficiency": ev["efficiency_pct"], "fabric": ev["fabric_m"],
                  "plans": [web_plan(req.instance, req.theta, ev["strategy"], ev["markers"])]})
        elif ev["event"] == "nest_done":
            send({"event": "nested"})

    res = solve_order(req.instance, req.mode, req.limits, profile="max", time_budget_s=req.seconds,
                      custom_piece_angles=req.angles, progress=listen, stop=STOP,
                      start=req.start)
    if not res.best.valid:
        print("no valid plan: " + "; ".join(res.best.check.get("violations", [])[:4]), file=sys.stderr)
        raise RequestError(why_failed(req.instance, req.limits, res.best.solution.markers))
    send({"event": "done", "plans": [web_plan(req.instance, req.theta, p.strategy, p.solution.markers) for p in res.plans]})


def renest(req: Request) -> Marker:
    """Around the locked pieces: first find places only for the pieces without one, then shorten the whole marker.
    A complete marker that is already valid never gets longer. Starting over is the last resort."""
    marker, locked, settled = marker_to_renest(req)
    common = dict(workers=4, custom_piece_angles=req.angles)
    try:
        if len(locked) + len(settled) < len(marker.placements):
            marker = nesting.renest_with_locks(req.instance, marker, [*locked, *settled], req.mode,
                                               time_s=0.4 * req.seconds, **common)
        return nesting.renest_with_locks(req.instance, marker, locked, req.mode, time_s=0.6 * req.seconds, **common)
    except ValueError:                     # e.g. a set whose settled pieces no longer agree on one direction
        return nesting.renest_with_locks(req.instance, marker, locked, req.mode, time_s=0.6 * req.seconds, **common)


def nest(req: Request) -> None:
    inst = req.instance
    if req.locked or req.others:
        try:
            out = renest(req)
        except ValueError as exc:
            raise RequestError("Các chi tiết đã khóa đang chồng nhau, ra ngoài khổ vải hoặc sai chiều. "
                               "Hãy sửa hoặc mở khóa rồi giác lại.") from exc
        keep = set(range(len(req.locked)))
        placed = [{**web_piece(inst, p, p.set_id), "locked": i in keep} for i, p in enumerate(out.placements)]
    else:
        ratio: dict[str, int] = {}
        for s in req.sets:
            ratio[s["size"]] = ratio.get(s["size"], 0) + 1
        out, info = nest_single_marker(inst, ratio, req.mode, req.limits, time_s=req.seconds,
                                       custom_piece_angles=req.angles)
        if not info["valid"] and any(not v.startswith("limit_") for v in info["violations"]):
            raise RequestError("Không giác được tỷ lệ này.")
        # the core numbers its sets size by size; give every one an id the page asked for
        want = iter(sorted(req.sets, key=lambda s: size_sort_key(s["size"])))
        ids = {i: next(want)["id"] for i in sorted({p.set_id for p in out.placements})}
        placed = [web_piece(inst, p, ids[p.set_id]) for p in out.placements]
    send({"event": "done", "theta": req.theta, "placed": placed})


def main() -> int:
    global _OUT
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    _OUT, sys.stdout = sys.stdout, sys.stderr            # a stray print never corrupts the event stream
    try:
        req = parse_request(json.loads(sys.stdin.readline()))
        threading.Thread(target=lambda: sys.stdin.readline().strip() == "finish" and STOP.set(), daemon=True).start()
        if req.task == "solve" and (why := why_impossible(req.instance, req.limits)):
            raise RequestError(why)
        if req.find_theta:
            find_theta(req)
        {"solve": solve, "nest": nest}[req.task](req)
        return 0
    except RequestError as exc:
        send({"event": "error", "message": str(exc)})
    except Exception as exc:  # noqa: BLE001 - details go to the server console, not to the page
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        send({"event": "error", "message": "Thuật toán gặp lỗi ngoài dự kiến. Xem cửa sổ máy chủ."})
    return 1


if __name__ == "__main__":
    code = main()
    sys.stderr.flush()
    os._exit(code)          # engine threads of a stopped search may still be running

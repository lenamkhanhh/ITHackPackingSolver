#!/usr/bin/env python
"""BOLT v3 hybrid: Rust lattice core + sparrow (patched spyrrow) warm-start squeeze. Same CLI as v3_wrapper.py.

    python experiments/lattice_bitgrid/v3_hybrid.py INPUT OUTPUT --budget 300 --seed 42 --mode auto --tilt 0
        [--events PATH] [--threads 3] [--phase-a-s 40] [--phase-b-s 25]

Phase A: `v3_wrapper.solve_file` on the real sheet -> graded n0, written to OUTPUT at once (always valid).
Phase B: the Rust binary on a longer and 1 mm narrower sheet (L_ext = L * (n0 + 1.6) / n0, W - 1; the slack in y
         lets sparrow accept the warm start) -> a layout with >= n0 + 1 complete kits, exact-valid on that sheet.
Phase C: kits 0..t-1 (t = n0 + 1) go to sparrow as a warm start (frozen `wallpaper_lib` tight-y squeeze, the same
         routine wp22 uses: continuous angles in Z, 0/180 in B, 0 in S), in chunks; each chunk starts from the
         previous result. When the length is <= L the layout is graded on the real input (checker + margin_audit
         + orientation); a valid result replaces OUTPUT, then one more kit (taken from the Phase B layout and put
         after the current end) is tried with the time left.
Frozen modules are only imported, never modified. Works in the repo layout and in the GHA pair payload (helpers at
the payload root, graders under frozen/, spyrrow under patched/). The env `V3_HYBRID_STRATEGIES` (default: the
caller's `V3_STRATEGIES`) selects the Rust strategies for Phase B.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
from typing import Any

T0 = time.monotonic()
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import v3_wrapper as w  # noqa: E402

REPO_ROOT = w.REPO_ROOT
LOCAL_PATCHED = Path(r"D:\.Code\ITHackPackingSolver\bench\work\runtime\patched")
RESERVE_S = 9.0          # kept free before the budget ends (final grading, write, exit); seq 4 hit 301.1 s with 6
SLP_REACH_MM = 25.0      # HiGHS SLP finisher when L < length <= L + this (frozen bolt_z300/slp_compact.py)
SWITCH_GAIN_MM = 20.0    # a warm start whose last chunk gained less than this ...
SWITCH_ABOVE_MM = 30.0   # ... while still this far above L is replaced by a fresh one (seq 5: 4/5 losses never switched)
HOPELESS_MM = 150.0      # after one chunk, a warm start still this far above L is replaced at once
SWITCH_BUILD_S = 15.0    # Rust time for a replacement warm start
# sparrow compression settings (copies of the frozen tile_v2 / trial_wallpaper constants; ablation env V3_HY_SQUEEZE)
SQUEEZE_BOLD = dict(expl_step=0.012, cmpr_strikes=3, cmpr_iters=18, cmpr_step0=0.008, cmpr_step1=0.00005,
                    cmpr_decay=0.82, cmpr_recover=2)
SQUEEZE_EXPLORE = dict(expl_step=0.012, cmpr_strikes=2, cmpr_iters=16, cmpr_step0=0.0012, cmpr_step1=0.00002,
                       cmpr_decay=0.80, cmpr_recover=2)


def env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


def squeeze_overrides(mode: str, on_track: int) -> dict | None:
    """None = tile_v2's default squeeze settings. 'bold' / 'explore' always; 'bold1' only for the first chunk of a
    warm start (big steps while far above L, the default fine steps after)."""
    if mode == "bold" or (mode == "bold1" and on_track == 0):
        return dict(SQUEEZE_BOLD)
    if mode == "explore":
        return dict(SQUEEZE_EXPLORE)
    return None
MIN_CHUNK_S = 8          # shortest sparrow call worth starting
CHUNK_S = 60             # one sparrow call; the next one warm-starts from its result


# --------------------------------------------------------------------------- imports of the frozen helpers
def setup_sparrow_paths() -> None:
    exp = REPO_ROOT / "experiments"
    first: list[Path] = []
    env = os.environ.get("V3_SPYRROW_DIR", "").strip()
    for p in ([Path(env)] if env else []) + [REPO_ROOT / "patched", REPO_ROOT / "patched_bigjump", LOCAL_PATCHED]:
        if (p / "spyrrow").is_dir():
            first.append(p)
            break
    frozen_dirs = [REPO_ROOT / "frozen", exp / "hybrid_v1" / "frozen"]
    for fz in frozen_dirs:
        for sub in ("checker", "solver", "vinh"):
            if (fz / sub).is_dir():
                first.append(fz / sub)
    later = [REPO_ROOT, exp / "wallpaper_router", exp / "bigjump_v3", exp / "periodic_x", exp / "bolt_z300"]
    for p in reversed(first):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    for p in later:
        if p.is_dir() and str(p) not in sys.path:
            sys.path.append(str(p))


# --------------------------------------------------------------------------- geometry glue
def placement_tuple(pl: dict, piece: Any) -> tuple[str, float, float, float]:
    """(piece_id, angle_deg, tx, ty) with world = R(angle) * local + t (spyrrow / tile_v2 convention)."""
    pid = pl["piece_id"]
    if "center" in pl:
        return pid, 0.0, float(pl["center"][0]), float(pl["center"][1])
    wv = [(float(x), float(y)) for x, y in pl["vertices"]]
    lv = [(float(x), float(y)) for x, y in piece.vertices]
    if len(wv) != len(lv):
        raise ValueError(f"{pid}: {len(wv)} world vs {len(lv)} local vertices")
    th = math.atan2(wv[1][1] - wv[0][1], wv[1][0] - wv[0][0]) - math.atan2(lv[1][1] - lv[0][1], lv[1][0] - lv[0][0])
    c, s = math.cos(th), math.sin(th)
    tx = wv[0][0] - (lv[0][0] * c - lv[0][1] * s)
    ty = wv[0][1] - (lv[0][0] * s + lv[0][1] * c)
    err = max(math.hypot(px * c - py * s + tx - qx, px * s + py * c + ty - qy) for (px, py), (qx, qy) in zip(lv, wv))
    if err > 1e-5:
        raise ValueError(f"{pid}: no rigid motion maps the local to the world vertices (err {err:.2e})")
    return pid, math.degrees(th) % 360.0, tx, ty


def right_end(pl: dict, pieces: dict) -> float:
    if "center" in pl:
        return float(pl["center"][0]) + float(pieces[pl["piece_id"]].radius)
    return max(float(x) for x, _ in pl["vertices"])


def left_end(pl: dict, pieces: dict) -> float:
    if "center" in pl:
        return float(pl["center"][0]) - float(pieces[pl["piece_id"]].radius)
    return min(float(x) for x, _ in pl["vertices"])


def bbox(pl: dict, pieces: dict) -> tuple[float, float, float, float]:
    if "center" in pl:
        r = float(pieces[pl["piece_id"]].radius)
        cx, cy = float(pl["center"][0]), float(pl["center"][1])
        return cx - r, cy - r, cx + r, cy + r
    xs = [float(x) for x, _ in pl["vertices"]]
    ys = [float(y) for _, y in pl["vertices"]]
    return min(xs), min(ys), max(xs), max(ys)


def shelf_append(extra: list[dict], pieces: dict, x_start: float, height: float,
                 gap: float = 2.0) -> tuple[list[tuple[str, float, float, float]], float]:
    """Spyrrow tuples of `extra` (angles kept) stacked bottom-up in columns starting at x_start + gap, all inside
    [0, height] in y; returns (tuples, new right end). Boxes are `gap` apart, so the pieces never touch."""
    items = sorted(extra, key=lambda pl: -(bbox(pl, pieces)[3] - bbox(pl, pieces)[1]))
    out: list[tuple[str, float, float, float]] = []
    col_x, col_w, y = x_start + gap, 0.0, 0.0
    end = x_start
    for pl in items:
        x0, y0, x1, y1 = bbox(pl, pieces)
        bw, bh = x1 - x0, y1 - y0
        if y > 0.0 and y + bh > height:
            col_x, col_w, y = col_x + col_w + gap, 0.0, 0.0
        pid, ang, tx, ty = placement_tuple(pl, pieces[pl["piece_id"]])
        out.append((pid, ang, tx + (col_x - x0), ty + (y - y0)))
        end = max(end, col_x + bw)
        col_w = max(col_w, bw)
        y += bh + gap
    return out, end


def complete_kits(placements: list[dict], qty: dict[str, int]) -> list[int]:
    per: dict[int, Counter] = {}
    for pl in placements:
        per.setdefault(int(pl["set_id"]), Counter())[pl["piece_id"]] += 1
    return sorted(s for s, c in per.items() if all(c.get(k, 0) == q for k, q in qty.items()))


def run_rust(binary: Path, inp: Path, out: Path, *, budget_s: float, seed: int, mode: str, tilt: float,
             threads: int) -> dict[str, Any]:
    """The Rust binary with a 1 s safety margin (this process enforces the hard timeout). Never raises."""
    import subprocess

    cmd = [str(binary), str(inp), str(out), "--budget", f"{budget_s:.3f}", "--seed", str(int(seed)), "--mode", mode,
           "--tilt", str(float(tilt)), "--threads", str(int(threads)), "--safety", "1"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=budget_s + 5.0, check=False)
        return {"exit_code": p.returncode, "error": None if p.returncode == 0 else (p.stderr or "")[-300:]}
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"exit_code": None, "error": f"{type(exc).__name__}: {exc}"}


class Events:
    def __init__(self, path: Path | None):
        self.fh = open(path, "a", encoding="utf-8") if path else None

    def __call__(self, **kv: Any) -> None:
        if self.fh:
            kv["t"] = round(time.monotonic() - T0, 3)
            self.fh.write(json.dumps(kv) + "\n")
            self.fh.flush()


# --------------------------------------------------------------------------- main pipeline
def solve(inp: Path, out: Path, *, budget: float, seed: int, mode: str, tilt: float, events_path: Path | None,
          threads: int, phase_a_s: float, phase_b_s: float) -> dict[str, Any]:
    deadline = T0 + float(budget) - RESERVE_S
    ev = Events(events_path)
    # ablation knobs (GHA variants): V3_HY_PHASE_A_S, V3_HY_PHASE_B_S, V3_HY_CHUNK_S, V3_HY_SQUEEZE
    phase_a_s = env_float("V3_HY_PHASE_A_S", phase_a_s)
    phase_b_s = env_float("V3_HY_PHASE_B_S", phase_b_s)
    chunk_s = max(float(MIN_CHUNK_S), env_float("V3_HY_CHUNK_S", float(CHUNK_S)))
    sq_mode = os.environ.get("V3_HY_SQUEEZE", "default").strip().lower() or "default"
    # Phase A: the plain v3 run on the real sheet (graded and written; the fallback for everything below)
    a_ev = Path(str(events_path) + ".phase_a") if events_path else None
    summary = w.solve_file(inp, out, budget=min(phase_a_s, max(10.0, float(budget) - RESERVE_S)), seed=seed,
                           mode=mode, tilt=tilt, events=a_ev, threads=threads)
    summary["hybrid"] = hy = {"phase_a_n": summary.get("n", 0), "best_source": "v3", "chunks": [], "error": None,
                              "knobs": {"phase_a_s": phase_a_s, "phase_b_s": phase_b_s, "chunk_s": chunk_s,
                                        "squeeze": sq_mode}}
    best_n = int(summary.get("n") or 0)
    ev(event="phase_a", n=best_n)
    if best_n <= 0 or time.monotonic() > deadline - (phase_b_s + MIN_CHUNK_S):
        ev(event="done", n=best_n, best_next_len=None)
        return summary
    try:
        setup_sparrow_paths()
        from orientation import OrientationPolicy  # noqa: E402
        import tile_v2 as tv2  # noqa: E402
        from validate_layout import read_problem, validate_layout  # noqa: E402
        import wallpaper_lib as wl  # noqa: E402
        spy, can = tv2.init_spyrrow()
        if not can:
            raise RuntimeError("spyrrow build has no set_tuning (not the patched build)")
    except Exception as exc:  # noqa: BLE001
        hy["error"] = f"sparrow unavailable: {type(exc).__name__}: {exc}"
        ev(event="done", n=best_n, best_next_len=None, error=hy["error"])
        return summary

    g = w.load_graders()
    inp_data = g["load_json_text"](Path(inp).resolve().read_text(encoding="utf-8-sig"))
    mode_r = w.resolve_mode(inp_data, mode)
    rotated = float(inp_data["W"]) > float(inp_data["L"])
    base = w.rotate_instance_w_gt_l(inp_data) if rotated else inp_data
    L, W = float(base["L"]), float(base["W"])
    _l, _w, pieces = read_problem(base)
    qty = {k: int(p.quantity) for k, p in pieces.items()}
    policy = OrientationPolicy(mode=mode_r, tilt_deg=float(tilt))
    env_strat = os.environ.get("V3_HYBRID_STRATEGIES", "").strip()
    env_bin = os.environ.get("V3_RUST_BIN", "").strip()
    binary = Path(env_bin) if env_bin else w.DEFAULT_BINARY
    try:
        import slp_compact as slp  # noqa: E402  (needs highspy; optional finisher)
    except Exception:  # noqa: BLE001
        slp = None
    best_next = None

    def build_ext(target: int, s: int, extra: float, secs: float | None = None) -> tuple[list[dict], list[int], float]:
        """Phase B: Rust on a longer, 1 mm narrower sheet -> (placements, complete kit ids, L_ext).

        Circles are inflated to the circumscribed 32-gon radius that spyrrow uses for them (the same slack
        tile_v2.chain_to_placed_tuples adds), so the warm start is feasible for sparrow; centres stay valid
        for the true circles."""
        ext = json.loads(json.dumps(base))
        ext["L"] = round(min(L * 1.3, L * (target + 0.6 + extra) / max(1, target - 1)), 3)
        ext["W"] = W - 1.0
        for p in ext.get("pieces", []):
            if p.get("radius"):
                p["radius"] = round(float(p["radius"]) / math.cos(math.pi / 32.0) + 0.01, 6)
        with tempfile.TemporaryDirectory(prefix="v3hy_") as tmp:
            p_in, p_out = Path(tmp) / "ext_in.json", Path(tmp) / "ext_out.json"
            p_in.write_text(json.dumps(ext), encoding="utf-8")
            old = os.environ.get("V3_STRATEGIES")
            if env_strat:
                os.environ["V3_STRATEGIES"] = env_strat
            bud_b = max(4.0, min(secs if secs is not None else phase_b_s, deadline - time.monotonic() - MIN_CHUNK_S))
            info = run_rust(binary, p_in, p_out, budget_s=bud_b, seed=s, mode=mode_r, tilt=float(tilt),
                            threads=threads)
            if env_strat:
                if old is None:
                    os.environ.pop("V3_STRATEGIES", None)
                else:
                    os.environ["V3_STRATEGIES"] = old
            doc = json.loads(p_out.read_text(encoding="utf-8")) if p_out.is_file() else {"placements": []}
        pls = doc.get("placements", [])
        ks = complete_kits(pls, qty)
        ev(event="phase_b", target=target, ext_L=ext["L"], ext_kits=len(ks), error=info.get("error"))
        hy.setdefault("phase_b", []).append({"target": target, "ext_L": ext["L"], "kits": len(ks)})
        return pls, ks, float(ext["L"])

    def start_from(pls: list[dict], ks: list[int], target: int) -> tuple[list, float]:
        use = set(ks[:target])
        tup = [placement_tuple(pl, pieces[pl["piece_id"]]) for pl in pls if int(pl["set_id"]) in use]
        return tup, max(right_end(pl, pieces) for pl in pls if int(pl["set_id"]) in use)

    def synthetic_kit() -> list[dict]:
        """One kit, every piece at angle 0 (allowed in every mode), as placements for shelf_append."""
        out_pl = []
        for pid, p in pieces.items():
            for _ in range(int(p.quantity)):
                if p.radius:
                    r = float(p.radius)
                    out_pl.append({"piece_id": pid, "set_id": -1, "center": [r, r]})
                else:
                    out_pl.append({"piece_id": pid, "set_id": -1, "vertices": [list(v) for v in p.vertices]})
        return out_pl

    def adopt(layout: dict, length: float, src: str) -> bool:
        """Grade a normalized layout on the real input; write it when it is valid and has more kits."""
        nonlocal best_n
        doc = w.unrotate_output_w_gt_l(layout, float(inp_data["L"])) if rotated else layout
        res = w.grade(g, inp_data, doc, mode_r, float(tilt))
        if res["valid"] and res["margin_ok"] and res["ori_ok"] and res["n"] > best_n:
            w.atomic_write_json(out, doc)
            best_n = int(res["n"])
            summary.update(valid=True, margin_ok=True, ori_ok=True, ori_checked=res["ori_checked"], n=res["n"],
                           utilization=res["utilization"], min_gap_lb_mm=res["min_gap_lb_mm"])
            hy["best_source"] = src
            ev(event="improve", n=best_n, len=round(length, 2), src=src)
            return True
        hy["rejected"] = {kk: res[kk] for kk in ("valid", "margin_ok", "ori_ok", "n", "errors")}
        return False

    ext_pl, kits, _ext_l = build_ext(best_n + 1, seed + 1, 0.0)
    if len(kits) <= best_n:
        ev(event="done", n=best_n, best_next_len=None)
        return summary

    # Phase C: squeeze t = best_n + 1 kits toward L; SLP finisher near L; fresh warm start when a basin stalls
    t = best_n + 1
    cur, cur_len = start_from(ext_pl, kits, t)
    k = 0
    fails = 0
    on_track = 0          # chunks squeezed from the current warm start
    track = 1
    last_len = cur_len

    def next_kit() -> None:
        """After a success at t kits: append kit t + 1 (Phase B pieces if that layout has it, else angle-0 pieces)."""
        nonlocal cur, cur_len, t, on_track, last_len, best_next
        extra = [pl for pl in ext_pl if int(pl["set_id"]) == kits[t]] if len(kits) > t else synthetic_kit()
        add, cur_len = shelf_append(extra, pieces, cur_len, W - 1.0)
        cur = cur + add
        t += 1
        on_track, last_len, best_next = 0, cur_len, cur_len

    slp_tried_at = None   # length the SLP finisher last ran on (run it once per new near-miss)
    while True:
        left = deadline - time.monotonic()
        # the SLP finisher runs before the time check: it needs only a few seconds, and seq 6 lost 5 cases that
        # ended 5.6-24.2 mm above L after the last squeeze chunk
        if (slp is not None and L < cur_len <= L + SLP_REACH_MM and left > 4.0
                and (slp_tried_at is None or cur_len < slp_tried_at - 0.5)):
            slp_tried_at = cur_len
            try:
                s_tup, s_ext, s_st = slp.slp_compact_strip(cur, pieces, width=W, target_length=L,
                                                           allow_rotation=bool(getattr(policy, "continuous_allowed", False)),
                                                           max_iters=14, time_budget_s=max(1.5, min(5.0, left - 2.5)),
                                                           target_gap=1.0006, min_accept_gap=1.0003)
                ev(event="slp", t=t, before=round(cur_len, 2), after=round(float(s_ext), 2))
                hy["chunks"].append({"t": t, "slp": round(float(s_ext), 2)})
                if float(s_ext) < cur_len - 0.01:
                    lay, _, s_len, _ = tv2._layout_from_placed_tuples(s_tup, pieces)
                    if s_len <= L - 0.01 and adopt(lay, s_len, "slp"):
                        cur, cur_len = list(s_tup), float(s_len)
                        next_kit()
                        continue
            except Exception as exc:  # noqa: BLE001
                ev(event="slp_error", error=f"{type(exc).__name__}: {str(exc)[:200]}")
        left = deadline - time.monotonic()
        if left < MIN_CHUNK_S + 4:
            break
        sec = int(min(chunk_s if on_track == 0 else 0.75 * chunk_s, left - 4))
        counts = Counter(x[0] for x in cur)
        tile = wl.squeeze_placed_spyrrow_tight_y(spy, base, pieces, cur, cur_len, dict(counts), sets=t, seconds=sec,
                                                 seed=seed + 101 * (k + 1), workers=threads, policy=policy,
                                                 validate_fn=validate_layout, exploration_s=2 if on_track < 2 else 5,
                                                 custom_overrides=squeeze_overrides(sq_mode, on_track))
        k += 1
        if tile is None:
            fails += 1
            hy["chunks"].append({"t": t, "sec": sec, "len": None})
            ev(event="squeeze", t=t, sec=sec, len=None)
            if fails < 2:
                continue
            fails, on_track = 0, 99  # treat as a stalled basin: try a fresh warm start below
        else:
            fails = 0
            cur, cur_len = list(tile.placed[0]), float(tile.extent)
            best_next = cur_len if best_next is None else min(best_next, cur_len)
            hy["chunks"].append({"t": t, "sec": sec, "len": round(cur_len, 2), "track": track})
            ev(event="squeeze", t=t, sec=sec, len=round(cur_len, 2), track=track)
            if cur_len <= L - 0.01 and adopt(tile.variants[0], cur_len, "sparrow"):
                next_kit()
                continue
            gain = last_len - cur_len
            last_len = cur_len
            on_track += 1
            stalled = on_track >= 2 and gain < SWITCH_GAIN_MM and cur_len > L + SWITCH_ABOVE_MM
            hopeless = on_track >= 1 and cur_len > L + HOPELESS_MM
            if not (stalled or hopeless):
                continue
        # stalled: a fresh warm start (new Rust seed, a little more room) when enough time is left for it
        if deadline - time.monotonic() < SWITCH_BUILD_S + CHUNK_S + 10 or track >= 3:
            if on_track >= 99:
                break
            continue
        p2, k2, _ = build_ext(t, seed + 17 * track + 3, 0.15 * track, SWITCH_BUILD_S)
        track += 1
        if len(k2) >= t:
            ext_pl, kits = p2, k2
            cur, cur_len = start_from(ext_pl, kits, t)
            on_track, last_len = 0, cur_len
        elif on_track >= 99:
            break
    hy["best_next_len"] = None if best_next is None else round(best_next, 2)
    ev(event="done", n=best_n, best_next_len=hy["best_next_len"])
    summary["elapsed_s"] = round(time.monotonic() - T0, 3)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--budget", type=float, default=300.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--mode", default="auto", choices=["auto", "Z", "B", "S"])
    ap.add_argument("--tilt", type=float, default=0.0)
    ap.add_argument("--events", type=Path, default=None)
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--phase-a-s", type=float, default=40.0, help="budget of the plain v3 run (solver gets 10 s less)")
    ap.add_argument("--phase-b-s", type=float, default=25.0, help="Rust time for the N+1 layout on the longer sheet")
    a = ap.parse_args(argv)
    s = solve(a.input, a.output, budget=a.budget, seed=a.seed, mode=a.mode, tilt=a.tilt, events_path=a.events,
              threads=a.threads, phase_a_s=a.phase_a_s, phase_b_s=a.phase_b_s)
    print(json.dumps(s, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

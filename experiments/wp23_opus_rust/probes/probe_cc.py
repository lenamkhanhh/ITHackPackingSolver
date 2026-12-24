"""Local Go/No-Go probe for Spearhead 1 (Rust warm-start continuous-angle compactor). NOT a benchmark.

Every arm starts from the SAME feasible N+1 strip (dumped by `gen_strips.py`, optionally pre-stalled with
sparrow's own whole-strip squeeze) and gets the SAME seconds and workers:

  ctl_rescue          Phase 3.3 deep rescue of trial_wallpaper (razor within L+18 mm, explore beyond)
  ctl_razor           the same call, razor overrides always
  slp                 the Phase 4 HiGHS SLP finisher (given the same seconds, 40 iterations)
  cc1_smart_sparrow   Rust compactor: cheapest cut + sparrow sampler
  cc2_smart_local     Rust compactor: cheapest cut + continuous local (dx, dy, dθ) sampler
  cc3_random_local    Rust compactor: random cut + continuous local sampler
  cc4_random_sparrow  Rust compactor: random cut + sparrow sampler (sparrow-like control, mm steps)

Each output is graded with the unchanged checker (`checker.check`, at the true L when the strip fits,
else at its own length) and `safety.margin_audit(required=1.0001)`. One JSON line per (strip, arm, seed).

    python experiments/wp23_opus_rust/probes/probe_cc.py --spyrrow <dir> --seconds 20 --seeds 7 \
        --arms ctl_rescue cc2_smart_local --out <file.jsonl> <strip.json> ...
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CHECKER_SHA256 = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"
ALL_ARMS = (
    "ctl_rescue", "ctl_razor", "slp",
    "cc1_smart_sparrow", "cc2_smart_local", "cc3_random_local", "cc4_random_sparrow",
)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spyrrow", required=True)
    ap.add_argument("--seconds", type=int, default=20)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--seeds", type=int, nargs="+", default=[7])
    ap.add_argument("--arms", nargs="+", default=list(ALL_ARMS))
    ap.add_argument("--prestall", type=int, default=0, help="seconds of sparrow whole-strip squeeze before the arms (0 = off)")
    ap.add_argument("--prestall-rounds", type=int, default=2)
    ap.add_argument("--stall-out", default="", help="write the pre-stalled strips here (same file names)")
    ap.add_argument("--prestall-stop-mm", type=float, default=0.0, help="stop pre-stalling after a round gaining less than this")
    ap.add_argument("--prestall-seed", type=int, default=1000)
    ap.add_argument("--cc-extra", default="", help="extra cc overrides, e.g. 'cc_step0=1.0,cc_cuts=2'")
    ap.add_argument("--tag", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("strips", nargs="+")
    args = ap.parse_args()
    if not 5 <= args.seconds <= 30:
        raise SystemExit("Red Rule 4: probe arms are 5-30 s")
    if args.arms == ["none"]:
        args.arms = []
    for a in args.arms:
        if a not in ALL_ARMS:
            raise SystemExit(f"Unknown arm {a}")
    if sha(ROOT / "checker" / "checker.py") != CHECKER_SHA256:
        raise SystemExit("checker/checker.py SHA-256 mismatch")

    sys.path.insert(0, args.spyrrow)
    sys.path.insert(0, str(HERE.parent))
    import cc_lib  # noqa: E402  (adds experiments/* to sys.path)
    for sub in ("hybrid_v1/frozen/checker", "hybrid_v1/frozen/solver", "hybrid_v1/frozen/vinh"):
        sys.path.insert(0, str(ROOT / "experiments" / sub))
    sys.path.insert(0, str(ROOT / "checker"))
    sys.path.insert(0, str(ROOT / "solver"))
    import checker as checker_mod  # noqa: E402
    import safety  # noqa: E402
    import slp_compact as slp  # noqa: E402
    import tile_v2 as tv2  # noqa: E402
    from orientation import OrientationPolicy  # noqa: E402
    from validate_layout import read_problem, validate_layout  # noqa: E402

    spy, can_sq = tv2.init_spyrrow()
    if not can_sq:
        raise SystemExit("spyrrow build without set_tuning")
    extra: dict[str, float] = {}
    for kv in filter(None, args.cc_extra.split(",")):
        k, v = kv.split("=")
        extra[k.strip()] = float(v)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    stats_file = ROOT / "bench" / "work" / "wp23" / f"cc_stats_{os.getpid()}.jsonl"
    stats_file.parent.mkdir(parents=True, exist_ok=True)
    os.environ["WP23_CC_STATS"] = str(stats_file)
    policy = OrientationPolicy(mode="Z", tilt_deg=0.0)

    def grade(problem: dict[str, Any], pieces: dict[str, Any], tile: Any, length: float) -> dict[str, Any]:
        doc = tv2.combine_chain_to_contest([tile], [0.0], [0], pieces)
        fits = tile.extent <= length - tv2.EPSILON
        # the checker takes integer L: grade a too-long strip at the next whole mm above its extent
        lv = int(length) if fits else int(math.ceil(tile.extent + 0.01))
        prob_v = {**problem, "L": lv}
        verdict = checker_mod.check(prob_v, doc)
        audit = safety.margin_audit(prob_v, doc, required=1.0001)
        return {
            "fits_L": bool(fits),
            "graded_L": lv,
            "valid": bool(verdict.get("valid")),
            "n": int(verdict.get("n", 0)),
            "margin_ok": bool(audit.get("margin_ok")),
            "gap_lb": cc_lib.finite_or_none(audit.get("minimum_gap_lower_bound_mm"), 6),
        }

    def last_stats(before: int) -> dict[str, Any] | None:
        if not stats_file.is_file():
            return None
        lines = stats_file.read_text(encoding="utf-8").splitlines()
        return json.loads(lines[-1]) if len(lines) > before else None

    for strip_path in args.strips:
        sd = json.loads(Path(strip_path).read_text(encoding="utf-8"))
        case = Path(strip_path).stem.split("_s")[0]
        problem = json.loads((ROOT / "bench" / "data" / "dev" / f"{case}.json").read_text(encoding="utf-8-sig"))
        if sd.get("rotated"):
            raise SystemExit("rotated strips are not supported by this probe")
        length, width, pieces = read_problem(problem)
        placed = [(p[0], float(p[1]), float(p[2]), float(p[3])) for p in sd["placed"]]
        target_n = int(sd["target_n"])
        relief = float(sd.get("relief", 0.0))
        ext0 = cc_lib.tuples_extent(placed, pieces)

        stall_info = None
        if args.prestall > 0:
            cur_t, cur_ext, rounds = placed, ext0, []
            for r_idx in range(max(1, args.prestall_rounds)):
                sq = cc_lib.razor_squeeze(
                    spy, problem, pieces, cur_t, target_n=target_n, seconds=args.prestall, seed=args.prestall_seed + r_idx,
                    workers=args.workers, policy=policy, validate_fn=validate_layout, start_relief=relief,
                    length=length, force_razor=False,
                )
                if sq is not None and sq.extent < cur_ext - 0.02:
                    rounds.append(round(cur_ext - sq.extent, 3))
                    cur_t, cur_ext, relief = list(sq.placed[0]), sq.extent, sq.relief
                else:
                    rounds.append(0.0)
                if rounds[-1] < args.prestall_stop_mm:
                    break
            placed = cur_t
            stall_info = {"seconds": args.prestall, "rounds": rounds, "ext_before": round(ext0, 3), "ext_after": round(cur_ext, 3)}
            ext0 = cc_lib.tuples_extent(placed, pieces)
            if args.stall_out:
                sdir = Path(args.stall_out)
                sdir.mkdir(parents=True, exist_ok=True)
                stalled = {**sd, "extent": ext0, "relief": relief, "src": f"{sd.get('src')}+stall", "stall": stall_info,
                           "placed": [[p, a, x, y] for p, a, x, y in placed]}
                (sdir / Path(strip_path).name).write_text(json.dumps(stalled), encoding="utf-8")

        for seed in args.seeds:
            for arm in args.arms:
                t0 = time.monotonic()
                n_stats = len(stats_file.read_text(encoding="utf-8").splitlines()) if stats_file.is_file() else 0
                tile, err, slp_st = None, None, None
                try:
                    if arm in ("ctl_rescue", "ctl_razor"):
                        tile = cc_lib.razor_squeeze(
                            spy, problem, pieces, placed, target_n=target_n, seconds=args.seconds, seed=seed,
                            workers=args.workers, policy=policy, validate_fn=validate_layout, start_relief=relief,
                            length=length, force_razor=(arm == "ctl_razor"),
                        )
                    elif arm == "slp":
                        s_t, s_ext, slp_st = slp.slp_compact_strip(
                            placed, pieces, width=float(width), target_length=float(length), allow_rotation=True,
                            max_iters=40, time_budget_s=float(args.seconds), target_gap=1.0006, min_accept_gap=1.0003,
                        )
                        if s_ext < ext0 - 0.01:
                            tile = cc_lib.tile_from_tuples(
                                s_t, pieces, sets=target_n, width=float(width), allow_180_flip=True, relief=relief, tag="slp",
                            )
                    else:
                        tile = cc_lib.cc_compact(
                            spy, problem, pieces, placed, target_n=target_n, seconds=args.seconds, seed=seed,
                            workers=args.workers, policy=policy, validate_fn=validate_layout, start_relief=relief,
                            overrides=cc_lib.cc_overrides(arm, extra),
                        )
                except Exception as exc:  # noqa: BLE001 - record and continue
                    err = f"{type(exc).__name__}: {exc}"[:300]
                wall = time.monotonic() - t0
                row: dict[str, Any] = {
                    "tag": args.tag, "strip": Path(strip_path).name, "case": case, "target_n": target_n, "L": length,
                    "arm": arm, "seed": seed, "seconds": args.seconds, "workers": args.workers,
                    "extent_in": round(ext0, 3), "wall_s": round(wall, 2), "error": err, "prestall": stall_info,
                }
                if tile is not None:
                    row["extent_out"] = round(tile.extent, 3)
                    row["gain_mm"] = round(ext0 - tile.extent, 3)
                    row["never_longer"] = bool(tile.extent <= ext0 + 1e-6)
                    row.update(grade(problem, pieces, tile, length))
                else:
                    row.update(extent_out=round(ext0, 3), gain_mm=0.0, never_longer=True, returned=False)
                if arm.startswith("cc"):
                    row["cc_stats"] = last_stats(n_stats)
                    row["cc_overrides"] = cc_lib.cc_overrides(arm, extra)
                if slp_st is not None:
                    row["slp_stats"] = {k: slp_st[k] for k in list(slp_st)[:8]}
                with out.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row, default=str) + "\n")
                print(json.dumps({k: row.get(k) for k in ("strip", "arm", "seed", "extent_in", "extent_out", "gain_mm", "valid", "margin_ok", "fits_L", "wall_s", "error")}), flush=True)

    if sha(ROOT / "checker" / "checker.py") != CHECKER_SHA256:
        raise SystemExit("checker drift after probe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

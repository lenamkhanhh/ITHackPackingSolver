"""E3 - build-phase angle grid probe (Axis 2a) and grain-tilt probe (Axis 4).

Part Z: Mode Z discrete builds (flat k=guess, p1 k=k_p1, p2 k=k_p2; 3 threads in parallel) under
  Z0 = current grid (0/90/180/270 + MBR offset),
  Z1 = include_long_edge=True for every type (brief axis 2a),
  Z2 = current grid + (g - 3 deg, g + 3 deg) tilts for the 3 largest types only (G1 found the best pair
       angles sit within 5 deg of a grid angle on 28/31 families).
Part BS: Modes B and S flat builds (k=guess, seeds 1-3 in parallel) with tilt_deg 0, 1, 2.

Output: probes/out/E3.json (+ E3.md written by e3_summary.py). Measurement only, no solver changes.
Usage: python e3_angles.py [Z|BS|ALL] [seconds]
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass

from common import *  # noqa: E402,F401,F403

import bigjump_lib as bj  # noqa: E402
import tile_v2  # noqa: E402
import trial_wallpaper as tw  # noqa: E402
import unroll_periodic as up  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402


@dataclass(frozen=True)
class AugPolicy(OrientationPolicy):
    """Same as OrientationPolicy but with optional long-edge angles everywhere and extra build angles per type."""

    long_edge_all: bool = False
    extra: tuple = ()

    def spyrrow_build_orientations(self, pieces, *, include_long_edge: bool = False):
        out = super().spyrrow_build_orientations(pieces, include_long_edge=include_long_edge or self.long_edge_all)
        for pid, angs in dict(self.extra).items():
            base = out.get(pid)
            if base is None:
                continue
            merged: list[float] = []
            for a in sorted({round(float(x) % 360.0, 6) for x in list(base) + list(angs)}):
                if all(min(abs(a - b), 360.0 - abs(a - b)) > 0.5 for b in merged):
                    merged.append(a)
            out[pid] = merged
        return out


ZFAMS = ["set_000392", "set_000264", "set_000836"]
BSFAMS = ["set_000153", "set_000673", "set_000836"]
OUTP = os.path.join(OUT, "E3.json")


def fam_info(fam: str):
    fid, data, L, W, pieces = load(os.path.join(ROOT, "bench", "data", "dev", fam + ".json"))
    per_set = sum(p.quantity for p in pieces.values())
    sa = sum(p.area * p.quantity for p in pieces.values())
    ub = math.floor(L * W / sa + tile_v2.EPSILON)
    guess = max(1, min(ub, round(tile_v2.ITEMS_PER_TILE / max(1, per_set))))
    return data, L, W, pieces, per_set, sa, ub, guess


def counts_for(pieces, k):
    return {pid: p.quantity * k for pid, p in pieces.items()}


def run_z(secs: int, res: list) -> None:
    spy, _ = tile_v2.init_spyrrow()
    for fam in ZFAMS:
        data, L, W, pieces, per_set, sa, ub, guess = fam_info(fam)
        kp1 = tw.choose_p1_k(pieces, W, sa, per_set, ub)
        kp2 = bj.choose_p2_k(pieces, W, L, ub)
        k1 = kp1[0] if kp1 else None
        k2 = kp2[0] if kp2 else None
        base = OrientationPolicy("Z")
        top3 = sorted(pieces, key=lambda pid: -pieces[pid].area)[:3]
        extra = tuple(
            (pid, tuple(a + s for a in base.discrete_angles_for_polygon(pieces[pid].vertices) for s in (-3.0, 3.0)))
            for pid in top3
        )
        cfgs = {
            "Z0_grid": AugPolicy("Z"),
            "Z1_longedge": AugPolicy("Z", long_edge_all=True),
            "Z2_tilt3_top3": AugPolicy("Z", extra=extra),
        }
        for cname, pol in cfgs.items():
            n_ang = {pid: len(v) for pid, v in pol.spyrrow_build_orientations(pieces).items()}
            for seed in (1, 2):
                t0 = time.time()
                jobs = [
                    lambda: ("flat", tile_v2.build_tile_spyrrow(
                        spy, data, pieces, counts_for(pieces, guess), sets=guess, seconds=secs, seed=seed, workers=1,
                        policy=pol, validate_fn=validate_layout.validate_layout,
                        separation=tile_v2.SEPARATION_BUILD, tag="e3_flat")),
                ]
                if k1:
                    jobs.append(lambda: ("p1", up.build_periodic_tile_spyrrow(
                        spy, data, pieces, counts_for(pieces, k1), sets=k1, seconds=secs, seed=seed, workers=1,
                        policy=pol, tag="e3_p1")))
                if k2:
                    jobs.append(lambda: ("p2", bj.build_p2_tile_spyrrow(
                        spy, data, pieces, counts_for(pieces, k2), sets=k2, seconds=secs, seed=seed, workers=1,
                        policy=pol, tag="e3_p2")))
                out = tile_v2.run_parallel_jobs(jobs)
                row = dict(part="Z", family=fam, cfg=cname, seed=seed, secs=secs, guess=guess, k_p1=k1, k_p2=k2,
                           n_angles_top3=[n_ang[p] for p in top3], n_angles_mean=round(sum(n_ang.values()) / len(n_ang), 2))
                for item in out:
                    if not item:
                        continue
                    kind, t = item
                    if t is None:
                        row[kind] = None
                        continue
                    if kind == "flat":
                        row["flat"] = round(guess * sa / (t.extent * W), 5)
                    else:
                        row[kind] = round(t.sets * sa / (t.period * W), 5)
                res.append(row)
                print(fam, cname, seed, round(time.time() - t0, 1), "s", {k: row.get(k) for k in ("flat", "p1", "p2")}, flush=True)
                json.dump(res, open(OUTP, "w"), indent=1)


def run_bs(secs: int, res: list) -> None:
    """tilt 0 / tilt 2 deg, plus tilt 0 with 3x sampler intensity (deeper search per move)."""
    spy, _ = tile_v2.init_spyrrow()
    base_opts = dict(tile_v2.SPARROW_OPTIONS)
    for fam in BSFAMS:
        data, L, W, pieces, per_set, sa, ub, guess = fam_info(fam)
        for mode in ("B", "S"):
            for tilt, smul in ((0.0, 1), (2.0, 1), (0.0, 3)):
                opts = dict(base_opts)
                opts["n_container_samples"] = base_opts["n_container_samples"] * smul
                opts["n_focussed_samples"] = base_opts["n_focussed_samples"] * smul
                tile_v2.SPARROW_OPTIONS = opts
                pol = OrientationPolicy(mode, tilt_deg=tilt)
                t0 = time.time()
                jobs = [
                    (lambda sd=sd: tile_v2.build_tile_spyrrow(
                        spy, data, pieces, counts_for(pieces, guess), sets=guess, seconds=secs, seed=sd, workers=1,
                        policy=pol, validate_fn=validate_layout.validate_layout,
                        separation=tile_v2.SEPARATION_BUILD, tag="e3_bs"))
                    for sd in (1, 2, 3)
                ]
                tiles = tile_v2.run_parallel_jobs(jobs)
                dens = [round(guess * sa / (t.extent * W), 5) if t is not None else None for t in tiles]
                res.append(dict(part="BS", family=fam, mode=mode, tilt=tilt, samples_mult=smul, secs=secs, k=guess,
                                dens=dens,
                                n_angles=len(pol.discrete_angles_for_polygon(next(iter(pieces.values())).vertices))))
                print(fam, mode, tilt, smul, round(time.time() - t0, 1), "s", dens, flush=True)
                json.dump(res, open(OUTP, "w"), indent=1)
    tile_v2.SPARROW_OPTIONS = base_opts


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "ALL"
    secs = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    res: list = json.load(open(OUTP)) if os.path.isfile(OUTP) else []
    if part in ("Z", "ALL"):
        run_z(secs, res)
    if part in ("BS", "ALL"):
        run_bs(secs, res)

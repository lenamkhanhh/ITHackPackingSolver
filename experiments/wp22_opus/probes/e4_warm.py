"""E4 - can a wall (p1/p2) scout be checkpointed at 30 s and continued warm without losing density?

Pre-check for the "scout-and-yield" router idea (axis 3 + axis 4): if a 30 s cold build + 35 s warm
squeeze (exploration on) reaches the density of one 65 s cold build, Phase 1A can stop unpromising
wall scouts at 30 s and give those CPUs back to Flat, without hurting the families where the wall wins.

Per family and seed, six single-thread jobs run in parallel (Mode Z):
  p1_cold65, p1_30+warm35, p2_cold65, p2_30+warm35, flat_cold65, flat_30+warm35.
The 30 s checkpoint densities are recorded too (is the 30 s ranking wall-vs-flat the same at 65 s?).
Output: probes/out/E4.json. Measurement only.
"""
from __future__ import annotations

import sys
import time

from common import *  # noqa: E402,F401,F403

import bigjump_lib as bj  # noqa: E402
import tile_v2  # noqa: E402
import trial_wallpaper as tw  # noqa: E402
import unroll_periodic as up  # noqa: E402
from orientation import OrientationPolicy  # noqa: E402

FAMS = ["set_000153", "set_000836", "set_000465"]
OUTP = os.path.join(OUT, "E4.json")
SCOUT, WARM, COLD = 30, 35, 65
EXPL = 20


class DiscSqueezePolicy(OrientationPolicy):
    """Mode Z policy whose warm squeeze keeps the discrete build grid (apples-to-apples with a cold build;
    both routes would get the same continuous Phase 1B squeeze afterwards)."""

    def spyrrow_squeeze_orientations(self, pieces):
        return self.spyrrow_build_orientations(pieces)


def main() -> None:
    spy, _ = tile_v2.init_spyrrow()
    res = json.load(open(OUTP)) if os.path.isfile(OUTP) else []
    pol = DiscSqueezePolicy("Z")
    for fam in FAMS:
        _, data, L, W, pieces = load(os.path.join(ROOT, "bench", "data", "dev", fam + ".json"))
        per_set = sum(p.quantity for p in pieces.values())
        sa = sum(p.area * p.quantity for p in pieces.values())
        ub = math.floor(L * W / sa + tile_v2.EPSILON)
        guess = max(1, min(ub, round(tile_v2.ITEMS_PER_TILE / max(1, per_set))))
        k1 = tw.choose_p1_k(pieces, W, sa, per_set, ub)[0]
        k2 = bj.choose_p2_k(pieces, W, L, ub)[0]
        eng = tile_v2.ChainEngine(seam=tile_v2.SEAM)

        def wrho(pt):
            return None if pt is None else pt.sets * sa / (pt.period * W)

        def frho(t):
            return None if t is None else t.sets * sa / (eng.self_pitch(t) * W)

        for seed in (11, 12):
            cnt = lambda k: {pid: p.quantity * k for pid, p in pieces.items()}  # noqa: E731

            def p_cold(sym):
                bfn = up.build_periodic_tile_spyrrow if sym == "p1" else bj.build_p2_tile_spyrrow
                k = k1 if sym == "p1" else k2
                return {"cold65": wrho(bfn(spy, data, pieces, cnt(k), sets=k, seconds=COLD, seed=seed, workers=1, policy=pol, tag=f"e4_{sym}_c"))}

            def p_warm(sym):
                bfn = up.build_periodic_tile_spyrrow if sym == "p1" else bj.build_p2_tile_spyrrow
                sfn = up.squeeze_periodic_tile_spyrrow if sym == "p1" else bj.squeeze_p2_tile_spyrrow
                k = k1 if sym == "p1" else k2
                pt = bfn(spy, data, pieces, cnt(k), sets=k, seconds=SCOUT, seed=seed, workers=1, policy=pol, tag=f"e4_{sym}_s")
                out = {"scout30": wrho(pt)}
                if pt is not None:
                    sq = sfn(spy, data, pieces, pt, seconds=WARM, seed=seed + 100, workers=1, policy=pol, exploration_s=EXPL, tag=f"e4_{sym}_w")
                    out["warm65"] = max(v for v in (wrho(pt), wrho(sq)) if v is not None)
                return out

            def f_cold():
                t = tile_v2.build_tile_spyrrow(spy, data, pieces, cnt(guess), sets=guess, seconds=COLD, seed=seed, workers=1, policy=pol,
                                               validate_fn=validate_layout.validate_layout, separation=tile_v2.SEPARATION_BUILD, tag="e4_f_c")
                return {"cold65": frho(t)}

            def f_warm():
                t = tile_v2.build_tile_spyrrow(spy, data, pieces, cnt(guess), sets=guess, seconds=SCOUT, seed=seed, workers=1, policy=pol,
                                               validate_fn=validate_layout.validate_layout, separation=tile_v2.SEPARATION_BUILD, tag="e4_f_s")
                out = {"scout30": frho(t)}
                if t is not None:
                    sq = tile_v2.squeeze_placed_spyrrow(spy, data, pieces, t.placed[0], t.extent, t.counts, sets=guess, seconds=WARM, seed=seed + 100,
                                                        workers=1, policy=pol, validate_fn=validate_layout.validate_layout, start_relief=t.relief,
                                                        exploration_s=EXPL, tag="e4_f_w")
                    out["warm65"] = max(v for v in (frho(t), frho(sq)) if v is not None)
                return out

            t0 = time.time()
            jobs = [lambda: p_cold("p1"), lambda: p_warm("p1"), lambda: p_cold("p2"), lambda: p_warm("p2"), f_cold, f_warm]
            names = ["p1_cold", "p1_warm", "p2_cold", "p2_warm", "flat_cold", "flat_warm"]
            out = tile_v2.run_parallel_jobs(jobs)
            row = {"family": fam, "seed": seed, "k_p1": k1, "k_p2": k2, "guess": guess}
            for n, o in zip(names, out):
                for kk, v in (o or {}).items():
                    row[f"{n}_{kk}"] = None if v is None else round(v, 5)
            res.append(row)
            print(fam, seed, round(time.time() - t0, 1), "s", row, flush=True)
            json.dump(res, open(OUTP, "w"), indent=1)


if __name__ == "__main__":
    main()

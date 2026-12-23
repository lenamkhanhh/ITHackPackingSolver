"""Paired GitHub Actions POC runner: Flat-Wall spyrrow (Arm A) vs Exact 3-Copy Periodic-X (Arm B).

Runs BOTH arms head-to-head on the exact same GitHub Actions runner, pinned to exact 3 CPUs,
with identical `k`, identical shared remainder tile (if `target_n % k > 0`), identical seed,
and identical budgets (`60s` discrete + `30s` continuous tile squeeze + `60s` end-cap/strip squeeze).

Usage (on GitHub Actions Linux runner):
    python -B -u poc_runner.py plan.json <job_id> <out_dir>
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
from typing import Any

CHECKER_SHA256 = "532d81a27883ace0de6dfa7bacf23809ef32b1f6211a7ba75dbbecee38270f2b"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def read_cpu_model() -> str:
    p = Path("/proc/cpuinfo")
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def verify_payload_hashes(root: Path) -> tuple[str, int]:
    manifest_path = root / "payload_hashes.json"
    if not manifest_path.is_file():
        raise RuntimeError("Missing payload_hashes.json in unpacked workspace")
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    checked = 0
    for rel, expected in manifest.items():
        p = root / rel
        if not p.is_file():
            raise RuntimeError(f"Missing frozen payload file: {rel}")
        actual = sha256_file(p)
        if actual != expected:
            raise RuntimeError(f"Payload SHA mismatch for {rel}: {actual} != {expected}")
        checked += 1
    return sha256_bytes(raw), checked


def write_output_hashes(out_dir: Path) -> None:
    hashes: dict[str, str] = {}
    for p in sorted(out_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(out_dir).as_posix()
        if rel in {"output_hashes.json", "process.log"}:
            continue
        hashes[rel] = sha256_file(p)
    (out_dir / "output_hashes.json").write_text(
        json.dumps(hashes, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def grade_layout(data: dict[str, Any], layout: dict[str, Any], extent: float, checker_check: Any, safety: Any) -> dict[str, Any]:
    # 1. Exact contest check at real L=6000
    v_real = checker_check(data, layout)
    real_valid = bool(v_real.get("valid", False))
    real_margin_ok = False
    real_gap_lb = None
    if real_valid:
        aud = safety.margin_audit(data, layout, required=1.0001)
        real_margin_ok = bool(aud.get("margin_ok", False))
        lb = aud.get("minimum_gap_lower_bound_mm")
        real_gap_lb = None if lb is None else round(float(lb), 6)

    # 2. Geometric validity check at relaxed length `ceil(extent) + 2` (verifies zero overlap + gap >= 1.0001)
    relaxed = {**data, "L": int(max(int(data["L"]), math.ceil(extent) + 2))}
    v_geo = checker_check(relaxed, layout)
    geo_valid = bool(v_geo.get("valid", False))
    geo_gap_lb = None
    geo_margin_ok = False
    if geo_valid:
        aud_g = safety.margin_audit(relaxed, layout, required=1.0001)
        geo_margin_ok = bool(aud_g.get("margin_ok", False))
        lb_g = aud_g.get("minimum_gap_lower_bound_mm")
        geo_gap_lb = None if lb_g is None else round(float(lb_g), 6)

    return {
        "fits_6000": bool(real_valid and real_margin_ok),
        "n_real": int(v_real.get("n", 0)) if (real_valid and real_margin_ok) else 0,
        "u_real_pct": round(float(v_real.get("utilization", 0.0)) * 100.0, 4) if (real_valid and real_margin_ok) else 0.0,
        "real_gap_lb_mm": real_gap_lb,
        "geo_valid": bool(geo_valid and geo_margin_ok),
        "geo_n": int(v_geo.get("n", 0)) if geo_valid else 0,
        "geo_gap_lb_mm": geo_gap_lb,
        "geo_errors": [str(e) for e in v_geo.get("errors", [])[:5]],
    }


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: python poc_runner.py <plan.json> <job_id> <out_dir>", file=sys.stderr)
        return 2

    if sys.platform != "linux" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("poc_runner.py must run on GitHub Actions Linux runners only")

    plan_path = Path(sys.argv[1]).resolve()
    job_id = sys.argv[2]
    out_dir = Path(sys.argv[3]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    root = Path.cwd().resolve()

    payload_sha, checked_files = verify_payload_hashes(root)
    checker_path = root / "frozen" / "checker" / "checker.py"
    if sha256_file(checker_path) != CHECKER_SHA256:
        raise RuntimeError("Checker SHA mismatch")

    # Import patched periodic spyrrow FIRST!
    patched_dir = root / "patched_periodic"
    if not patched_dir.is_dir():
        raise RuntimeError(f"Missing {patched_dir}; run build_spyrrow_periodic.sh first")
    sys.path[:0] = [
        str(patched_dir),
        str(root),
        str(root / "frozen" / "checker"),
        str(root / "frozen" / "solver"),
        str(root / "frozen" / "vinh"),
    ]

    from checker import check as checker_check, load_json_text  # noqa: E402
    import safety  # noqa: E402
    from validate_layout import read_problem, validate_layout  # noqa: E402
    from orientation import OrientationPolicy  # noqa: E402
    import tile_v2 as tv2  # noqa: E402
    import unroll_periodic as up  # noqa: E402

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan["checker"] != CHECKER_SHA256:
        raise RuntimeError("Plan checker hash mismatch")
    spec = next((x for x in plan["jobs"] if x["job"] == job_id), None)
    if spec is None:
        raise RuntimeError(f"Job {job_id!r} not found in {plan_path}")

    inp = root / "in" / f"{spec['case']}.json"
    if sha256_file(inp) != spec["sha256"]:
        raise RuntimeError(f"Input SHA mismatch for {spec['case']}")

    # Pin exact 3 CPUs
    cores = sorted(os.sched_getaffinity(0))[: int(plan["cpus"])]
    if len(cores) != 3:
        raise RuntimeError(f"Expected 3 CPUs, got {cores}")
    os.sched_setaffinity(0, cores)

    spyrrow_mod, can_squeeze = tv2.init_spyrrow()
    if not can_squeeze:
        raise RuntimeError("Patched spyrrow missing set_tuning")

    data = load_json_text(inp.read_text(encoding="utf-8-sig"))
    length, width, pieces = read_problem(data)
    set_area = sum(p.area * p.quantity for p in pieces.values())
    policy = OrientationPolicy(mode="Z")

    k = int(spec["k"])
    target_n = int(spec["target_n"])
    seed = int(spec["seed"])
    q = target_n // k
    rem = target_n % k
    disc_s = int(plan["disc_s"])
    sq_s = int(plan["tile_sq_s"])
    endcap_s = int(plan["endcap_s"])
    counts_k = {pid: p.quantity * k for pid, p in pieces.items()}

    print(
        f"[poc_runner] job={job_id} case={spec['case']} target_n={target_n} (best={spec['best_n']}) "
        f"k={k} q={q} rem={rem} order={spec['order']} disc={disc_s}s sq={sq_s}s endcap={endcap_s}s",
        flush=True,
    )

    # Shared remainder tile (if target_n % k != 0) — identical for both Arm A and Arm B!
    rem_tile = None
    rem_info: dict[str, Any] = {"rem": rem}
    if rem > 0:
        counts_r = {pid: p.quantity * rem for pid, p in pieces.items()}
        t_r0 = time.monotonic()
        rt_disc = tv2.build_tile_spyrrow(
            spyrrow_mod,
            data,
            pieces,
            counts_r,
            sets=rem,
            seconds=20,
            seed=seed + 901,
            workers=3,
            policy=policy,
            validate_fn=validate_layout,
            tag=f"shared_rem{rem}",
        )
        if rt_disc is None:
            raise RuntimeError(f"Failed to build shared remainder tile rem={rem}")
        rt_sq = tv2.squeeze_placed_spyrrow(
            spyrrow_mod,
            data,
            pieces,
            rt_disc.placed[0],
            rt_disc.extent,
            counts_r,
            sets=rem,
            seconds=10,
            seed=seed + 902,
            workers=3,
            policy=policy,
            validate_fn=validate_layout,
            tag=f"shared_rem{rem}_sq",
        )
        rem_tile = rt_sq if (rt_sq is not None and rt_sq.extent < rt_disc.extent) else rt_disc
        rem_info = {
            "rem": rem,
            "disc_ext_mm": round(rt_disc.extent, 2),
            "final_ext_mm": round(rem_tile.extent, 2),
            "wall_s": round(time.monotonic() - t_r0, 2),
        }
        print(f"[poc_runner] shared_rem={rem}: ext={rem_tile.extent:.2f} mm ({rem_info['wall_s']}s)", flush=True)

    chain = tv2.ChainEngine(seam=tv2.SEAM)

    def run_arm_flat() -> dict[str, Any]:
        t0 = time.monotonic()
        # 3 parallel 1-CPU seeds (identical wall time `disc_s`, eliminates single-seed variance!)
        flat_cands = tv2.run_parallel_jobs([
            (lambda s_off=i: tv2.build_tile_spyrrow(
                spyrrow_mod,
                data,
                pieces,
                counts_k,
                sets=k,
                seconds=disc_s,
                seed=seed + s_off * 1009,
                workers=1,
                policy=policy,
                validate_fn=validate_layout,
                tag=f"flat_k{k}_s{s_off}",
            ))
            for i in range(3)
        ])
        valid_flat = [t for t in flat_cands if t is not None]
        if not valid_flat:
            return {"ok": False, "error": "flat_disc_failed"}
        t_disc = min(valid_flat, key=lambda t: chain.self_pitch(t))
        pitch_disc = chain.self_pitch(t_disc)
        rho_disc = (k * set_area) / (pitch_disc * width)

        t_sq = tv2.squeeze_placed_spyrrow(
            spyrrow_mod,
            data,
            pieces,
            t_disc.placed[0],
            t_disc.extent,
            counts_k,
            sets=k,
            seconds=sq_s,
            seed=seed + 101,
            workers=3,
            policy=policy,
            validate_fn=validate_layout,
            tag=f"flat_k{k}_sq",
        )
        best_t = t_sq if (t_sq is not None and chain.self_pitch(t_sq) < pitch_disc) else t_disc
        pitch_sq = chain.self_pitch(best_t)
        rho_sq = (k * set_area) / (pitch_sq * width)

        # Chain q copies + optional rem_tile via optimal Viterbi DP (both ends if rem > 0)
        seqs = [[best_t] * q] if rem == 0 else [[best_t] * q + [rem_tile], [rem_tile] + [best_t] * q]
        best_init = None
        for seq in seqs:
            l_seq, offs, vars_ = chain.build_sequence(seq)
            if best_init is None or l_seq < best_init[0]:
                best_init = (l_seq, seq, offs, vars_)
        assert best_init is not None
        init_len, seq_t, seq_o, seq_v = best_init
        flat_placed, flat_ext = tv2.chain_to_placed_tuples(seq_t, seq_o, seq_v, pieces, add_circle_slack=True)
        init_layout, norm_p, norm_ext, _ = tv2._layout_from_placed_tuples(flat_placed, pieces)
        init_tile = tv2.Tile(
            sets=target_n,
            extent=norm_ext,
            layout=init_layout,
            pieces=pieces,
            width=width,
            placed_tuples=norm_p,
            allow_180_flip=policy.allow_180_flip,
            tag="flat_init",
            relief=max(t.relief for t in seq_t),
        )

        final_tile, trace = up.flatten_endcaps_and_squeeze(
            spyrrow_mod,
            data,
            pieces,
            init_tile,
            target_n=target_n,
            seconds=endcap_s,
            workers=3,
            seed=seed + 201,
            policy=policy,
            validate_fn=validate_layout,
        )
        verdict = grade_layout(data, final_tile.variants[0], final_tile.extent, checker_check, safety)
        (out_dir / "flat_solution.json").write_text(
            json.dumps(final_tile.variants[0], separators=(",", ":")), encoding="utf-8"
        )
        res = {
            "ok": True,
            "wall_s": round(time.monotonic() - t0, 2),
            "disc_extent_mm": round(t_disc.extent, 3),
            "disc_pitch_mm": round(pitch_disc, 3),
            "disc_rho_pct": round(rho_disc * 100.0, 4),
            "sq_extent_mm": round(best_t.extent, 3),
            "sq_pitch_mm": round(pitch_sq, 3),
            "sq_rho_pct": round(rho_sq * 100.0, 4),
            "init_strip_len_mm": round(init_len, 3),
            "final_strip_len_mm": round(final_tile.extent, 3),
            "strip_squeeze_gain_mm": round(init_len - final_tile.extent, 3),
            "trace": trace,
            "grade": verdict,
        }
        print(
            f"[FLAT] rho_disc={res['disc_rho_pct']:.2f}% -> rho_sq={res['sq_rho_pct']:.2f}% "
            f"| L: {res['init_strip_len_mm']:.1f} -> {res['final_strip_len_mm']:.1f} mm "
            f"| fits_6000={verdict['fits_6000']} geo_ok={verdict['geo_valid']}",
            flush=True,
        )
        return res

    def run_arm_periodic() -> dict[str, Any]:
        t0 = time.monotonic()
        # 3 parallel 1-CPU seeds (identical wall time `disc_s` to Flat-Wall!)
        per_cands = tv2.run_parallel_jobs([
            (lambda s_off=i: up.build_periodic_tile_spyrrow(
                spyrrow_mod,
                data,
                pieces,
                counts_k,
                sets=k,
                seconds=disc_s,
                seed=seed + s_off * 1009,
                workers=1,
                policy=policy,
                tag=f"per_k{k}_s{s_off}",
            ))
            for i in range(3)
        ])
        valid_per = [t for t in per_cands if t is not None]
        if not valid_per:
            return {"ok": False, "error": "periodic_disc_failed"}
        p_disc = min(valid_per, key=lambda t: t.period)
        rho_disc = (k * set_area) / (p_disc.period * width)

        p_sq = up.squeeze_periodic_tile_spyrrow(
            spyrrow_mod,
            data,
            pieces,
            p_disc,
            seconds=sq_s,
            seed=seed + 101,
            workers=3,
            policy=policy,
            tag=f"per_k{k}_sq",
        )
        best_p = p_sq if (p_sq is not None and p_sq.period < p_disc.period) else p_disc
        rho_sq = (k * set_area) / (best_p.period * width)

        init_tile, unroll_info = up.unroll_to_target_tile(
            best_p,
            pieces,
            target_n=target_n,
            policy=policy,
            rem_tile=rem_tile,
        )
        copies = unroll_info.pop("copies", None)
        init_len = float(init_tile.extent)

        # Stage 4: Pinned-Core Parallel End-Cap Flattening (if q >= 4 and budget allows!)
        pin_cap_s = int(plan.get("pin_cap_s", 0))
        pinned_info: dict[str, Any] = {"skipped": True}
        cur_tile = init_tile
        rem_strip_s = endcap_s
        if pin_cap_s >= 6 and copies is not None and len(copies) >= 4:
            t_p0 = time.monotonic()
            pin_tile, pinned_info = up.pinned_core_endcap_flatten(
                spyrrow_mod,
                data,
                pieces,
                best_p,
                copies,
                target_n=target_n,
                seconds=pin_cap_s,
                workers=3,
                seed=seed + 151,
                policy=policy,
                validate_fn=validate_layout,
                rem_tile=rem_tile,
            )
            pinned_info["wall_s"] = round(time.monotonic() - t_p0, 2)
            rem_strip_s = max(12, endcap_s - pin_cap_s)
            if pin_tile is not None and pin_tile.extent < cur_tile.extent - 0.02:
                print(
                    f"[PIN-CAP] {cur_tile.extent:.1f} -> {pin_tile.extent:.1f} mm "
                    f"(gain={cur_tile.extent - pin_tile.extent:.1f} mm, "
                    f"L={pinned_info.get('left', {}).get('gain_mm')}, "
                    f"R={pinned_info.get('right', {}).get('gain_mm')})",
                    flush=True,
                )
                cur_tile = pin_tile
            else:
                print(f"[PIN-CAP] no improvement or fallback: {pinned_info}", flush=True)

        final_tile, trace = up.flatten_endcaps_and_squeeze(
            spyrrow_mod,
            data,
            pieces,
            cur_tile,
            target_n=target_n,
            seconds=rem_strip_s,
            workers=3,
            seed=seed + 201,
            policy=policy,
            validate_fn=validate_layout,
        )
        verdict = grade_layout(data, final_tile.variants[0], final_tile.extent, checker_check, safety)
        (out_dir / "periodic_solution.json").write_text(
            json.dumps(final_tile.variants[0], separators=(",", ":")), encoding="utf-8"
        )
        res = {
            "ok": True,
            "wall_s": round(time.monotonic() - t0, 2),
            "disc_period_mm": round(p_disc.period, 3),
            "disc_rho_pct": round(rho_disc * 100.0, 4),
            "disc_3copy_gap_mm": round(p_disc.min_gap_3copy_mm, 5),
            "sq_period_mm": round(best_p.period, 3),
            "sq_rho_pct": round(rho_sq * 100.0, 4),
            "sq_3copy_gap_mm": round(best_p.min_gap_3copy_mm, 5),
            "unroll_info": unroll_info,
            "pinned_cap_info": pinned_info,
            "init_strip_len_mm": round(init_len, 3),
            "post_pincap_len_mm": round(cur_tile.extent, 3),
            "final_strip_len_mm": round(final_tile.extent, 3),
            "strip_squeeze_gain_mm": round(init_len - final_tile.extent, 3),
            "trace": trace,
            "grade": verdict,
        }
        print(
            f"[PERX] rho_disc={res['disc_rho_pct']:.2f}% -> rho_sq={res['sq_rho_pct']:.2f}% "
            f"| ovh={unroll_info['overhang_mm']:.1f} mm | L: {res['init_strip_len_mm']:.1f} -> {res['final_strip_len_mm']:.1f} mm "
            f"| fits_6000={verdict['fits_6000']} geo_ok={verdict['geo_valid']}",
            flush=True,
        )
        return res

    row: dict[str, Any] = {
        "job": job_id,
        "spec": spec,
        "checker": CHECKER_SHA256,
        "payload_sha": payload_sha,
        "verified_payload_files": checked_files,
        "cores": cores,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "repo": os.environ.get("GITHUB_REPOSITORY"),
        "cpu": read_cpu_model(),
        "rem_info": rem_info,
    }

    for arm in spec["order"]:
        row[arm] = run_arm_flat() if arm == "flat" else run_arm_periodic()

    if row["flat"].get("ok") and row["periodic"].get("ok"):
        row["delta"] = {
            "rho_disc_pp": round(row["periodic"]["disc_rho_pct"] - row["flat"]["disc_rho_pct"], 4),
            "rho_sq_pp": round(row["periodic"]["sq_rho_pct"] - row["flat"]["sq_rho_pct"], 4),
            "init_len_mm": round(row["periodic"]["init_strip_len_mm"] - row["flat"]["init_strip_len_mm"], 3),
            "final_len_mm": round(row["periodic"]["final_strip_len_mm"] - row["flat"]["final_strip_len_mm"], 3),
            "flat_fits_6000": bool(row["flat"]["grade"]["fits_6000"]),
            "periodic_fits_6000": bool(row["periodic"]["grade"]["fits_6000"]),
        }

    (out_dir / "poc.json").write_text(json.dumps(row, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    write_output_hashes(out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

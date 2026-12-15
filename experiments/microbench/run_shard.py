"""Run one shard of the E1/E2 density microbench using the compiled Sparrow binary."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Any

try:
    from experiments.microbench.make_instance import (
        MIN_ITEM_SEPARATION,
        build_sparrow_instance,
        compute_kit_area,
    )
    from experiments.microbench.measure import measure_solution
    from experiments.microbench.pair_init import build_pair_init_solution
except ImportError:
    from make_instance import (  # type: ignore[no-redef]
        MIN_ITEM_SEPARATION,
        build_sparrow_instance,
        compute_kit_area,
    )
    from measure import measure_solution  # type: ignore[no-redef]
    from pair_init import build_pair_init_solution  # type: ignore[no-redef]

SEEDS = (1, 2)
K_VALUES = (1, 2, 4, 8)
WORKERS = 3


def split_time(total_t: int) -> tuple[int, int]:
    """Return (E, C) where E = round(0.8 * T) and C = T - E."""
    explore = int(round(0.8 * total_t))
    compress = int(total_t) - explore
    return explore, compress


def load_cases(cases_file: Path) -> list[str]:
    return [line.strip() for line in cases_file.read_text(encoding="utf-8").splitlines() if line.strip()]


def select_shard_cases(cases: list[str], shard: int, shards: int) -> list[str]:
    if not (0 <= shard < shards):
        raise ValueError(f"Invalid shard {shard} for shards={shards}")
    return [c for idx, c in enumerate(cases) if idx % shards == shard]


def run_one_sparrow(
    sparrow_bin: Path,
    case_id: str,
    case_data: dict[str, Any],
    exp: str,
    k: int,
    total_t: int,
    seed: int,
    payload: dict[str, Any],
    work_root: Path,
) -> dict[str, Any]:
    """Execute one Sparrow run in an isolated temp directory and return one rows.jsonl record."""
    inst_name = str(payload["name"])
    run_dir = work_root / f"{case_id}_{exp}_k{k}_s{seed}"
    if run_dir.exists():
        shutil.rmtree(run_dir, ignore_errors=True)
    run_dir.mkdir(parents=True, exist_ok=True)

    input_path = run_dir / "input.json"
    input_path.write_text(json.dumps(payload), encoding="utf-8")

    explore_s, compress_s = split_time(total_t)
    cmd = [
        str(sparrow_bin.resolve()),
        "-i",
        str(input_path.resolve()),
        "-e",
        str(explore_s),
        "-c",
        str(compress_s),
        "-s",
        str(seed),
        "--workers",
        str(WORKERS),
    ]

    kit_area = compute_kit_area(case_data)
    t0 = time.monotonic()
    sparrow_exit = -1
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(run_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=total_t + 180,
            check=False,
        )
        sparrow_exit = int(proc.returncode)
    except subprocess.TimeoutExpired:
        sparrow_exit = 124
    wall_s = time.monotonic() - t0

    valid = False
    lk: float | None = None
    density: float | None = None
    sol_path = run_dir / "output" / f"final_{inst_name}.json"

    if sparrow_exit == 0 and sol_path.exists():
        try:
            sol_data = json.loads(sol_path.read_text(encoding="utf-8"))
            measured = measure_solution(case_data, sol_data, k)
            valid = bool(measured["valid"])
            lk = measured["Lk"]
            density = measured["density"]
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] measure failed for {case_id} {exp} k={k} s={seed}: {exc}", file=sys.stderr)
            valid = False
    else:
        print(
            f"[WARN] sparrow failed for {case_id} {exp} k={k} s={seed}: rc={sparrow_exit}, sol_exists={sol_path.exists()}",
            file=sys.stderr,
        )

    shutil.rmtree(run_dir, ignore_errors=True)

    return {
        "case": case_id,
        "exp": exp,
        "k": int(k),
        "T": int(total_t),
        "seed": int(seed),
        "valid": bool(valid),
        "Lk": None if lk is None else round(float(lk), 6),
        "density": None if density is None else round(float(density), 8),
        "kit_area": round(float(kit_area), 6),
        "sparrow_exit": int(sparrow_exit),
        "wall_s": round(float(wall_s), 3),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sparrow", required=True, help="Path to compiled Sparrow binary")
    parser.add_argument("--cases-file", required=True, help="Path to CASES.txt")
    parser.add_argument("--data-dir", required=True, help="Path to bench/data/btc directory")
    parser.add_argument("--shard", type=int, required=True, help="0-based shard index")
    parser.add_argument("--shards", type=int, default=20, help="Total number of shards")
    parser.add_argument("--out", required=True, help="Output JSONL path for this shard")
    parser.add_argument("--work-dir", default=None, help="Working directory for temporary Sparrow runs")
    args = parser.parse_args()

    sparrow_bin = Path(args.sparrow)
    if not sparrow_bin.exists():
        raise FileNotFoundError(f"Sparrow binary not found: {sparrow_bin}")

    all_cases = load_cases(Path(args.cases_file))
    shard_cases = select_shard_cases(all_cases, args.shard, args.shards)
    data_dir = Path(args.data_dir)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    work_root = Path(args.work_dir) if args.work_dir else Path(f"_work_shard_{args.shard}")
    work_root.mkdir(parents=True, exist_ok=True)

    print(f"[SHARD {args.shard}/{args.shards}] cases={shard_cases} ({len(shard_cases)} cases)", flush=True)

    total_runs = len(shard_cases) * (len(K_VALUES) * 2 * len(SEEDS) + len(SEEDS))
    done = 0

    with out_path.open("w", encoding="utf-8") as fout:
        for case_id in shard_cases:
            case_path = data_dir / f"{case_id}.json"
            case_data = json.loads(case_path.read_text(encoding="utf-8-sig"))

            # Prebuild E1 instances per k
            e1_instances = {
                k: build_sparrow_instance(case_data, k, f"{case_id}_e1_k{k}", min_item_separation=MIN_ITEM_SEPARATION)
                for k in K_VALUES
            }

            # E1-fixed: k in {1,2,4,8}, T=30, seed in {1,2}
            for k in K_VALUES:
                for seed in SEEDS:
                    row = run_one_sparrow(
                        sparrow_bin, case_id, case_data, "E1-fixed", k, 30, seed, e1_instances[k], work_root
                    )
                    fout.write(json.dumps(row) + "\n")
                    fout.flush()
                    done += 1
                    print(
                        f"[{done}/{total_runs}] {case_id} E1-fixed k={k} s={seed} "
                        f"valid={row['valid']} d={row['density']} rc={row['sparrow_exit']} wall={row['wall_s']}s",
                        flush=True,
                    )

            # E1-scaled: k in {1,2,4,8}, T=8*k, seed in {1,2}
            for k in K_VALUES:
                t_scaled = 8 * k
                for seed in SEEDS:
                    row = run_one_sparrow(
                        sparrow_bin, case_id, case_data, "E1-scaled", k, t_scaled, seed, e1_instances[k], work_root
                    )
                    fout.write(json.dumps(row) + "\n")
                    fout.flush()
                    done += 1
                    print(
                        f"[{done}/{total_runs}] {case_id} E1-scaled k={k} T={t_scaled} s={seed} "
                        f"valid={row['valid']} d={row['density']} rc={row['sparrow_exit']} wall={row['wall_s']}s",
                        flush=True,
                    )

            # E2-pair: k=4, T=30, seed in {1,2}
            t_pair0 = time.monotonic()
            pair_payload = build_pair_init_solution(
                case_data, 4, f"{case_id}_e2_pair_k4", min_item_separation=MIN_ITEM_SEPARATION
            )
            print(
                f"[PAIR_INIT] {case_id} k=4 built in {time.monotonic() - t_pair0:.2f}s "
                f"(init_strip_width={pair_payload['solution']['strip_width']:.1f})",
                flush=True,
            )
            for seed in SEEDS:
                row = run_one_sparrow(
                    sparrow_bin, case_id, case_data, "E2-pair", 4, 30, seed, pair_payload, work_root
                )
                fout.write(json.dumps(row) + "\n")
                fout.flush()
                done += 1
                print(
                    f"[{done}/{total_runs}] {case_id} E2-pair k=4 s={seed} "
                    f"valid={row['valid']} d={row['density']} rc={row['sparrow_exit']} wall={row['wall_s']}s",
                    flush=True,
                )

    shutil.rmtree(work_root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

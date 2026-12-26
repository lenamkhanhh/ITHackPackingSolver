"""Benchmark sweep and ablations (owner: SA-6). SCAFFOLD STUB: keep the names and signatures.

    python -m finals_core.benchmark --profile demo_fast --modes one_way bundle_one_way free_180 \
        [--cases 228 9968 ...] [--jobs 2] [--ablation sep005|bundle_phase|single_size|no_feedback|stress] \
        --out finals_core/results/bench_<tag>.json

Every case is graded by finals_core.checker (strict). eta_all (statement 7) = sum order areas /
sum (W * fabric) over all cases.
"""
from __future__ import annotations


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())

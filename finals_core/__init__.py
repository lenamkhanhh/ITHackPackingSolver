"""finals_core: cutting-plan + marker-nesting engine for the IT Hackathon 2026 final round.

Layout (see docs/ARCHITECTURE.md):
    schema.py, checker.py          data model, exact I/O, strict checker, 8 KPIs
    cop/                           columns, surrogate, HiGHS MILP, strategies
    nesting/spyrrow_engine.py      spyrrow wrapper, cache; bundle_split.py
    nesting/lock_renest.py, compact_finisher.py, fallback.py
    pipeline.py, transparency.py   solve_order(), CLI, profiles, AI transparency
    benchmark.py                   sweeps and ablations
"""
__version__ = "0.1.0"

<!-- BENCH:HEADER:BEGIN (hand-written, kept by the generator) -->
# REPORT_BENCH: Gate 1 / Gate 2 benchmark

Hand-written part (edit freely; the generator keeps everything between the HEADER markers): conclusions for round 2,
caveats of the run (machine, time budgets, anything that was not run), and the commands that produced the tables.

- Status: PLACEHOLDER. No real sweep has been run yet (the harness was tested with a fake solver only).
- Gate 1 sweep: `python -m finals_core.benchmark --profile demo_fast --jobs 1` (then `--profile deep --tag deep`).
- Ablations: `python -m finals_core.benchmark --profile demo_fast --ablation all` (one result file per preset).
- Report: `python -m finals_core.benchmark report --inputs finals_core/results/bench_*.json`.
<!-- BENCH:HEADER:END -->

<!-- BENCH:GENERATED:BEGIN (rewritten by `python -m finals_core.benchmark report`) -->
_No result files were given._

<!-- BENCH:GENERATED:END -->

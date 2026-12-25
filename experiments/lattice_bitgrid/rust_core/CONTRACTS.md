# BOLT v3 core: module contracts and working rules

Spec: [`docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md`](../../../docs/CLAUDE_V3_LATTICE_BITGRID_E2E.md). Results: [`../REPORT_V3.md`](../REPORT_V3.md).

## Shared base (integration-owned, do not edit in a module task)

| File | What it gives |
|---|---|
| `src/geom.rs` | `V2`, `Aabb`, `Polygon`, `Circle`, `Shape`; exact distances (`shape_dist`, `separated`); exact sweeps (`pair_interval`, `sweep_intervals`, `first_contact`, `last_exit`, `merge_intervals`); `cos_sin_deg` (exact at quarter turns) |
| `src/layout.rs` | `Placed`, `Layout` (uniform-grid index): `add`, `remove`, `truncate`, `query`, `inside_sheet`, `can_place`, `min_gap`, `push_limit`, `max_x`, `self_check` |
| `src/instance.rs` | `Mode` (Z any, B {0,180}, S {0}, +-tilt), `Item`, `Instance` (`from_file`, `kit_area`, `per_set`, `ub`), `complete_sets`, `solution_value`, `write_atomic` |
| `src/main.rs` | CLI `lattice_bitgrid INPUT OUTPUT --budget --seed --mode auto|Z|B|S --tilt --events --threads --safety` |

If a module task finds a bug in a base file: work around it in your own module, write a failing test that
shows it, and describe it in your report. Only the geometry cross-validation task may change `geom.rs`.

## Gap constants (`geom.rs`)

| Constant | Value | Use |
|---|---|---|
| `GAP` | 1.006 mm | contact gap for every snap / lattice period |
| `GAP_BLOCK` | GAP - 2e-6 | motion blocking threshold (allows sliding along a GAP contact) |
| `GAP_VALID` | GAP - 1e-5 | static validity (`can_place`, `self_check`) |

checker.py needs 1.0 mm, `solver/safety.margin_audit` needs 1.0001 mm. Sheet borders need no gap.

## Poses and output

World shape = R(angle_deg) * local + pos, local = input vertices as given (circle centre at the origin).
Output: `{"placements": [{"set_id", "piece_id", "vertices"} | {"set_id", "piece_id", "center"}]}`, vertices
in input order. `solution_value` drops incomplete sets.

## Module contracts (signatures in each stub file)

| File | Task | Must provide |
|---|---|---|
| `src/lattice.rs` | lattice | `best_lattices`, `hex_lattice`, `Lattice::pose`, `bands`, `block_poses`; P1/P2/Hex as documented; every copy pair >= GAP (exact) |
| `src/bitgrid.rs` | bitgrid | `BitGrid` (`new`, `mark_shape`, `fits`, `candidates`), `rasterize`, `TwoLevel` (`new`, `mark`, `find`); conservative (sound) rasters |
| `src/snap.rs` | snap | `snap`, `snap_rotate`, `resolve`; results always pass `Layout::can_place` |
| `src/solver.rs` | solver | `solve` (baseline + strategy framework, threads, deadline, atomic best-so-far writes, events) |

## Rules for every task

1. Work only in your own git worktree and branch; commit there; do not push, merge or rebase.
2. Edit only the files your task owns (plus new files under your own paths). Never edit
   `checker/checker.py`, `solver/`, `experiments/hybrid_v1/`, `experiments/bolt_z300/`,
   `experiments/periodic_x/`, `experiments/bigjump_v3/`, `bench/splits/manifest.jsonl`, or `main`.
3. Never open `bench/data/val/` or `bench/data/locked/`. Development data: `bench/data/dev/` (DEV30 =
   `experiments/bolt_z300/build_configs.py::build_dev_plan`, import read-only), `bench/data/realgarment_v2/`,
   `bench/data/mini_garment/`, `RealGarment-100/`.
4. Local solver runs: at most 60 s each, no 300 s benchmark runs on this machine.
5. Numbers in reports go through `checker/checker.py` + `safety.margin_audit(required=1.0001)` (+ the B/S
   orientation check `experiments/wallpaper_router/bs_pair_runner.check_orientation_compliance`).
6. No secrets in files or logs.

## Environment (Windows host)

```powershell
$env:PATH = "$env:USERPROFILE\.cargo\bin;$env:PATH"   # cargo 1.100.1, toolchain stable-x86_64-pc-windows-gnu
$env:CARGO_BUILD_JOBS = "2"                           # several builds share the machine
cargo test --lib <module>          # from experiments/lattice_bitgrid/rust_core
cargo build --release              # binary: target/release/lattice_bitgrid(.exe)
D:\.Code\ITHackPackingSolver\.venv\Scripts\python.exe   # Python 3.12, numpy 2.3.5, shapely 2.1.2, matplotlib, pytest
```

Run heavy processes at BelowNormal priority with `OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1`.

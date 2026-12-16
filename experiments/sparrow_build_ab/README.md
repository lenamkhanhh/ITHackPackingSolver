# Sparrow build comparison

Base solver commit be1ceda6388eb3b1d0894c7768fe947a9a1e0ea8. Only native/parity_i1 binary bytes change in disposable Actions copies. Repo branch codex/sparrow-build-ab adds only experiments/sparrow_build_ab and results/sparrow_build_ab.

G is the exact stored glibc binary from fd8f502. M is the exact musl binary from be1ceda. P uses Rust and cargo-zigbuild targeting x86_64-unknown-linux-gnu.2.17 with Zig 0.13.0. MM uses the musl target and mimalloc 0.1.48 as global allocator. Both new builds use upstream 6186a79, the original Cargo.lock, combined.patch, tune_patch.py and parity_c4_patch.py. MM adds only mimalloc 0.1.48 and libmimalloc-sys 0.1.49 to the lock. P lock is unchanged. ABI evidence records toolchain versions. Historical G/M and new P/MM were not necessarily built with the same Rust compiler. This comparison evaluates deployable binaries and cannot isolate allocator causality from all compilation effects.

Cases are the 301st through 500th records in the 790-case list after sorting by case_index, using BTC790_FIX_ROWS.jsonl. This means zero-based indices 300–499. The loader asserts all 790 indices and rejects test_locked. Inputs remain encrypted in public Actions branches.

Each case runs G/M/P/MM sequentially on the same runner with three CPU affinity, seed 42, CLI budget 120 s and a hard process-group timeout at 120 s. Rotate order by case index modulo four. All variants use the same PS portable binary and other solver files. Pin BLAS/OMP/MKL threads to one for each process.

Microbenchmark uses the first ten cases in the selected 200, exactly the same k=2 input document for all variants, pad_warm, STEP3 tuning, three workers, seed 42. CLI exploration 16 s plus compression 3 s under a 20 s hard cap, allowing output I/O. Extract Sparrow's logged exploration evals/s and final width. Separator debug iteration counts may be unavailable in release builds, so null is retained instead of reporting zero work.

For the first two selected cases, also run P and MM on Ubuntu 20.04 with Python 3.12 and the same requirements.lock.txt. This includes a loader --help probe, solver result and the unchanged checker plus margin 1.0001. Portable PS remains fixed.

Execution from the private worktree uses Git, gh, Python and OpenSSL. No local native runs.
1. git fetch origin and create the isolated worktree from origin/main.
2. Set SPARROW_AB_OUT to a directory outside the checkout, SPARROW_AB_KEY to the existing artifact key file. python experiments/sparrow_build_ab/launch.py build publishes only a new codex/sparrow-ab-build branch on the primary geo-sweeps.
3. Wait for both builds. Set SPARROW_AB_BUILDRUN to its run ID, then python experiments/sparrow_build_ab/launch.py bench publishes six isolated codex/sparrow-ab-bench branches. New labels are required for another experiment, never rerun to select the best result.
4. python experiments/sparrow_build_ab/collect.py --status reads only these runs. Without --status it waits and downloads rows.
5. python -X utf8 experiments/sparrow_build_ab/summarize.py checks complete pairing and writes the report. Bootstrap resamples cases 10,000 times, seed 0, reports percentile CI for total kit differences.
6. Verify source syntax, ruff F/E9, git diff --check, protected-path diff and remote branch hash before reporting.

Six workflows each use max-parallel 6. Build ran before the solver measurement. Artifacts include only scalar measurements. New binaries and build evidence are encrypted in the build artifact with retention 30 days. Source edits and evaluations are committed only in their two authorized directories.

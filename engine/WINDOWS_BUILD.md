# Native spyrrow on a Windows machine without Visual Studio

`build_spyrrow_native_win.ps1` rebuilds the shipped wheel (spyrrow v0.10.0 commit 32a8866e, sparrow b8ef0331, jagua-rs 2.0.0,
`constructors.patch`, `-C target-cpu=x86-64-v3`, lto fat, codegen-units 1, `sparrow/simd`, `RUSTC_BOOTSTRAP=1`, panic=unwind)
for CPython 3.13 win_amd64, target `x86_64-pc-windows-msvc`, using `rust-lld` and the CRT/SDK libraries unpacked by `xwin`
(no Visual Studio, no admin rights). Build time about 1.5 min on 4 threads (CPUs 8-11, BelowNormal).

One-time setup used on this machine (all under `E:\r4rust`):

    rustup-init -y --default-host x86_64-pc-windows-msvc --profile minimal      # CARGO_HOME=E:\r4rust\cargo RUSTUP_HOME=E:\r4rust\rustup, rustc 1.101.0
    xwin --accept-license --cache-dir E:\r4rust\xwincache --arch x86_64 splat --output E:\r4rust\xwin   # xwin 0.10.0 from GitHub releases
    python -m venv E:\r4rust\mvenv ; E:\r4rust\mvenv\Scripts\pip install "maturin>=1.8,<2.0"

Build (`-ExecutionPolicy Bypass` is needed here):

    powershell -NoProfile -ExecutionPolicy Bypass -File engine\build_spyrrow_native_win.ps1 -Work E:\r4rust\spyrrow_build -Out E:\r4rust\dist_base
    # a modified sparrow (copy of the b8ef0331 checkout from cargo\git\checkouts) goes in through [patch]:
    ... -Work E:\r4rust\spyrrow_tail -Out E:\r4rust\dist_tail -SparrowDir E:\r4rust\sparrow_tail

`-Work` must be a spyrrow checkout at the pinned commit (the script clones + applies constructors.patch when the folder is new).

Checks (all pinned to CPUs 8-11, `engine/ab_engine.py`):

* Import from an extracted wheel through `FINALS_SPYRROW_DIR`: works (`engine_info()["module"]` points at the folder).
* Determinism, same seed, `max_evaluations=12e6`, 2 workers, 228 one_way and V3207-BLUE free_180 (S1 M1 L1 XL1), each run twice:
  my wheel and the shipped cp313 wheel give identical widths and identical layout checksums
  (228: width 3942.7861328125; V3207-BLUE: 2661.087158203125). Repeats of one wheel are identical too.
* Throughput, 228 one_way, 5 s, 2 workers, 6 seeds, sparrow evaluations per second: shipped 952 212, mine 945 930 (mine -0.7 %,
  run-to-run spread about 6 % per run because the CPUs are shared).
* The wheel is 665 907 bytes (shipped 667 244; different rustc, 1.101.0 against 1.100.1).

Note: runs limited by wall time are not repeatable (the same seed gives slightly different layouts); only `max_evaluations` runs are.

## Probes (sparrow variants, built with -SparrowDir; patches in engine/patches/, wheel of the tail variant in engine/variants/)

A/B: 10 s per nest, 2 workers, paired seeds, one nest at a time on CPUs 8-11, every layout through nest_marker (strict checker),
efficiency = nest_marker efficiency in %, paired delta = variant - unmodified build (`ab_stats.py`).

1. tail_disrupt (sparrow_tail_disrupt.patch): in disrupt_solution the first swapped item is the right-most (max bbox x_max) of 3
   uniform draws among the large items (K=1 is the original). Delta efficiency, pp: 9968 +0.127 se 0.084, 228 +0.091 se 0.049,
   V3207-BLUE +0.115 se 0.150 (n = 20 seeds each); pooled +0.111 se 0.058 (n = 60). About half the pairs are identical
   (no disruption happened inside 10 s); the effect is only possible in the other half.
2. clear_gravity (sparrow_clear_gravity.patch, the cheap half of M1 in PATCH_PLAN.md): a collision-free pose is scored by its
   bbox x_max instead of 0. 9968 -0.19 se 0.52, 228 -0.05 se 0.22, V3207-BLUE -0.11 se 0.20 (n = 12 each); pooled -0.12 se 0.19. No effect.

## Round 4, second pass (cp312 wheel, AVX-512 probe, partitioned separator)

**cp312 wheel.** `wheels/spyrrow-0.10.0-cp312-cp312-win_amd64.whl` (665 967 bytes, SHA-256 in `wheels/SHA256SUMS`) is the same recipe built with
`-Python D:\.Code\ITHackPackingSolver\.venv\Scripts\python.exe` (3.12.9). With that venv `engine_info()["module"]` is
`engine/native/cp312-fecf2cf4dc54/spyrrow/__init__.py`. Determinism (same seed, `max_evaluations=12e6`, 2 workers, seed 1, each run twice):
cp312 and cp313 wheels give identical widths and layout checksums (228 one_way 3940.967529296875, V3207-BLUE free_180 2627.65869140625).

**AVX-512 (x86-64-v4).** `build_spyrrow_native_win.ps1 -TargetCpu x86-64-v4` builds the variant (same code, wheel 661 574 bytes). Throughput,
sparrow evaluations per second, 2 workers, 5 s, 8 seeds, CPUs 8-11, v3 build of the same compiler against v4:
228 one_way v3 1 097 277 vs v4 1 054 032 (-3.9 %); V3207-BLUE free_180 v3 1 143 656 vs v4 1 163 494 (+1.7 %). Run-to-run spread is about 10 %, so v4 is
not faster (threshold was 8 %). No v4 wheel is shipped and `native_engine.py` is unchanged.

**M4, partitioned parallel separator pass** (`patches/sparrow_partition.patch`, wheel `variants/spyrrow-0.10.0-cp313-cp313-win_amd64.partition.whl`).
Colliding items sorted by x are cut into one contiguous chunk per worker, each worker moves only its chunk, the master replays the logs
(guard: keep the best single-worker state if the merged weighted loss is higher). Env switches read in `Separator::new`:
`SPARROW_PARTITION=0` (best-of-N, the original), `SPARROW_PARTITION_ITER_MULT` (iteration-limit multiplier), `SPARROW_PARTITION_WEIGHT_EVERY` (GLS weight update every k-th partitioned pass).
A/B = same binary, `SPARROW_PARTITION=0` against the variant (`ab_engine.py` accepts `dir|VAR=value` arms, `ab_stats2.py`).

Results (efficiency pp from nest_marker, strict checker, 2 workers, paired seeds, delta = variant - best-of-N, same binary):

| variant | 10 s | 20 s |
|---|---|---|
| partition, weights every pass, iter mult 1 | 9968 -0.92 se 0.39, 228 -0.28 se 0.34, V3207 -0.43 se 0.27 (n 20 each); pooled -0.545 se 0.195 (-2.8 se) | not run |
| + iter mult 2 | pooled -1.015 se 0.216 (n 60, -4.7 se) | not run |
| pm3: weights every 2nd pass, iter mult 1 | 9968 +0.15 se 0.49, 228 +0.14 se 0.35, V3207 +0.07 se 0.22 (n 20 each); pooled +0.121 se 0.211 (n 60, 0.6 se) | 9968 -0.59 se 0.67, 228 +0.46 se 0.47, V3207 +0.20 se 0.25 (n 10 each); pooled +0.024 se 0.287 (n 30) |
| pm4: weights every 2nd pass, iter mult 2 | screening only (n 12 on 9968, V3207): pooled -0.138 se 0.351 | not run |

Reading: the GLS weight update has to stay tied to the number of moves; updating weights after every half pass is what made the first version lose.
With that fixed the partitioned pass is neutral, so the doubled worker throughput does not turn into efficiency at 10-20 s. Not recommended; engine unchanged in the default build.

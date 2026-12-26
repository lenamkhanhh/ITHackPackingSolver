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

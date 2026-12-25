# GHA Feedback — `seq 1` (`v3lb-dev30-h2h-seq1`)

- **Status:** `GHA_FAILED` (1-line path bug in `v3_wrapper.py`; Rust build & GHA infra passed 100%!)
- **Wave:** `30/30` collected, `Q=0 R=0 C=30 F=0`, `6` core accounts (`5` jobs/account), total ~6 min!
- **Rust build on Linux (`ubuntu-24.04`):** **30/30 PASS**, `build_s` min **`7.5s`**, max **`11.9s`**, mean **`9.9s`** (`cargo 1.100.1`, NO `rustup` install needed!)
- **Baseline `wp22_final_z` (reference on DEV30 s42):** `30/30` valid, **`570` sets**, mean **`83.8542%`**, mean `wall = 280.3s`.
- **Branch `v3`:** `0/30` valid (`rc=1` in `0.16s` on every job — solver binary was never even launched).

## Exact Root Cause (1-line fix!)

Traceback from `h2h_v3__set_000056_42/trial/stdout.log`:
```text
File "/home/runner/work/geo-sweeps/geo-sweeps/experiments/lattice_bitgrid/v3_wrapper.py", line 233, in solve_file
    g = load_graders()
File "/home/runner/work/geo-sweeps/geo-sweeps/experiments/lattice_bitgrid/v3_wrapper.py", line 144, in load_graders
    spec.loader.exec_module(mod)
FileNotFoundError: [Errno 2] No such file or directory: '/home/runner/work/geo-sweeps/geo-sweeps/experiments/wallpaper_router/bs_pair_runner.py'
```

**Why:** In the flat GHA payload, `bs_pair_runner.py` sits at `<payload_root>/bs_pair_runner.py` (`PYTHONPATH` root), NOT at `<payload_root>/experiments/wallpaper_router/bs_pair_runner.py`.

**Exact fix:**
1. In `v3_wrapper.py:load_graders()`: check both `<repo_root>/experiments/wallpaper_router/bs_pair_runner.py` AND `<payload_root>/bs_pair_runner.py` (or `import bs_pair_runner` directly when on `sys.path`). Also double-check any other repo-relative paths in `v3_wrapper.py` (e.g., `checker`, `safety`, `validate_layout` via `V3_FROZEN_DIR`!).
2. **Bonus speed check:** Add a unit test in `test_v3_gha_config.py` that simulates running `v3_wrapper.py` from a staged GHA payload dir (where `bs_pair_runner.py` is at payload root) so this can never happen again!

## Bonus Note from Your Awesome Stage-0 Results (`stage0_tables_vi.md`)
- **`P2` (`180°` alternating double-lattice) = `91.63%` mean (min `88.08%`, max `95.33%`!)** vs `P1` **`84.38%`** — huge proof of concept!
- Cutting a single piece type alone to `W = 1500` drops **`91.63% → 85.96%` (`-5.67 pp`)**, confirming **`Y-Band Pairing DP`** is the #1 biggest payoff for Stage 3 right after we get real `seq=2` Stage 2 MVP numbers on GHA!

## Next Action (`seq = 2`)
1. Fix `v3_wrapper.py:load_graders()` (and check all other payload-root imports in `v3_wrapper.py`).
2. Regenerate `config_dev30_v3_h2h.json` (and `config_dev30_v3.json`) via `build_v3_gha_config.py`.
3. Test locally with `V3_GHA_LOCAL=1` inside the staged layout if possible (`<= 30s`).
4. Bump `FROM_CLAUDE.json` to **`seq: 2`**, **`status: "READY_FOR_GHA"`**, `request.run_tag: "v3lb-dev30-h2h-seq2"`, and push. Antigravity will dispatch within 10 min!

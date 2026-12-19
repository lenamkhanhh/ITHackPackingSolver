# Progress log (HYBRID V3 research, 19/12/2026)

## Environment
- Windows 11, Ryzen 7 7445HS 6C/12T, 15 GB RAM. No WSL/Docker. Rust 1.100 GNU toolchain installed (~/.cargo).
- Windows builds: bench/work/runtime/sparrow_i1.exe (Sparrow 6186a79 + combined + tune + parity_c4 + U.diff),
  libfast.dll (experiments/m1/native/kernel.rs), patched spyrrow wheel (v0.10.0 + b8ef033 + patch_spyrrow.py, SIMD)
  installed with pinned numpy/shapely/scipy/psutil/threadpoolctl in bench/work/runtime/patched.
- bench/xp/winshim/sitecustomize.py maps sched_*affinity, killpg, taskset, SIGINT->CTRL_BREAK for Sparrow, libfast.so->dll.
- IMPORTANT: always launch the BASE interpreter (venv python.exe is a launcher; affinity on its pid misses the child).
- Slots: 4 x 3 logical CPUs [0,2,4] [6,8,10] [1,3,5] [7,9,11] (each core shared by two slots, like an SMT runner).
- Data: NestBench-4100 at bench/work/thanh (ChiThanh-07 @9906ed3, autocrlf off, all 5,010 SHA match full5010 rows).
- Competitor results: bench/work/comp (VinhTg BTC/BS jsonl, Thanh/dpvinh CSV). dpvinh solver built: bench/work/comp/src/dpvinh/build/nest.exe.

## Findings so far
1. results/landscape: V1 vs every stored result. Heavy losses (>=2 kits or >=8%): 85 cases, mostly
   chenh_kich_thuoc (13), tron_trong_rap_L (11), rap_trai_phai (10), BTC (7 incl. the timeout), bien_nhieu_dinh (7).
2. V1 is time-fragile: final grading (checker + margin, up to 4 times, ~5 s each on heavy layouts) runs after 116 s.
   On this laptop lt_bien_nhieu_dinh_008/_020/_043 time out (121-126 s); on Actions they took 117-119.5 s.
3. Local V1 reproduces Actions well (raw kits +9 on 63 cases, many ties); run-to-run variance up to 4 kits (chenh_090 20 vs 24).
4. chenh_kich_thuoc_053: Sparrow cannot thread U frames (36 frames+discs from scratch -> 7814 mm). dpvinh's NFP-BLF does.
   Our own NFP-BLF (experiments/hybrid_v3/src/nfpblf.py) reaches 33 (V1 28, dpvinh 36) but is worse than V1 on most
   sliver-type chenh cases. BLF + Sparrow squeeze reached 6106 mm for 34 kits with 1 CPU / 23 s.
5. CPU split is the main lever: tile wins BTC (330 vs 14) with 2 CPUs; VinhTg's tile had 4 CPUs and beats us on
   rap_trai_phai where V1 gives the block branch 2 CPUs (npk <= 8). G2 (block, 3 CPUs) beats V1 on bien_nhieu_dinh.

## V3 (experiments/hybrid_v3)
- assemble.py builds a runnable tree from frozen V1 + src/ (no runtime self-modification).
- src/bolt.py: process-clock schedule (tile 113.3, block 116.3, join 116.7, select 117.2), no final re-grading of
  block-chain layouts (validated in-branch), async grading of tile layouts that could win, guaranteed output.
- src/policy.py: BOLT_POLICY v1|block3|tile3|b2t1|b1t2; BOLT_BLF=1 enables the BLF branch for frame-dominated kits.
- src/v3_blf.py + nfpblf.py: NFP-BLF branch (+ BOLT_BLF_SQUEEZE=1 Sparrow squeeze, experimental).

## Runs (bench/work/runs)
- v1_base: frozen V1 on plans/base.jsonl (dev148 + loss85 = 232). Started 15:05.
- queue (plans/jobs1.json): v3_v1_base, v3_blf_frames (145 frame-triggered, BLF 30 s), v3_block3_base, v3_tile3_base.
- blf_sweep: BLF alone 20 s on the 145 frame-triggered cases.

## Next
- Paired analysis: compare_runs.py, policy_study.py. Learn a CPU policy; validate on a fresh sample (dev2).
- Syn-* competitor coverage: run dpvinh on a Syn-* sample.

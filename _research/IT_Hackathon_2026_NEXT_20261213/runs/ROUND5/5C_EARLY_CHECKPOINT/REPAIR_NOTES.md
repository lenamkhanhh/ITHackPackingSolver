# Early checkpoint repair

Authorization: repair checkpoint publication, smoke `lt_bien_nhieu_dinh_043` once,
then one additional VAL49 on the six existing Actions accounts if smoke passes.
Stop after VAL; no reference/BTC audit, locked access, or default promotion.

## Source changes

- `lib/m_arch/round5_dense.py`: observe the existing control90 margin audits.
  Immediately publish a strictly better, already certified complete layout.
  Write layout and certification together in one atomic bundle before mirrors.
  Restore the audit hook even when control raises. The original control90 call,
  native configuration, seed and time allocation stay unchanged.
- `lib/m_arch/round5_solver.py`: recover the atomic bundle even when interrupted
  before the legacy mirror write. Validate recovered candidates with the existing
  checker and margin audit. Reuse that certificate at final readback only if the
  dense-only JSON is exactly unchanged; a changed readback is rechecked.
- `e2e26/round5/runner.py`: archive the bundle's actual control layout and metrics;
  independently rejudge it in the worker and verification job. Require final kits
  at least equal to this layout; equal counts require identical output bytes.
- `lib/m_arch/test_round5_dense.py`: early certified82 checkpoint survives a late
  exception, monotone publication, restored hooks, interrupted mirror recovery,
  and changed-readback regression coverage.
- Operator `tools/round5_early_checkpoint.py`: preregistration, six-account
  distribution, frozen runtime, one-use dispatch, artifact collection, gates,
  matched internal-control accounting and report. `tools/round5_branch_repair.py`
  is the unchanged imported helper. Only the operator's analysis/proof reporting
  was extended after smoke dispatch; evaluated runtime did not change.

## Verification and execution

All native solver runs used GitHub Actions, not the laptop. Seed42, 3CPU,
one total120s allowance per method, wall gate110s, margin>=1.0001.

Local lightweight verification executed:

```powershell
$env:PYTHONPATH=(Resolve-Path '_publish/benchpub/lib/m_arch').Path
python -m pytest _publish/benchpub/lib/m_arch/test_round5_dense.py -q
```

Result: 13 passed, 1 skipped (native test intentionally not run on laptop).
Syntax compilation, scoped source/plan/Git reads and whitespace checks also ran.
Each Actions account runs qualification tests before native evaluation, then an
independent rejudge job. A workflow succeeding does not imply its quality gate
passed; quality failures remain in the rows and summary.

For smoke, then VAL, these operator actions were executed in order:

```text
python -X utf8 _publish/round5_early_checkpoint.py prepare <cohort>
python -X utf8 _publish/round5_early_checkpoint.py package <cohort>
python -X utf8 _publish/round5_early_checkpoint.py dispatch <cohort>
python -X utf8 _publish/round5_early_checkpoint.py status <cohort>
python -X utf8 _publish/round5_early_checkpoint.py collect <cohort>
python -X utf8 _publish/round5_early_checkpoint.py analyze <cohort>
python -X utf8 _publish/round5_early_checkpoint.py report <cohort>
python -X utf8 _publish/round5_early_checkpoint.py finish val
```

`status` is read-only and polled repeatedly. `finish` is performed once after VAL.
Packaging executes scoped Git add/commit, source freeze, pushes to the existing
runtime and five existing forks, copies exact LF source blobs into the private
repo, and commits/pushes preregistration. Collection downloads encrypted verified
artifacts and decrypts them locally using the existing artifact key; it reruns no
solver. Reporting/finalization perform scoped whitespace/key checks, commit/push
to private main and verify the remote SHA. Additional reads used `Get-Content`,
`rg`, `gh run view`, Git status/diff/show/ls-remote and SHA256 checks.

## Interpretation

Smoke:82 kits, margin1.017677991mm, wall106.680822s; separate control82 kits.
The full internal control returned in this smoke; interruption recovery is also
covered by the local regression test. VAL rows report whether the full control
returned or only an earlier certified checkpoint was recovered.

The functional floor is relative to the actual archived internal control layout,
not an independently timed control run. An early checkpoint proves a certified
incumbent exists; it does not claim an interrupted control search finished.
Fresh paired control comparisons, confidence intervals, optional5C gain and
functional preservation must be reported separately. VAL is reused data, so even
a positive result does not establish generalization.

Exact plans, runtime hashes, six account run IDs, independently verified rows,
receipts and final guards are adjacent JSON files. Numerical VAL conclusions are
in `val_SUMMARY.json` and `docs/khanh/CODEX_E2E_ROUND5_REPORT.md`.

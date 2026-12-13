# Round4 execution and verification log

Scope: own6authorized Actions repos; reports in lenamkhanhh/ITHackPackingSolver private/main. No native search or native build on laptop. Deadline08:00+07 14Dec2026. No locked/default changes or Round5.

## Commands used (from ZaloAIC root)
- `python -u _publish/round4_prepare.py` protocol/aa/edge subcommands (old rows/output only; see archived tools and CALIBRATION_PROTOCOL.json).
- `python -u _publish/round4_manage.py plan_dev` → `package` → `dispatch` → `python -u _publish/round4_watch.py` → `collect` → `python -u _publish/round4_analyze.py`.
- `python -u _publish/round4_manage.py plan_val` → `package` → `dispatch` → `python -u _publish/round4_watch.py` → `collect` → `python -u _publish/round4_analyze.py`.
- No plan_large/pin/large dispatch was executed in Round4: VAL failed.
- `python -u _publish/round4_smoke.py prepare` → manage/package → smoke/dispatch → smoke/watch.
- Initial fixture failure: smoke/preflight_repair → manage/package → smoke/dispatch_repair → smoke/watch → smoke/collect. Failure occurred before any solver invocation; preserve original run/proof.
- `python -u _publish/round4_smoke.py prepare_isa` → manage/package → smoke/dispatch_isa → smoke/watch_isa.
- ISA coverage harness repair: smoke/isa_harness_repair → manage/package → smoke/dispatch_isa → smoke/watch_isa → smoke/collect_isa. Original rejudge rejected missing native search coverage; it was not counted as a PASS.
- `python -m py_compile` on round4_smoke.py,round4_report.py,round4_finalize.py,round4_manage.py and e2e26/round4/smoke.py.
- Inline Python fixture qualification: parse all8synthetic inputs with immutable checker; no solver; SMOKE_FIXTURE_QUALIFICATION.json.
- `python -u _publish/round4_report.py`; `python -u _publish/round4_finalize.py verify`; `python -u _publish/round4_finalize.py publish` (only after terminal evidence).
- Remote narrow qualification: pytest round3+round4 adapter tests in DEV workflows (17passed per repo); actual worker/rejudge commands in versioned Actions workflows.
- Remote synthetic test: pinned Python package versions; native20s cap; QEMU Nehalem CPUID probe plus bounded native checks. Source/workflow and version evidence archived.

## Read-only checks and publication
- Scoped `rg`/`rg --files`, `Get-Content`, Python JSON/source/AST reads, `Get-Date -Format o` for plan, actual call chain, operator scripts, source and result review.
- `gh run view/list`, workflow-dispatch and artifact download; terminal run URLs/headSHA in FINAL_ACTIONS_STATUS.json; no quality reruns or blanket cancellation.
- AES decrypt via openssl env password (key never printed/staged); exact manifests checked, independent regrade receipts for every quality cohort.
- Scoped `git status`, `git diff`, `git log`, `git show`; source SHA freeze and fast-forward public runner snapshots; private publication explicitly authorized.
- Finalization checks private visibility, main branch, exact protected SHA,378qualityrows/12receipts, synthetic evidence, terminal runs, scoped staged paths, whitespace, no artifact key in staged content, and remote main SHA after push.

## Touched files
- Research engine: round3_solver.py/test_round3_solver.py, round4_solver.py/test_round4_solver.py; runner workflows and e2e26/round3,round4; NOTICE/source manifests. Default solve.py and checker.py unchanged.
- Operators: round3_* and round4_* helpers plus manage_e2e.py source mirroring; reviewable copies under runs/ROUND3 and runs/ROUND4/tools.
- Private artifacts: runs/ROUND3, runs/ROUND4; e2e_engine reproducible copy; E2E_SOURCE/E2E_SYNC; updated user-supplied CODEX_E2E.md; docs/khanh Round3/Round4 reports; README and runs/PROPOSAL_NOTES.md.
- Synthetic repair changes only fixtures/test harness; all120s quality runtime code remains byte-identical after its evaluated source snapshots. Unrelated research/workspace changes were not staged or reverted.

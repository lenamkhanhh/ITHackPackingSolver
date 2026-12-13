# Round2 commands and verification

All operator commands run from D:/Code/Code/AIO/Code/ZaloAIC unless an explicit cwd is recorded. Native execution is remote only.

- Read CODEX_E2E.md sections1–3 and6, NEXT_DIRECTIONS.md, existing Round1 state/reports and own runtime call path; scoped Get-Content/rg/git diff/log only.
- In _publish/benchpub, PYTHONPATH=lib/m_arch: python -m pytest lib/m_arch/test_round2_solver.py -q →7passed; coverage report98%.
- python -m pytest lib/m_arch/test_round2_gap.py -q →5passed after adding missing set_id to the synthetic fixture; no native run was involved.
- python -m pytest lib/m_arch/test_round2_periodic.py -q →6passed, including exact circle spacing, complete kits, area/extent rejection, CPU partition and noAVX2 branch.
- python -m py_compile e2e26/round2/runner.py e2e26/round2/solve_next.py and _publish/round2_{manage,analyze,large,report}.py →pass.
- python -u _publish/round2_manage.py {init,plan_r1,package,dispatch,collect}: R1_DEV1,160 independently regraded rows. Analyze with round2_analyze.py; finish rejects both cutoff values without VAL or46-case confirmation.
- python -u _publish/round2_manage.py plan_r2; package; dispatch; collect: R2_DEV1,160 rows. round2_analyze.py selects1.006 by preregistered meanWA,not total kit count.
- python -u _publish/round2_manage.py validation; package: frozen R2_VAL candidate; no parameter change.
- Read-only status: gh run view RUN_ID -R REPOSITORY --json status,conclusion,jobs; round2_watch.py polls the same endpoints every45s and never dispatches reruns.
- Source operations and exact commands: tools/manage_e2e.py (path-limited git add/commit/push,Git-blob SHA manifest,fast-forward snapshots to5additional existing remotes); tools/round2_manage.py (gh workflow run,artifact downloads,openssl decryption,tar data-only extraction,independent row-set checks).
- Exact native commands are reconstructed from the frozen PLAN methods plus e2e_engine/e2e26/round2/runner.py. Per-run source commits,assigned cases,input hashes,output manifests,3CPU affinity,wall120s and checker hash are in rows/receipts/run URLs.
- Default-wrapper equivalence: only3 import directory substitutions differ from FINAL; normalized source equality asserted in DEFAULT_WRAPPER_EQUIVALENCE.json. The protected FINAL files and checker are unchanged.
- One premature artifact collection attempt while R1 rejudge was still running returned no artifact; waited for completion and downloaded the original runs. No native rerun.

- R1 audit correction: raw fallback_reserve_met flag was scoped to pre-certified-block aborts; re-evaluated actual fallback_seconds. lt_dinh_thang_hang_026 has9.87/9.84s fallback,so full35s requirement also fails. Both methods were already OFF; raw rows unchanged,no rerun or reselection.
- R2_VAL:98verified rows,49paired cases. Candidate1239 vscontrol1245,BTC+2,worstkitdelta−3,CI crosses0; R2 OFF,VAL consumed once.
- R3_DEV1: two fixed densities.90/.82 in one paired sweep,no further DEV revisions; baseline remains control90.

- LARGE_REFERENCE one host failed during pip import with binascii.so Input/output error. Input restore/native worker step was SKIPPED,no round2-18 artifact. Saved original job steps/log/artifact list,then gh run rerun49145470172 --job151180100207 only;32completed pairs retained. Same commit/CPU/seed/budget/checker. No whole-cohort rerun.

- round2_continue.py executed R3 gates,thenholdout,thenreference. Stopped on hostsetupI/O failure; no automaticnative rerun.
- gh run view49145470172 --log-failed; jobsteps/APIartifactaudit; gh run rerun49145470172 --job151180100207. Only never-executedcase18 retried. Original10artifactIDs/digests/start-endtimestamps retained; GitHub carried-forward checkIDs changed. Other22pairs unchanged.
- python -u _publish/round2_finish_audits.py resumed originalreferencecollection andthenBTC790. No new caseorparameter selection.Verified BTC14737vs14627,+110,worst−5; all790validmargin.
- python -u _publish/round2_final_audit.py verified1494rows,822uniqueIDs,1461/1461ownvalidmargin,0empty,max107.27196s,all39workflowterminal,sourceruntimepins andprotecteddefault/checker. No localnativebuild/solver.
- python -u _publish/round2_report.py generated onepageprivate report,oneconciselarge report pluscohort-labeledrows,andREADMEstatus. 18unit tests passed across newmodules; remotequalification repeatedsame18tests beforelargeaudits.
- Final Git operations use explicitownedpaths only; git -c core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol diff --cached --check; secretpatternscan fromstdin(not logged); gitcommit/pushownprivate/main. Exactchangedfiles are inTOUCHED_FILES.json; otherexistingdirtyfiles untouched.

- Final preflight recognized existing WindowsCRLF endings rather than rewriting source/input/outputbytes.98owned files changed since Round1; final20files staged,other historicaluntracked/dirtyfiles excluded.

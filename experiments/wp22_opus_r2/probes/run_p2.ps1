$ErrorActionPreference = 'Continue'
$wt = 'D:\.Code\ITHack-wt-r2-bj'
$py = 'D:\.Code\ITHackPackingSolver\.venv\Scripts\python.exe'
$env:SPYRROW_PATCHED_DIR = "$wt\bench\work\spy_bj"
$env:PYTHONIOENCODING = 'utf-8'
$log = "$wt\experiments\wp22_opus_r2\probes\out\P2_run.log"
foreach ($seed in 42, 271828) {
  foreach ($c in 'set_000765', 'set_000836', 'set_000153', 'set_000650') {
    & $py "$wt\experiments\wp22_opus_r2\probes\p2_cavity_lns.py" "$wt\bench\data\dev\$c.json" $seed 0.85 20 3 0.2 *>> $log
  }
}
'done' | Out-File "$wt\experiments\wp22_opus_r2\probes\out\P2.done"

$ErrorActionPreference = 'Continue'
$wt = 'D:\.Code\ITHack-wt-r2-bj'
$py = 'D:\.Code\ITHackPackingSolver\.venv\Scripts\python.exe'
$env:SPYRROW_PATCHED_DIR = "$wt\bench\work\spy_bj"
$env:PYTHONIOENCODING = 'utf-8'
$log = "$wt\experiments\wp22_opus_r2\probes\out\P1_run.log"
New-Item -ItemType Directory -Force "$wt\experiments\wp22_opus_r2\probes\out" | Out-Null
foreach ($seed in 42, 271828) {
  foreach ($c in 'set_000850', 'set_000836', 'set_000765', 'set_000384', 'set_000662', 'set_000650') {
    & $py "$wt\experiments\wp22_opus_r2\probes\p1_null_squeeze.py" "$wt\bench\data\dev\$c.json" $seed 20 12 12 10 *>> $log
  }
}
'done' | Out-File "$wt\experiments\wp22_opus_r2\probes\out\P1.done"

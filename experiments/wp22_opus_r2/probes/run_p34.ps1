param([string]$which)
$ErrorActionPreference = 'Continue'
$wt = 'D:\.Code\ITHack-wt-r2-bj'
$py = 'D:\.Code\ITHackPackingSolver\.venv\Scripts\python.exe'
$env:SPYRROW_PATCHED_DIR = "$wt\bench\work\spy_bj"
$env:PYTHONIOENCODING = 'utf-8'
$mg = "$wt\bench\data\mini_garment"
if ($which -eq 'p3') {
  $log = "$wt\experiments\wp22_opus_r2\probes\out\P3_run.log"
  foreach ($c in 'mg_C01_jumpsuit_v2', 'mg_C06_panel_dress_v2') {
    foreach ($m in 'S', 'B') { & $py "$wt\experiments\wp22_opus_r2\probes\p3_bigfirst.py" "$mg\$c.json" 42 $m 0 30 0.80 *>> $log }
  }
} else {
  $log = "$wt\experiments\wp22_opus_r2\probes\out\P4_run.log"
  foreach ($c in 'mg_A01_trousers_f_v2', 'mg_B01_tee_SMLx_v2', 'mg_C02_coat_pants_v2') {
    & $py "$wt\experiments\wp22_opus_r2\probes\p4_modeb.py" "$mg\$c.json" 42 25 *>> $log
  }
}
'done' | Out-File "$wt\experiments\wp22_opus_r2\probes\out\$which.done"

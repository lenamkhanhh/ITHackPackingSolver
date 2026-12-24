# One GHA wave end to end on Windows: checks -> doctor -> prepare -> dispatch -> watch (collect) -> H2H report.
# Never prints the key or any token. Stops at the first failing step.
#
#   powershell -ExecutionPolicy Bypass -File experiments\wp23_opus_rust\gha\run_wave.ps1 `
#       -Config experiments\wallpaper_router\config_wp23-cc-p33-v1.json -Base wp22_final_z -New wp23_cc_p33 `
#       -Report results\wallpaper_router\report_wp23_cc_p33_v1.json
param(
    [Parameter(Mandatory = $true)][string]$Config,
    [string]$Base = "wp22_final_z",
    [string]$New = "wp23_cc_p33",
    [Parameter(Mandatory = $true)][string]$Report,
    [string]$Python = "D:\.Code\ITHackPackingSolver\.venv\Scripts\python.exe",
    [string]$ExtraBaseRunDir = "",
    [double]$MaxMinutes = 45
)
$ErrorActionPreference = "Stop"
$env:PATH = "C:\Program Files\GitHub CLI;C:\Program Files\Git\usr\bin;" + $env:PATH
# A sealed shard push is ~13 MB. With the gh credential helper, git's chunked POST (above the default 1 MiB
# http.postBuffer) gets HTTP 401 and cannot be replayed; a 500 MB buffer makes it one replayable POST.
# Passed through git's env config so neither the orchestrator nor the global git config changes.
$env:GIT_CONFIG_COUNT = "1"
$env:GIT_CONFIG_KEY_0 = "http.postBuffer"
$env:GIT_CONFIG_VALUE_0 = "524288000"

& gh auth status *> $null
if ($LASTEXITCODE -ne 0) { throw "gh is not logged in: run  gh auth login  with an account that can push to the geo-sweeps repos" }
# The key (MVP_ARTIFACT_KEY / MVP_ARTIFACT_KEY_FILE / <git-common-dir>/ithack-mvp-dataset-20261213-artifact.key)
# is checked by `doctor` below, which never prints it.

$cfg = Get-Content $Config -Raw | ConvertFrom-Json
$runDir = Join-Path (Resolve-Path (Join-Path (Split-Path $Config) $cfg.state_dir)) $cfg.run_tag
Write-Host "[run_wave] run_tag=$($cfg.run_tag) jobs=$($cfg.jobs.Count) accounts=$($cfg.repos.Count) state=$runDir"

foreach ($step in @("doctor", "prepare", "dispatch")) {
    & $Python -m tools.gha_orchestrator $step --config $Config
    if ($LASTEXITCODE -ne 0) { throw "orchestrator $step failed (exit $LASTEXITCODE)" }
}
& $Python -m tools.gha_orchestrator watch --config $Config --interval 45 --max-minutes $MaxMinutes
if ($LASTEXITCODE -ne 0) { Write-Host "[run_wave] watch ended with exit $LASTEXITCODE; collecting what is there" }
& $Python -m tools.gha_orchestrator collect --config $Config

$args2 = @("experiments\wp23_opus_rust\gha\h2h_report.py", "--run-dir", $runDir, "--base", $Base, "--new", $New, "--out", $Report)
if ($ExtraBaseRunDir) { $args2 += @("--extra-base-run-dir", $ExtraBaseRunDir) }
& $Python @args2
if ($LASTEXITCODE -ne 0) { throw "h2h_report failed (exit $LASTEXITCODE)" }
Write-Host "[run_wave] report: $Report"

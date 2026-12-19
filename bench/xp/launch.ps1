# Start bench/xp/batch.py as a detached process that outlives the calling shell.
#   powershell -File bench/xp/launch.ps1 -Variant v1 -Plan bench/work/plans/base.jsonl -Out bench/work/runs/v1_base
param(
    [string]$Variant = "v1",
    [Parameter(Mandatory = $true)][string]$Plan,
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Slots = "0,2,4:6,8,10:1,3,5:7,9,11",
    [string]$Extra = ""
)
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$py = Join-Path $repo ".venv\Scripts\python.exe"
New-Item -ItemType Directory -Force (Join-Path $repo $Out) | Out-Null
$log = Join-Path (Join-Path $repo $Out) "batch.log"
$cmd = "cd /d `"$repo`" && `"$py`" -B -u bench\xp\batch.py --variant $Variant --plan $Plan --out $Out --slots $Slots $Extra >> `"$log`" 2>&1"
$p = Start-Process -FilePath cmd.exe -ArgumentList '/c', $cmd -WindowStyle Hidden -PassThru
"pid=$($p.Id) log=$log"

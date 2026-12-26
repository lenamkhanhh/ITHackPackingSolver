# Screening of partition variants (3 arms against best-of-N, same binary): run from the repository root.
param([string]$Native = "E:\r4rust\native_part3", [string]$Py = "D:\.Code\finals\r4-push90\.venv313\Scripts\python.exe",
      [int]$Seeds = 12, [string]$Seconds = "10", [string]$Prefix = "pm34_")
$me = Get-Process -Id $PID; $me.ProcessorAffinity = [IntPtr]0xF00; $me.PriorityClass = "BelowNormal"
$env:OPENBLAS_NUM_THREADS = 1; $env:OMP_NUM_THREADS = 1; $env:MKL_NUM_THREADS = 1
$cases = @(@("V3207-BLUE", "free_180", "S:1,M:2,L:1,XL:2"), @("9968", "one_way", "S:1,M:2,L:2,XL:1"))
foreach ($c in $cases) {
    & $Py engine\ab_engine.py ab $c[0] $c[1] $c[2] $Seconds $Seeds "E:\r4rust\ab_$Prefix${Seconds}_$($c[0]).json" `
        "base=$Native|SPARROW_PARTITION=0" "pm3=$Native|SPARROW_PARTITION_WEIGHT_EVERY=2" "pm4=$Native|SPARROW_PARTITION_WEIGHT_EVERY=2|SPARROW_PARTITION_ITER_MULT=2" | Out-Null
}

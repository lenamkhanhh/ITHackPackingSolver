# Paired-seed A/B of the partitioned parallel separator pass (engine/patches/sparrow_partition.patch):
# same binary, SPARROW_PARTITION=0 (best-of-N, base) against the default (partitioned). Run from the repository root.
param([string]$Native = "E:\r4rust\native_part", [string]$Py = "D:\.Code\finals\r4-push90\.venv313\Scripts\python.exe",
      [int]$Seeds = 20, [string[]]$Seconds = @("10", "20"), [string]$Prefix = "part", [string]$Out = "E:\r4rust", [string]$ArmEnv = "", [string]$ArmName = "part")
$me = Get-Process -Id $PID; $me.ProcessorAffinity = [IntPtr]0xF00; $me.PriorityClass = "BelowNormal"
$env:OPENBLAS_NUM_THREADS = 1; $env:OMP_NUM_THREADS = 1; $env:MKL_NUM_THREADS = 1
$cases = @(@("9968", "one_way", "S:1,M:2,L:2,XL:1"), @("228", "one_way", "S:2,M:2,L:2,XL:1"), @("V3207-BLUE", "free_180", "S:1,M:2,L:1,XL:2"))
foreach ($s in ($Seconds -join "," -split ",")) {      # -File passes "10,20" as one string
    foreach ($c in $cases) {
        & $Py engine\ab_engine.py ab $c[0] $c[1] $c[2] $s $Seeds "$Out\ab_$Prefix${s}_$($c[0]).json" "base=$Native|SPARROW_PARTITION=0" "$ArmName=$Native$ArmEnv" | Out-Null
    }
}

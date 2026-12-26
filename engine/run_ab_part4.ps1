# Confirmation of the partition variant pm3 (weights every 2nd partitioned pass) against best-of-N, same binary.
# Part A: 10 s, 228 seeds 0-19 and 9968 / V3207-BLUE seeds 12-19 (seeds 0-11 came from run_ab_part3.ps1). Part B: 20 s, 10 seeds each.
param([string]$Native = "E:\r4rust\native_part3", [string]$Py = "D:\.Code\finals\r4-push90\.venv313\Scripts\python.exe")
$me = Get-Process -Id $PID; $me.ProcessorAffinity = [IntPtr]0xF00; $me.PriorityClass = "BelowNormal"
$env:OPENBLAS_NUM_THREADS = 1; $env:OMP_NUM_THREADS = 1; $env:MKL_NUM_THREADS = 1
$arms = @("base=$Native|SPARROW_PARTITION=0", "pm3=$Native|SPARROW_PARTITION_WEIGHT_EVERY=2")
$env:AB_SEED0 = "0"
& $Py engine\ab_engine.py ab 228 one_way "S:2,M:2,L:2,XL:1" 10 20 "E:\r4rust\ab_pm3a_10_228.json" @arms | Out-Null
$env:AB_SEED0 = "12"
& $Py engine\ab_engine.py ab 9968 one_way "S:1,M:2,L:2,XL:1" 10 8 "E:\r4rust\ab_pm3b_10_9968.json" @arms | Out-Null
& $Py engine\ab_engine.py ab V3207-BLUE free_180 "S:1,M:2,L:1,XL:2" 10 8 "E:\r4rust\ab_pm3b_10_V3207-BLUE.json" @arms | Out-Null
$env:AB_SEED0 = "0"
foreach ($c in @(@("9968", "one_way", "S:1,M:2,L:2,XL:1"), @("228", "one_way", "S:2,M:2,L:2,XL:1"), @("V3207-BLUE", "free_180", "S:1,M:2,L:1,XL:2"))) {
    & $Py engine\ab_engine.py ab $c[0] $c[1] $c[2] 20 10 "E:\r4rust\ab_pm3_20_$($c[0]).json" @arms | Out-Null
}

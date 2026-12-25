# S4-B evaluation: best_next_len over time for 3 configs on 3 cases (30 s budget each, 1 job).
param([string]$Tag = "a", [string[]]$Cases = @("set_000532", "set_000836", "set_000153"))
$py = "D:\.Code\ITHackPackingSolver\.venv\Scripts\python.exe"
$out = "bench\work\s4time\$Tag"
New-Item -ItemType Directory -Force $out | Out-Null
$cfgs = @{ "rr_next" = "rr_next,lattice_fill,grid_fill"; "lattice_rr" = "lattice_rr,lattice_fill,grid_fill"; "default" = "" }
foreach ($case in $Cases) {
    foreach ($name in @("rr_next", "lattice_rr", "default")) {
        $env:V3_STRATEGIES = $cfgs[$name]
        $sol = "$out\$case.$name.json"
        $ev = "$out\$case.$name.ev"
        if (Test-Path $ev) { Remove-Item $ev }
        $res = & $py experiments\lattice_bitgrid\v3_wrapper.py "bench\data\dev\$case.json" $sol --budget 30 --seed 42 --mode auto --tilt 0 --events $ev | Select-Object -Last 1 | ConvertFrom-Json
        $traj = @()
        foreach ($line in Get-Content $ev) {
            $j = $line | ConvertFrom-Json
            if ($j.event -eq "improve_next") { $traj += ("{0:N0}s:n{1}:{2:N0}" -f $j.t, $j.n, $j.best_next_len) }
        }
        "{0} {1} n={2} valid={3} best_next_len={4} traj={5}" -f $case, $name, $res.n, $res.valid, $res.solver_stats.best_next_len, ($traj -join " ")
    }
}
$env:V3_STRATEGIES = ""

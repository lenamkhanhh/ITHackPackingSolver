# Windows twin of build_spyrrow_native.sh, for a machine WITHOUT Visual Studio / MSVC build tools.
# Same sources and flags (spyrrow v0.10.0 + constructors.patch, sparrow b8ef0331, jagua-rs 2.0.0, target-cpu x86-64-v3,
# lto fat, codegen-units 1, sparrow/simd with RUSTC_BOOTSTRAP=1); target x86_64-pc-windows-msvc (same ABI as the shipped
# wheel), linked with rust-lld against the CRT/SDK that `xwin splat` unpacks (no VS install needed).
#   powershell -File build_spyrrow_native_win.ps1 [-Work DIR] [-Out DIR] [-Python python.exe] [-Cpus 0xF00] [-Patch file.patch]
# One-time setup (paths below are the defaults of this script):
#   rustup-init -y --default-host x86_64-pc-windows-msvc --profile minimal    (CARGO_HOME/RUSTUP_HOME = $Root\cargo, \rustup)
#   xwin --accept-license --cache-dir $Root\xwincache --arch x86_64 splat --output $Root\xwin
#   python -m venv $Root\mvenv ; $Root\mvenv\Scripts\pip install "maturin>=1.8,<2.0"
param(
    [string]$Root = "E:\r4rust",
    [string]$Work = "$Root\spyrrow_build",
    [string]$Out = "$Root\dist",
    [string]$Python = "D:\.Code\finals\r4-push90\.venv313\Scripts\python.exe",
    [string]$Cpus = "0xF00",
    [int]$Jobs = 4,
    [string]$Patch = "",          # optional extra patch applied to the spyrrow checkout (after constructors.patch)
    [string]$SparrowDir = "",     # optional local sparrow checkout (a modified copy of rev b8ef0331), used via [patch]
    [string]$Simd = "1",
    [string]$TargetCpu = "x86-64-v3"   # "x86-64-v4" = AVX-512 variant (only for CPUs with avx512f/bw/vl)
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$commit = "32a8866e73db28ddf6eb1e55ab4a44ea3c697862"
(Get-Process -Id $PID).ProcessorAffinity = [IntPtr][Convert]::ToInt64($Cpus, 16)
(Get-Process -Id $PID).PriorityClass = "BelowNormal"
$env:CARGO_HOME = "$Root\cargo"; $env:RUSTUP_HOME = "$Root\rustup"
$env:PATH = "$Root\cargo\bin;$Root\mvenv\Scripts;" + $env:PATH
$xw = "$Root\xwin"
$env:LIB = "$xw\crt\lib\x86_64;$xw\sdk\lib\um\x86_64;$xw\sdk\lib\ucrt\x86_64"
$env:CARGO_BUILD_JOBS = "$Jobs"
$env:CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER = "rust-lld"
$env:OPENBLAS_NUM_THREADS = "1"
if (-not (Test-Path "$Work\.git")) {
    git clone --quiet --depth 1 --branch v0.10.0 https://github.com/PaulDL-RS/spyrrow.git $Work
    git -C $Work apply --ignore-whitespace "$here\constructors.patch"
    if ($Patch) { git -C $Work apply --ignore-whitespace $Patch }
}
if ((git -C $Work rev-parse HEAD) -ne $commit) { throw "unexpected spyrrow commit" }
$features = "pyo3/extension-module"
if ($Simd -eq "1") { $features += ",sparrow/simd"; $env:RUSTC_BOOTSTRAP = "1" }
$env:CARGO_PROFILE_RELEASE_OPT_LEVEL = "3"; $env:CARGO_PROFILE_RELEASE_LTO = "fat"
$env:CARGO_PROFILE_RELEASE_CODEGEN_UNITS = "1"; $env:CARGO_PROFILE_RELEASE_PANIC = "unwind"
$env:RUSTFLAGS = "-C target-cpu=$TargetCpu -C linker-flavor=lld-link"
Set-Location $Work
rustc --version
New-Item -ItemType Directory -Force $Out | Out-Null
$lock = @("--locked")
if ($SparrowDir) {
    $lock = @()      # the [patch] changes Cargo.lock
    if (-not (Select-String -Path Cargo.toml -Pattern "^\[patch" -Quiet)) {
        $p = $SparrowDir.Replace("\", "/")
        Add-Content Cargo.toml "`n[patch.`"https://github.com/JeroenGar/sparrow.git`"]`nsparrow = { path = `"$p`" }"
    }
}
python -m maturin build --release @lock --features $features -i $Python -o $Out
Get-ChildItem $Out

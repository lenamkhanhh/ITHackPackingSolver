param([string]$PythonExecutable = 'python')
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$runtimeEnv = Join-Path $repoRoot '_research\IT_Hackathon_2026_E2E_20261210\.venv'
$runtimePython = Join-Path $runtimeEnv 'Scripts\python.exe'
& $PythonExecutable -c "import sys; assert sys.version_info[:2] == (3,14), 'Use Python 3.14 to reproduce the pinned environment'"
if ($LASTEXITCODE -ne 0) { throw 'Python version check failed' }
if (-not (Test-Path -LiteralPath $runtimePython)) {
    & $PythonExecutable -m venv $runtimeEnv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create runtime environment' }
}
& $runtimePython -m pip --isolated install --index-url https://pypi.org/simple --disable-pip-version-check -r (Join-Path $repoRoot 'requirements.lock.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
Write-Output "Runtime ready: $runtimePython"

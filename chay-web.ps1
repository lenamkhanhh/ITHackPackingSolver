# Chạy web giác sơ đồ và mở địa chỉ công khai cho người ở ngoài (nếu máy có cloudflared).
#   powershell -ExecutionPolicy Bypass -File .\chay-web.ps1
# Nhấn Ctrl+C để dừng cả máy chủ lẫn địa chỉ công khai.
param([int]$Port = 8151)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
$root = $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$local = "http://127.0.0.1:$Port"

if (-not (Test-Path -LiteralPath $python)) {
    Write-Host "Chưa có môi trường Python (.venv) trong $root" -ForegroundColor Red
    Write-Host 'Chạy ba lệnh sau rồi mở lại chương trình này:'
    Write-Host "  cd `"$root`""
    Write-Host '  py -3.13 -m venv .venv'
    Write-Host '  .venv\Scripts\python.exe -m pip install -r requirements.lock.txt'
    exit 1
}

$busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($busy) {
    $owner = Get-Process -Id $busy.OwningProcess -ErrorAction SilentlyContinue
    $name = if ($owner) { $owner.ProcessName } else { 'không rõ tên' }
    Write-Host "Cổng $Port đang được dùng bởi $name (PID $($busy.OwningProcess)), nên chưa khởi động." -ForegroundColor Red
    Write-Host "Nếu đó là web đã chạy sẵn, mở $local/ban-cat.html"
    Write-Host 'Nếu không, hãy tự đóng chương trình đó rồi chạy lại. Tệp này không tắt chương trình nào đang chạy.'
    exit 1
}

function Find-Cloudflared {
    $cmd = Get-Command cloudflared -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { return $cmd.Source }
    # Vừa cài bằng winget thì cửa sổ đang mở chưa thấy lệnh mới.
    foreach ($dir in ${env:ProgramFiles(x86)}, $env:ProgramFiles) {
        if ($dir) {
            $exe = Join-Path $dir 'cloudflared\cloudflared.exe'
            if (Test-Path -LiteralPath $exe) { return $exe }
        }
    }
}

$server = $null
$tunnel = $null
$log = $null
$code = 0
try {
    $server = Start-Process -FilePath $python -ArgumentList '-m', 'finals_api', '--port', $Port -WorkingDirectory $root -NoNewWindow -PassThru
    $null = $server.Handle      # giữ lại để đọc được mã thoát
    $ready = $false
    for ($i = 0; $i -lt 60 -and -not $ready -and -not $server.HasExited; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            $null = Invoke-WebRequest "$local/ban-cat.html" -UseBasicParsing -TimeoutSec 3
            $ready = $true
        } catch { }
    }
    if (-not $ready) { throw 'Máy chủ không khởi động được. Xem lỗi ở trên.' }
    Write-Host "Trên máy này: $local/ban-cat.html" -ForegroundColor Green

    $cloudflared = Find-Cloudflared
    if ($cloudflared) {
        $log = Join-Path $env:TEMP "cloudflared-$PID.log"
        $tunnel = Start-Process -FilePath $cloudflared -ArgumentList 'tunnel', '--url', $local -RedirectStandardError $log -NoNewWindow -PassThru
        $address = $null
        for ($i = 0; $i -lt 60 -and -not $address -and -not $tunnel.HasExited; $i++) {
            Start-Sleep -Milliseconds 500
            $found = Select-String -Path $log -Pattern 'https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com' -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($found) { $address = $found.Matches[0].Value }
        }
        if ($address) {
            Write-Host "Địa chỉ công khai: $address/ban-cat.html" -ForegroundColor Green
            Write-Host 'Có thể cần chờ vài giây mới mở được. Địa chỉ đổi mỗi lần chạy lại.'
        } else {
            Write-Host "Chưa lấy được địa chỉ công khai. Xem $log" -ForegroundColor Yellow
        }
    } else {
        Write-Host 'Chưa có cloudflared nên chỉ mở được trên máy này. Cài bằng:' -ForegroundColor Yellow
        Write-Host '  winget install Cloudflare.cloudflared'
    }

    Write-Host 'Giữ cửa sổ này mở. Nhấn Ctrl+C để dừng.'
    $warned = $false
    while (-not $server.HasExited) {
        Start-Sleep -Seconds 1
        if ($tunnel -and $tunnel.HasExited -and -not $warned) {
            Write-Host 'Địa chỉ công khai đã ngắt. Nhấn Ctrl+C rồi chạy lại để lấy địa chỉ mới.' -ForegroundColor Yellow
            $warned = $true
        }
    }
    $code = $server.ExitCode
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    $code = 1
} finally {
    # Chỉ dừng những gì chính tệp này đã mở.
    foreach ($p in $tunnel, $server) {
        if ($p -and -not $p.HasExited) { & "$env:SystemRoot\System32\taskkill.exe" /F /T /PID $p.Id | Out-Null }
    }
}
exit $code

# Starts this folder's server (stopping an older copy that may still be running on port 5000) and opens the browser.
$here = Split-Path -Parent $MyInvocation.MyCommand.Path          # ...\billing
$want = (Get-Content (Join-Path $here 'VERSION.txt') -TotalCount 1).Trim()
$py   = Join-Path (Split-Path -Parent $here) '.venv\Scripts\pythonw.exe'
$url  = 'http://127.0.0.1:5000'
function Get-Running { try { Invoke-RestMethod "$url/api/version" -TimeoutSec 3 } catch { $null } }

$listen  = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue
$running = Get-Running
if ($listen -and (-not $running -or $running.version -ne $want -or $running.folder -ne $here)) {
    Write-Host 'An older copy of the program is running - replacing it with this version...'
    $listen | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 1
    $listen = $null
}
if (-not $listen) {
    Start-Process -WindowStyle Hidden $py -ArgumentList 'serve.py' -WorkingDirectory $here
    for ($i = 0; $i -lt 20 -and -not (Get-Running); $i++) { Start-Sleep -Milliseconds 500 }
}
Start-Process $url

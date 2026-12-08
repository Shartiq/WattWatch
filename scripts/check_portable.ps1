param([Parameter(Mandatory = $true)][string]$Archive)

$ErrorActionPreference = 'Stop'
$archivePath = (Resolve-Path -LiteralPath $Archive).Path
$staged = Join-Path ([System.IO.Path]::GetTempPath()) ('wattwatch-portable-' + [guid]::NewGuid().ToString('N'))
Expand-Archive -LiteralPath $archivePath -DestinationPath $staged
$app = Join-Path $staged 'WattWatch'
$exe = Join-Path $app 'WattWatch.exe'
$marker = Join-Path $staged 'smoke.json'

$private = @(Get-ChildItem -LiteralPath $app -File -Recurse -Force | Where-Object {
    $_.Name -match '^\.env(?:\.|$)|\.(?:sqlite3|sqlite|db)(?:-wal|-shm)?$'
})
if ($private.Count) { throw 'The archive contains configuration or history files.' }

$image = [System.IO.File]::ReadAllBytes($exe)
$pe = [System.BitConverter]::ToInt32($image, 60)
$subsystem = [System.BitConverter]::ToInt16($image, $pe + 24 + 68)
if ($subsystem -ne 2) { throw 'Expected the Windows GUI subsystem.' }

$start = [System.Diagnostics.ProcessStartInfo]::new($exe)
$start.UseShellExecute = $false
$start.CreateNoWindow = $true
$start.WorkingDirectory = $staged
$start.Environment['PATH'] = Join-Path $env:SystemRoot 'System32'
$start.Environment['QT_QPA_PLATFORM'] = 'offscreen'
$start.ArgumentList.Add('--smoke-test')
$start.ArgumentList.Add($marker)
$process = [System.Diagnostics.Process]::Start($start)
if (-not $process.WaitForExit(30000)) {
    $process.Kill()
    throw 'Portable smoke test timed out.'
}
$result = Get-Content -Raw -LiteralPath $marker | ConvertFrom-Json
if ($process.ExitCode -ne 0 -or $result.status -ne 'ok') {
    throw "Portable smoke test failed: $($result.message)"
}
"Portable smoke test passed: $($result.surfaces -join ', ')."

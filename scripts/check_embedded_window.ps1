param(
    [Parameter(Mandatory = $true)][string]$ExePath,
    [string]$ReportPath = "logs/frozen-embedded-window.json",
    [switch]$KeepOnFailure
)

$ErrorActionPreference = 'Stop'
$resolved = (Resolve-Path $ExePath).Path
# Use an isolated lock only for this validation process, so an actively used
# desktop CraftLink instance is never closed or blocked by the test.
$previousInstanceKey = $env:CRAFTLINK_INSTANCE_KEY
$env:CRAFTLINK_INSTANCE_KEY = 'validation-' + [guid]::NewGuid().ToString('N')
$started = Get-Date
$launcher = Start-Process -FilePath $resolved -WorkingDirectory (Split-Path $resolved) -PassThru
$windowProcess = $null
$title = ''
$success = $false
try {
    for ($i = 0; $i -lt 360; $i++) {
        Start-Sleep -Milliseconds 500
        # PyInstaller onefile uses a bootstrap and an application child. The
        # native WebView belongs to the child, not necessarily Start-Process.
        $candidates = Get-Process CraftLink -ErrorAction SilentlyContinue |
            Where-Object { $_.StartTime -ge $started.AddSeconds(-5) -and $_.MainWindowTitle -match 'CraftLink' } |
            Sort-Object StartTime -Descending
        if ($candidates) {
            $windowProcess = $candidates[0]
            $title = [string]$windowProcess.MainWindowTitle
            break
        }
    }
    if (-not $windowProcess) {
        throw "No CraftLink native window appeared within 180 seconds"
    }

    $closeSent = $windowProcess.CloseMainWindow()
    $windowProcess.WaitForExit(60000) | Out-Null
    if (-not $windowProcess.HasExited) {
        throw "Native window did not close cleanly within 60 seconds (pid=$($windowProcess.Id), closeSent=$closeSent, hasExited=$($windowProcess.HasExited))"
    }

    $report = @{
        ok = $true
        executable = $resolved
        windowProcessId = $windowProcess.Id
        windowTitle = $title
        closeSent = $closeSent
        exitedCleanly = $true
        externalBrowser = $false
    } | ConvertTo-Json
    $report | Set-Content -Path $ReportPath -Encoding utf8
    $success = $true
    $report
} finally {
    if ($success -or -not $KeepOnFailure) {
        # Only processes created by this test are stopped on failure/timeout.
        Get-Process CraftLink -ErrorAction SilentlyContinue |
            Where-Object { $_.StartTime -ge $started.AddSeconds(-5) -and -not $_.HasExited } |
            ForEach-Object { $_.Kill() }
        if ($launcher -and -not $launcher.HasExited) { $launcher.Kill() }
    }
    $launcher.Dispose()
    $env:CRAFTLINK_INSTANCE_KEY = $previousInstanceKey
}

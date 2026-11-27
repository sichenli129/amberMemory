# Start the amber memory server at Windows logon (run by the owner).
#
#   powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1 -Remove
#
# Creates the scheduled task "amber-memory-server" for the current user:
# at logon it runs  pythonw.exe -m amber_memory.server  (no window) from this
# repository, restarts it up to 3 times if it crashes, and never stops it for
# running too long. -Remove deletes the task. -StartNow also starts it at once.
# Priority 4 (normal): the default 7 runs the server below normal, and Windows then
# pages out its memory, so the first search after a quiet spell took over a second.

param(
    [switch]$Remove,
    [switch]$StartNow,
    [string]$Python = "C:\CSstuff\Minicoda3\python.exe"
)

$ErrorActionPreference = "Stop"
$TaskName = "amber-memory-server"
$Repo = Split-Path -Parent $PSScriptRoot

if ($Remove) {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Removed the task $TaskName."
    } else {
        Write-Host "There is no task $TaskName. Nothing changed."
    }
    exit 0
}

$Pythonw = Join-Path (Split-Path -Parent $Python) "pythonw.exe"
if (-not (Test-Path $Pythonw)) { throw "pythonw.exe not found next to $Python" }

Write-Host "About to create the scheduled task $TaskName for $env:USERNAME :"
Write-Host "  at logon run: `"$Pythonw`" -m amber_memory.server"
Write-Host "  in folder:    $Repo"
$answer = Read-Host "Create it? [y/N]"
if ($answer -ne "y") { Write-Host "Cancelled. Nothing changed."; exit 1 }

$action = New-ScheduledTaskAction -Execute $Pythonw -Argument "-m amber_memory.server" -WorkingDirectory $Repo
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -MultipleInstances IgnoreNew -Priority 4
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "amber memory server on 127.0.0.1 (C:\amberMemory)" -Force | Out-Null
Write-Host "Created. It starts at your next logon."

if ($StartNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Started now. Check with: python -m amber_memory server-status"
}

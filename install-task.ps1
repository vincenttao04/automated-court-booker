# Create the Windows Task Scheduler task that runs the court booker every night
#
# Run once from the app folder, after creating .env:
#   Right-click install-task.ps1 > Run with PowerShell
#   OR: powershell -ExecutionPolicy Bypass -File install-task.ps1
#
# Running it again replaces the existing task.

$ErrorActionPreference = "Stop"

$taskName = "automated-court-booker"
$appDir = $PSScriptRoot
$script = Join-Path $appDir "run_booker.bat"

if (-not (Test-Path $script)) {
    throw "run_booker.bat not found in $appDir"
}
if (-not (Test-Path (Join-Path $appDir ".env"))) {
    Write-Warning ".env not found - copy .env.example to .env and fill in your login before the first run"
}

# Daily at 23:58, just before the booking window opens at midnight
$trigger = New-ScheduledTaskTrigger -Daily -At "23:58"
# Store the time without a UTC offset, so it follows local time across daylight saving changes
$trigger.StartBoundary = (Get-Date "23:58").ToString("yyyy-MM-ddTHH:mm:ss")

# Run run_booker.bat from the app folder, so .env and config.json are found
$action = New-ScheduledTaskAction -Execute "`"$script`"" -WorkingDirectory $appDir

# Wake the computer to run, allow running on battery, and stop the task if it runs longer than 1 hour
$settings = New-ScheduledTaskSettingsSet -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)

# Run as the current user; they must be signed in (a locked screen or sleep is fine)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal -Force | Out-Null

Write-Host "Task '$taskName' created: runs run_booker.bat daily at 23:58"

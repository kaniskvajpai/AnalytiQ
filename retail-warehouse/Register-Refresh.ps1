# User-run, optional daily historical replay increment. Does not publish to Power BI Service.
param([string]$At="08:00")
$ErrorActionPreference="Stop"
$root=Split-Path -Parent $MyInvocation.MyCommand.Path
$task="AnalytiQ-Retail-Historical-Refresh"
if(Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue){throw "Task already exists. Inspect it in Task Scheduler; no existing task is overwritten."}
$time=[datetime]::ParseExact($At,"HH:mm",[System.Globalization.CultureInfo]::InvariantCulture)
$cmd=Join-Path $env:SystemRoot "System32\cmd.exe"
$args='/d /s /c ""'+(Join-Path $root "REFRESH_NEXT.bat")+'""'
$action=New-ScheduledTaskAction -Execute $cmd -Argument $args -WorkingDirectory $root
$trigger=New-ScheduledTaskTrigger -Daily -At $time
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable
$principal=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $task -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description "AnalytiQ replay one historical UCI month, isolated demo DB"
Write-Host "Registered daily local replay at $At (only when your session can run). Check runtime\replay_demo\scheduler.log. No Power BI Service refresh configured."

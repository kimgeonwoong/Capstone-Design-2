# 한 번만 실행: 로그인할 때마다 쓰레기 지도 서버가 자동으로 켜지게 등록하고, 8080 포트를 Tailscale/같은 네트워크에만 허용합니다.
# 사용: PowerShell을 "관리자 권한으로 실행" -> 이 폴더에서  .\install-autostart.ps1
$ErrorActionPreference = "Stop"
$cmd = Join-Path $PSScriptRoot "start-server.cmd"
$action  = New-ScheduledTaskAction -Execute $cmd -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "TrashMapServer" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
if (-not (Get-NetFirewallRule -DisplayName "TrashMap 8080" -ErrorAction SilentlyContinue)) {
  New-NetFirewallRule -DisplayName "TrashMap 8080" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow -RemoteAddress "100.64.0.0/10","LocalSubnet" | Out-Null
}
Write-Host "등록 완료. 지금 바로 켜려면: Start-ScheduledTask -TaskName TrashMapServer"
Write-Host "해제하려면: Unregister-ScheduledTask -TaskName TrashMapServer -Confirm:`$false"

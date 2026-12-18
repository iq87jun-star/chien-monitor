# Deriv DEMO auto-order setup (run once on the machine that places orders). Keys are typed into hidden prompts - never paste them in chat.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path; Set-Location $here; $env:PYTHONUTF8 = "1"
function Secret($label){ $sec = Read-Host $label -AsSecureString; return [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim() }
Write-Host "== 1. Deriv keys (hidden input; press Enter to keep the saved one)" -ForegroundColor Cyan
$a = Read-Host "Deriv App ID"; if ($a.Trim()) { [Environment]::SetEnvironmentVariable("DERIV_APP_ID", $a.Trim(), "User") }
$k = Secret "Deriv token (PAT, scope: trade)"; if ($k) { [Environment]::SetEnvironmentVariable("DERIV_PAT", $k, "User") }; $k = $null
Write-Host "== 2. Connection check (demo account only)" -ForegroundColor Cyan
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here "deriv_run.ps1") -Mode check
if ($LASTEXITCODE -ne 0) { Write-Host "CHECK FAILED (code $LASTEXITCODE). See run_deriv.log. Tasks were NOT registered." -ForegroundColor Red; Get-Content (Join-Path $here "run_deriv.log") -Tail 3; Read-Host "Press Enter to close"; exit 1 }
Get-Content (Join-Path $here "run_deriv.log") -Tail 1
Write-Host "== 3. Register tasks (hidden input: this Windows login password)" -ForegroundColor Cyan
$pw = Secret "Windows password"
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -MultipleInstances IgnoreNew
$jobs = @(,@("chien_deriv_0158","run","01:58")); $jobs += ,@("chien_deriv_0358","run","03:58"); $jobs += ,@("chien_deriv_0458","run","04:58"); $jobs += ,@("chien_deriv_0603","run","06:03"); $jobs += ,@("chien_deriv_0703","run","07:03")
foreach ($t in @("04:13","04:28","04:43","05:13","05:43")) { $jobs += ,@(("chien_deriv_" + $t.Replace(":","")),"run",$t) }   # v0.7: quarter-hour legs
$jobs += ,@("chien_deriv_0958","run","09:58"); $jobs += ,@("chien_deriv_settle_1310","settle","13:10")   # v0.8: Monday 10:00 leg (3h)
$jobs += ,@("chien_deriv_settle_0615","settle","06:15"); $jobs += ,@("chien_deriv_settle_0820","settle","08:20")
$ok = 0
foreach ($j in $jobs) {
  $act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $here 'deriv_run.ps1')`" -Mode $($j[1])" -WorkingDirectory $here
  try { Register-ScheduledTask -TaskName $j[0] -Action $act -Trigger (New-ScheduledTaskTrigger -Daily -At $j[2]) -Settings $set -User "$env:USERDOMAIN\$env:USERNAME" -Password $pw -Force -ErrorAction Stop | Out-Null; $ok++ }
  catch { Write-Host "FAILED: $($j[0]) $_" -ForegroundColor Red }
}
$pw = $null
Write-Host "tasks registered: $ok / $($jobs.Count)" -ForegroundColor $(if ($ok -eq $jobs.Count) { "Green" } else { "Yellow" })
& python (Join-Path $here "deriv_live.py") --plan
Write-Host "DONE (demo account only)" -ForegroundColor Green
Read-Host "Press Enter to close"

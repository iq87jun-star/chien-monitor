# FX DEMO setup (run once on the PC that has the demo MT5 terminal). Demo accounts only: the program refuses any non-demo account.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path; Set-Location $here; $env:PYTHONUTF8 = "1"
Write-Host "== 1. MT5 terminal of the DEMO account" -ForegroundColor Cyan
$cands = @(Get-ChildItem "C:\Program Files*\*\terminal64.exe" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
for ($i = 0; $i -lt $cands.Count; $i++) { Write-Host ("  [" + $i + "] " + $cands[$i]) }
$t = Read-Host "Number of the DEMO terminal above (or type the full path of terminal64.exe)"
if ($t -match '^\d+$' -and [int]$t -lt $cands.Count) { $t = $cands[[int]$t] }
if (-not (Test-Path $t)) { Write-Host "not found: $t" -ForegroundColor Red; Read-Host "Press Enter to close"; exit 1 }
$login = Read-Host "Demo account number (login) shown in that terminal"
if ($login -notmatch '^\d+$') { Write-Host "login must be a number" -ForegroundColor Red; Read-Host "Press Enter to close"; exit 1 }
$json = '{"terminal": ' + (ConvertTo-Json $t) + ', "login": ' + $login + '}'
[IO.File]::WriteAllText((Join-Path $here "fx_config.json"), $json, (New-Object Text.UTF8Encoding($false)))
Write-Host "== 2. Python package" -ForegroundColor Cyan
& python -c "import MetaTrader5" 2>$null; if ($LASTEXITCODE -ne 0) { & python -m pip install --quiet MetaTrader5 }
Write-Host "== 3. Connection check (demo account only)" -ForegroundColor Cyan
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here "fx_run.ps1") -Mode check
Get-Content (Join-Path $here "run_fx.log") -Tail 1
if ($LASTEXITCODE -ne 0) { Write-Host "CHECK FAILED. Tasks were NOT registered." -ForegroundColor Red; Read-Host "Press Enter to close"; exit 1 }
Write-Host "== 4. Register tasks (run while you are logged on; the MT5 terminal must stay open)" -ForegroundColor Cyan
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -MultipleInstances IgnoreNew
$jobs = @()
foreach ($x in @("23:58","01:58","09:53","11:43","22:58","00:58")) { $jobs += ,@(("chien_fx_" + $x.Replace(":","")),"run",$x) }
foreach ($x in @("05:45","05:50","10:05","10:07","00:01","01:01","02:01")) { $jobs += ,@(("chien_fx_close_" + $x.Replace(":","")),"close",$x) }
$ok = 0
foreach ($j in $jobs) {
  $act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$(Join-Path $here 'fx_run.ps1')`" -Mode $($j[1])" -WorkingDirectory $here
  try { Register-ScheduledTask -TaskName $j[0] -Action $act -Trigger (New-ScheduledTaskTrigger -Daily -At $j[2]) -Settings $set -Force -ErrorAction Stop | Out-Null; $ok++ }
  catch { Write-Host "FAILED: $($j[0]) $_" -ForegroundColor Red }
}
Write-Host "tasks registered: $ok / $($jobs.Count)" -ForegroundColor $(if ($ok -eq $jobs.Count) { "Green" } else { "Yellow" })
& python (Join-Path $here "fx_demo.py") --plan
Write-Host "DONE (demo account only)" -ForegroundColor Green
Read-Host "Press Enter to close"

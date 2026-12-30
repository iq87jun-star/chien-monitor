# Deriv: switch between DEMO (default) and the REAL account. Run on the machine that places orders.
#   On : powershell -ep bypass -f C:\chien\ops\deriv\deriv_real.ps1 -On
#   Off: powershell -ep bypass -f C:\chien\ops\deriv\deriv_real.ps1 -Off
param([switch]$On, [switch]$Off, [double]$Stake = 28, [double]$MaxDD = 930, [string]$Start = "2027-01-04")
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path; Set-Location $here; $env:PYTHONUTF8 = "1"
$cfg = Join-Path $here "deriv_config.json"
if ($Off) {
  if (Test-Path $cfg) { Remove-Item $cfg -Force }
  Write-Host "REAL mode OFF (demo account only)" -ForegroundColor Green
} elseif ($On) {
  Write-Host "This turns on REAL-MONEY orders on Deriv from $Start : stake $Stake USD per contract, no new order if the drawdown could pass $MaxDD USD with every open contract lost." -ForegroundColor Yellow
  $a = Read-Host "Type REAL to confirm (anything else cancels)"
  if ($a -cne "REAL") { Write-Host "cancelled (still demo)"; Read-Host "Press Enter to close"; exit 1 }
  $json = '{"account": "real", "real_confirm": "REAL-MONEY-I-UNDERSTAND", "stake": ' + $Stake.ToString([Globalization.CultureInfo]::InvariantCulture) + ', "max_dd": ' + $MaxDD.ToString([Globalization.CultureInfo]::InvariantCulture) + ', "start": "' + $Start + '"}'
  [IO.File]::WriteAllText($cfg, $json, (New-Object Text.UTF8Encoding($false)))
  Write-Host "REAL mode ON from $Start" -ForegroundColor Green
} else { Write-Host "Use -On or -Off. Current:"; if (Test-Path $cfg) { Get-Content $cfg } else { Write-Host "demo (no deriv_config.json)" } }
& python (Join-Path $here "deriv_live.py") --plan
Read-Host "Press Enter to close"

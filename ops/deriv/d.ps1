# short bootstrap: irm <raw>/ops/deriv/d.ps1 | iex
$d = "C:\chien\ops\deriv"; New-Item -ItemType Directory -Force $d | Out-Null
$raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/deriv"
foreach ($f in @('deriv_live.py','deriv_run.ps1','deriv_setup.ps1')) { Invoke-WebRequest "$raw/$f" -OutFile (Join-Path $d $f) -UseBasicParsing }
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $d "deriv_setup.ps1")

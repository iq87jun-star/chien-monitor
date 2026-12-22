# short bootstrap: irm <raw>/ops/fx/f.ps1 | iex
$d = "C:\chien\ops\fx"; New-Item -ItemType Directory -Force $d | Out-Null
$raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/fx"
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
foreach ($f in @('fx_demo.py','fx_run.ps1','fx_setup.ps1')) { Invoke-WebRequest "$raw/$f" -OutFile (Join-Path $d $f) -UseBasicParsing }
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $d "fx_setup.ps1")

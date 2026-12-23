# FX demo wrapper (called by scheduled tasks). Refreshes the files from GitHub (not right before an order), then runs fx_demo.py.
param([string]$Mode = "run")   # run / close / check / plan
$here = Split-Path -Parent $MyInvocation.MyCommand.Path; Set-Location $here
$raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/fx"
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; $env:PYTHONUTF8 = "1"
if ($Mode -ne "run" -and $Mode -ne "close") {
  foreach ($f in @('fx_demo.py','fx_run.ps1','fx_setup.ps1')) {
    try { Invoke-WebRequest ("$raw/$f" + "?t=" + (Get-Date).Ticks) -OutFile (Join-Path $here ($f + ".new")) -UseBasicParsing -TimeoutSec 8; Move-Item -Force (Join-Path $here ($f + ".new")) (Join-Path $here $f) } catch { break }
  }
}
$out = Join-Path $here "out"
$cfgp = Join-Path (Split-Path -Parent $here) "theoption\to_config.json"
if (Test-Path $cfgp) { try { $c = Get-Content $cfgp -Raw -Encoding UTF8 | ConvertFrom-Json; if ($c.out) { $out = Join-Path $c.out "fx" } } catch {} }
& python (Join-Path $here "fx_demo.py") "--$Mode" --out $out *>> (Join-Path $here "run_fx.log")
exit $LASTEXITCODE

# Deriv demo auto-order wrapper (called by scheduled tasks). Refreshes deriv_live.py from GitHub, then runs it.
param([string]$Mode = "run")   # run / settle / check / plan
$here = Split-Path -Parent $MyInvocation.MyCommand.Path; Set-Location $here
$raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/deriv"
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; $env:PYTHONUTF8 = "1"
if ($Mode -ne "run") {   # do not rewrite the program right before an order
  foreach ($f in @('deriv_live.py','deriv_run.ps1','deriv_setup.ps1','deriv_real.ps1')) {
    try { Invoke-WebRequest ("$raw/$f" + "?t=" + (Get-Date).Ticks) -OutFile (Join-Path $here ($f + ".new")) -UseBasicParsing -TimeoutSec 8; Move-Item -Force (Join-Path $here ($f + ".new")) (Join-Path $here $f) } catch { break }
  }
}
$out = Join-Path $here "out"
$cfgp = Join-Path (Split-Path -Parent $here) "theoption\to_config.json"
if (Test-Path $cfgp) { try { $c = Get-Content $cfgp -Raw -Encoding UTF8 | ConvertFrom-Json; if ($c.out) { $out = Join-Path $c.out "deriv" } } catch {} }
foreach ($n in @("DERIV_PAT","DERIV_APP_ID")) { if (-not (Get-Item "env:$n" -ErrorAction SilentlyContinue)) { $v = [Environment]::GetEnvironmentVariable($n, "User"); if ($v) { Set-Item "env:$n" $v } } }
& python (Join-Path $here "deriv_live.py") "--$Mode" --out $out *>> (Join-Path $here "run_deriv.log")
exit $LASTEXITCODE

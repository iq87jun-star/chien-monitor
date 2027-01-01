# 候補 4〜6(ドルカナダの下・金曜のユーロドルの下・ユーロドルの上)の実測の実行ラッパー(お試し口座だけ)。タスク chien_theoption_mid_* から呼ばれる。本番の発注(to_run.ps1・to_live.py)には触れない。
#   毎回 GitHub から to_mid.py と、土台に使う to_short.py を取り直してから動かす。取れなければ手元の版で続ける。使い方: to_mid.ps1 -Window nyn / l13 / list / check
param([string]$Window = "check")
$here = Split-Path -Parent $MyInvocation.MyCommand.Path; Set-Location $here
$raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/theoption"
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; $utf8 = New-Object Text.UTF8Encoding($false); $said = New-Object Collections.ArrayList
function Log([string]$s) { Write-Host $s; try { [IO.File]::AppendAllText((Join-Path $here "run_mid.log"), $s + "`r`n", $utf8) } catch { } }
try {   # 3 つとも最後まで取れた時だけ、まとめて置き換える(版が混ざらないように)。to_short.py は、つなぐ所と書く所に使う
  $files = @('to_short.py','to_mid.py','to_mid.ps1')
  foreach ($f in $files) { $n = Join-Path $here ($f + ".new"); Invoke-WebRequest ("$raw/$f" + "?t=" + (Get-Date).Ticks) -OutFile $n -UseBasicParsing -TimeoutSec 8 -ErrorAction Stop; if (-not (Get-Content $n -Raw -Encoding UTF8).TrimEnd().EndsWith("# end")) { throw "$f が途中で切れている" } }
  foreach ($f in $files) { Move-Item -Force -ErrorAction Stop (Join-Path $here ($f + ".new")) (Join-Path $here $f) }
} catch { Log "$(Get-Date -Format s) update failed $f : $_" }
foreach ($k in @("THEOPTION_API_KEY","CHIEN_RECORDS_REPO","CHIEN_RECORDS_TOKEN")) { if (-not [Environment]::GetEnvironmentVariable($k)) { [Environment]::SetEnvironmentVariable($k, [Environment]::GetEnvironmentVariable($k, "User")) } }
try { $env:THEOPTION_OUT = (Get-Content (Join-Path $here "to_config.json") -Raw -Encoding UTF8 | ConvertFrom-Json).out } catch { }
$env:PYTHONUTF8 = "1"; $old = $null; try { $old = [Console]::OutputEncoding; [Console]::OutputEncoding = $utf8 } catch { }   # 画面と記録の日本語が化けないように
$a = @(if ($Window -eq "check") { "--check" } else { "--window", $Window }); $global:LASTEXITCODE = $null; $began = Get-Date -Format s
try { & python (Join-Path $here "to_mid.py") @a 2>&1 | ForEach-Object { Log "$_"; [void]$said.Add("$_") } } catch { Log "$_"; [void]$said.Add("$_") }
$code = $LASTEXITCODE; if ($null -eq $code) { $code = 9 }   # 9 = python が動いていない
Log "$(Get-Date -Format s) mid window=$Window exit=$code"
if ($code -ne 12) {   # 12 = 出番の時間でない起動(夏と冬の両方の時刻に起こすため)。記録も送信もしない
  try {   # 1 回の動きを 1 行で記録に残す(始まり・終わり・窓・版・終わりの番号・最後の 4 行)
    $dir = Join-Path $env:THEOPTION_OUT "standby"; $v = [regex]::Match([IO.File]::ReadAllText((Join-Path $here "to_mid.py")), 'VERSION = "([^"]+)"').Groups[1].Value
    if ($Window -ne "check" -and $code -ne 6 -and (Test-Path $dir)) { $m = (@($said | Select-Object -Last 4) -join " / ") -replace '[,\r\n]', ' '; $row = "$began,$(Get-Date -Format s),$Window,$v,$code,$m`n"; foreach ($x in @("mid_runs.csv","mid_runs_b.csv")) { try { [IO.File]::AppendAllText((Join-Path $dir $x), $row, $utf8); break } catch { Log "$x : $_" } } }   # 表を Excel で開いている時などは、別の名前に残す
  } catch { Log "runs: $_" }
  if ($Window -ne "check" -and $env:CHIEN_RECORDS_REPO -and $env:CHIEN_RECORDS_TOKEN -and (Test-Path (Join-Path $here "to_sync.py"))) { try { & python (Join-Path $here "to_sync.py") 2>&1 | ForEach-Object { Log "$_" } } catch { Log "sync failed: $_" } }
}
if ($old) { try { [Console]::OutputEncoding = $old } catch { } }
exit $code
# end

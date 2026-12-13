# v1.53: (クラウドのサーバー)記録フォルダ(to_config.json の out)と Google ドライブの chien_ops\theoption を rclone で合わせる。2 分ごとにタスクから呼ばれる。取引はしない。
# 取り込み(ドライブ → サーバー)と書き出し(サーバー → ドライブ)の両方を「新しいほうだけ写す」(--update)で行う。消すことはしない。
# 予備の間: 本番の PC の記録(生きている印・発注の記録・落ち込みの決まりの状態)を受け取り、自分の記録(standby フォルダ)を送る。
# 本番に切り替えた後: 自分の記録を送り、予備になった PC は Google ドライブのアプリ経由で受け取る。
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$rc = Join-Path $here "rclone.exe"; $conf = Join-Path $here "rclone.conf"; $log = Join-Path $here "sync.log"
if (-not (Test-Path $rc) -or -not (Test-Path $conf)) { exit 0 }
try { $out = (Get-Content (Join-Path $here "to_config.json") -Raw -Encoding UTF8 | ConvertFrom-Json).out } catch { $out = $null }
if (-not $out) { $out = "C:\chien\out" }
New-Item -ItemType Directory -Force -Path $out | Out-Null
if ((Test-Path $log) -and (Get-Item $log).Length -gt 1MB) { Remove-Item $log -Force }
$remote = "gdrive:chien_ops/theoption"
$common = @("--config", $conf, "--update", "--max-size", "20M", "--transfers", "4", "--contimeout", "10s", "--timeout", "30s", "--retries", "1", "--log-file", $log, "--log-level", "NOTICE")
& $rc copy $remote $out --exclude "probe_*" --exclude "standby/**" @common
$r1 = $LASTEXITCODE
& $rc copy $out $remote --exclude "probe_*" @common
$r2 = $LASTEXITCODE
Add-Content -Path (Join-Path $here "sync_last.txt") -Value ("{0} pull={1} push={2}" -f (Get-Date -Format s), $r1, $r2)
if ((Get-Item (Join-Path $here "sync_last.txt")).Length -gt 200KB) { Set-Content (Join-Path $here "sync_last.txt") -Value "" }
exit ([Math]::Max($r1, $r2))

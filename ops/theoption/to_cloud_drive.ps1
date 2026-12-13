# v1.53: (クラウドのサーバーで 1 回)Google ドライブのアプリの代わりに rclone で記録フォルダを合わせる設定。取引はしない。
# 前提: 自宅の PC で to_drive_token.bat を実行し、できた rclone_token.txt をこのフォルダ(C:\chien\ops\theoption)に写してある。
# やること: rclone の取得 → 設定(rclone.conf)→ 接続の確認 → 通行証のファイルを削除 → 記録先を C:\chien\out に → 2 分ごとの同期のタスク(SYSTEM)→ 1 回目の同期と点検
$ErrorActionPreference = "Continue"
function Step($s){ Write-Host "`n=== $s ===" -ForegroundColor Cyan }
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
$raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/theoption"
$here = "C:\chien\ops\theoption"; Set-Location $here
$rc = Join-Path $here "rclone.exe"; $conf = Join-Path $here "rclone.conf"; $tokf = Join-Path $here "rclone_token.txt"

Step "1. rclone"
if (-not (Test-Path $rc)) {
  $zip = Join-Path $env:TEMP "rclone.zip"; $dir = Join-Path $env:TEMP "rclone_x"
  curl.exe -s -o $zip "https://downloads.rclone.org/rclone-current-windows-amd64.zip"
  if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }; Expand-Archive $zip -DestinationPath $dir
  Copy-Item (Get-ChildItem $dir -Recurse -Filter rclone.exe | Select-Object -First 1).FullName $rc
}
& $rc version | Select-Object -First 1
curl.exe -s -o (Join-Path $here "to_sync.ps1") "$raw/to_sync.ps1"

Step "2. Drive token -> rclone.conf"
if (Test-Path $tokf) {
  $tok = ([IO.File]::ReadAllText($tokf)).Trim().TrimStart([char]0xFEFF)
  if (-not $tok.StartsWith("{")) { Write-Host "rclone_token.txt does not look like a token. Make it again on the home PC (to_drive_token.bat)." -ForegroundColor Red; exit 1 }
  [IO.File]::WriteAllText($conf, "[gdrive]`r`ntype = drive`r`nscope = drive`r`ntoken = $tok`r`n", (New-Object Text.UTF8Encoding($false)))
} elseif (-not (Test-Path $conf)) { Write-Host "rclone_token.txt not found in $here. Run to_drive_token.bat on the home PC and copy the file here first." -ForegroundColor Red; exit 1 }
else { Write-Host "using existing rclone.conf" }

Step "3. Connection test"
$ls = & $rc lsf "gdrive:chien_ops/theoption" --max-depth 1 --config $conf 2>&1
if ($LASTEXITCODE -ne 0) { Write-Host "Cannot read the Drive folder: $($ls | Select-Object -First 3)" -ForegroundColor Red; exit 1 }
Write-Host ("Drive folder OK: " + @($ls).Count + " items") -ForegroundColor Green
if (Test-Path $tokf) { Remove-Item $tokf -Force; Write-Host "rclone_token.txt deleted (the token now lives in rclone.conf)" }

Step "4. Log folder = C:\chien\out"
$cfgPath = Join-Path $here "to_config.json"; $cfg = @{}
if (Test-Path $cfgPath) { $o = Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json; foreach ($k in $o.PSObject.Properties) { $cfg[$k.Name] = $k.Value } }
$cfg["out"] = "C:\chien\out"; if (-not $cfg.ContainsKey("role")) { $cfg["role"] = "standby" }; if (-not $cfg.ContainsKey("live_real")) { $cfg["live_real"] = $true }
New-Item -ItemType Directory -Force -Path $cfg["out"] | Out-Null
($cfg | ConvertTo-Json -Depth 5) | Set-Content $cfgPath -Encoding UTF8
Write-Host ("role = " + $cfg["role"])

Step "5. Sync task (every 2 minutes, runs as SYSTEM)"
$act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $here 'to_sync.ps1')`"" -WorkingDirectory $here
$trg = New-ScheduledTaskTrigger -Once -At (Get-Date).Date -RepetitionInterval (New-TimeSpan -Minutes 2)
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
$prn = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
try { Register-ScheduledTask -TaskName "chien_theoption_sync" -Action $act -Trigger $trg -Settings $set -Principal $prn -Force -ErrorAction Stop | Out-Null; Write-Host "registered: chien_theoption_sync" -ForegroundColor Green }
catch { Write-Host "FAILED: chien_theoption_sync $_" -ForegroundColor Red }

Step "6. First sync (may take a minute) and check"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here "to_sync.ps1")
Write-Host ("sync exit code: " + $LASTEXITCODE + "  (0 = OK)")
$hb = Join-Path $cfg["out"] "_diag\heartbeat_primary.json"
if (Test-Path $hb) { Write-Host ("primary heartbeat: " + (Get-Content $hb -Raw)) -ForegroundColor Green } else { Write-Host "primary heartbeat not found yet (the home PC writes it on its next run)" -ForegroundColor Yellow }
$env:PYTHONUTF8 = "1"; & python (Join-Path $here "to_live.py") --preflight
Write-Host "`nDONE. Tell the chat: drive sync done. (Never paste the token into the chat.)" -ForegroundColor Green

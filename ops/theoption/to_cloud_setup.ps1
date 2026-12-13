# v1.51: クラウドのサーバー(AWS Lightsail・Windows Server)を「予備」として用意する初回セットアップ。取引はしない。
# やること: 時間帯を東京に → 最新の取得(v1.51 以上でなければ中止)→ 役割を予備に → Python → 実口座の API キー(画面に出さない)
#          → Discord のウェブフック(画面に出さない)→ Google ドライブ(記録先)→ 点検と測定のタスク登録 → 1 回目の点検
# 予備は発注も取り込みもしない(to_live.py v1.51)。発注のタスク(live / live_settle)は登録しない。
$ErrorActionPreference = "Continue"
function Step($s){ Write-Host "`n=== $s ===" -ForegroundColor Cyan }
function Secret($label){ $sec = Read-Host $label -AsSecureString; return [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim() }
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
$raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/theoption"
$here = "C:\chien\ops\theoption"; New-Item -ItemType Directory -Force -Path $here | Out-Null; Set-Location $here

Step "1. Time zone = Tokyo, sync clock"
tzutil /s "Tokyo Standard Time"; w32tm /resync 2>$null | Out-Null
Write-Host ("Now: " + (Get-Date -Format "yyyy-MM-dd HH:mm:ss"))

Step "2. Download latest program"
foreach ($f in @('to_probe.py','to_summarize.py','to_setup.ps1','to_run.ps1','to_tenbai.py','to_live.py','to_setdiscord.bat','to_setdiscord.ps1','to_role.ps1','to_role_primary.bat','to_role_standby.bat','to_setkey_real.bat','to_setkey_real.ps1')) {
  try { Invoke-WebRequest ("$raw/$f" + "?t=" + (Get-Date).Ticks) -OutFile (Join-Path $here $f) -UseBasicParsing -TimeoutSec 30 } catch { Write-Host "download failed: $f" -ForegroundColor Yellow }
}
$ver = (Select-String -Path (Join-Path $here "to_live.py") -Pattern '^VERSION = "([0-9.]+)"').Matches[0].Groups[1].Value
Write-Host "to_live.py v$ver"
if ([version]$ver -lt [version]"1.51") { Write-Host "to_live.py is older than v1.51 (standby role not merged yet). Merge v1.51 first, then run again. Stopped." -ForegroundColor Red; exit 1 }

Step "3. Role = STANDBY (no orders)"
$cfgPath = Join-Path $here "to_config.json"
$cfg = @{ out = (Join-Path "C:\chien" "out"); live_real = $true; role = "standby" }
$cfg | ConvertTo-Json | Set-Content $cfgPath -Encoding UTF8
Write-Host "role = standby (never places orders; checks and alerts only)" -ForegroundColor Green

Step "4. Python"
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  $f = Join-Path $env:TEMP "python-3.11.9-amd64.exe"
  Invoke-WebRequest "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe" -OutFile $f -UseBasicParsing
  Start-Process -Wait -FilePath $f -ArgumentList "/quiet","InstallAllUsers=1","PrependPath=1","Include_test=0"
  $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
}
$env:PYTHONUTF8 = "1"; & python --version; & python -m pip install --quiet --upgrade websockets; Write-Host "websockets OK"

Step "5. theoption REAL API key (hidden input)"
if (-not [Environment]::GetEnvironmentVariable("THEOPTION_API_KEY_REAL", "User")) {
  Write-Host "Paste the same REAL API key as your PC and press Enter (used only for read-only checks)"
  $k = Secret "API key (real)"; if ($k) { [Environment]::SetEnvironmentVariable("THEOPTION_API_KEY_REAL", $k, "User") }
} else { Write-Host "already set" }
$env:THEOPTION_API_KEY_REAL = [Environment]::GetEnvironmentVariable("THEOPTION_API_KEY_REAL", "User")

Step "6. Discord webhook (hidden input)"
if (-not [Environment]::GetEnvironmentVariable("THEOPTION_DISCORD_WEBHOOK", "User")) {
  Write-Host "Paste the Discord webhook URL and press Enter (or just Enter to skip; set later with to_setdiscord.bat)"
  $u = Secret "Webhook URL"
  if ($u -match '^https://(ptb\.|canary\.)?discord(app)?\.com/api/webhooks/') { [Environment]::SetEnvironmentVariable("THEOPTION_DISCORD_WEBHOOK", $u, "User") } elseif ($u) { Write-Host "Not a Discord webhook URL - not saved" -ForegroundColor Yellow }
}
$env:THEOPTION_DISCORD_WEBHOOK = [Environment]::GetEnvironmentVariable("THEOPTION_DISCORD_WEBHOOK", "User")
if ($env:THEOPTION_DISCORD_WEBHOOK) { & python (Join-Path $here "to_live.py") --discord-test }

Step "7. Google Drive (log folder, and to watch the primary PC)"
function FindDrive { foreach ($d in (Get-PSDrive -PSProvider FileSystem)) { foreach ($n in @("マイドライブ","My Drive")) { $p = Join-Path $d.Root $n; if (Test-Path $p) { return (Join-Path $p "chien_ops\theoption") } } }; return $null }
$out = FindDrive
$useRclone = Test-Path (Join-Path $here "rclone.conf")   # v1.53: rclone で合わせる設定(to_cloud_drive.ps1)が済んでいれば、Google ドライブのアプリは使わない
if ($useRclone) { $out = $null; Write-Host "rclone sync is configured -> log folder C:\chien\out (synced to Drive every 2 minutes)" -ForegroundColor Green }
if (-not $out -and -not $useRclone) {
  $g = Join-Path $env:TEMP "GoogleDriveSetup.exe"
  try { Invoke-WebRequest "https://dl.google.com/drive-file-stream/GoogleDriveSetup.exe" -OutFile $g -UseBasicParsing; Start-Process -Wait -FilePath $g -ArgumentList "--silent","--desktop_shortcut" } catch { Write-Host "Google Drive install failed: $_" -ForegroundColor Yellow }
  Start-Process "C:\Program Files\Google\Drive File Stream\launch.bat" -ErrorAction SilentlyContinue
  Write-Host "When the Google Drive sign-in window appears, sign in with the SAME Google account as your PC." -ForegroundColor Yellow
  Read-Host "After sign-in finishes and Google Drive appears in Explorer, press Enter"
  for ($i = 0; $i -lt 12 -and -not $out; $i++) { $out = FindDrive; if (-not $out) { Start-Sleep 5 } }
}
if ($out) { $cfg.out = $out; Write-Host "Log folder: $out" -ForegroundColor Green } elseif ($useRclone) { } else { Write-Host "Google Drive not found -> logging to C:\chien\out (cannot watch the primary PC; run this setup again later to switch)" -ForegroundColor Yellow }
New-Item -ItemType Directory -Force -Path $cfg.out | Out-Null
$cfg | ConvertTo-Json | Set-Content $cfgPath -Encoding UTF8

Step "8. Register check tasks (run even when logged off / after reboot)"
Write-Host "Enter this Windows login password (Administrator), so tasks run while logged off (hidden input)"
$pw = Secret "Windows password"
$ps = "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $here 'to_run.ps1')`""
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
$jobs = @(,@("chien_theoption_envcheck", "live_envcheck", $null))   # 先頭のカンマが無いと 1 段に平らにされ、タスク名が 1 文字になる(12/12 の初回で発生)
foreach ($t in @("23:50","00:50","01:50","04:50","07:50","09:45")) { $jobs += ,@(("chien_theoption_preflight_" + $t.Replace(":","")), "live_preflight", $t) }
foreach ($n in @("c","l")) { Unregister-ScheduledTask -TaskName $n -Confirm:$false -ErrorAction SilentlyContinue }   # 初回の不具合で出来た可能性のある名前を消す
schtasks /Delete /TN chien_theoption_envcheck /F 2>$null | Out-Null   # ログオン中だけ動く形で登録されていたら作り直す
# v1.52: 発注・取り込みのタスクも登録する(一覧は to_probe.py の EXTRA_TASKS と同じ)。予備の間は起動しても何もしない(to_live.py が役割を見て止まる)。
#   本番に切り替える時は to_role_primary.bat だけでよい。行の形: 名前 曜日(- は毎日) 時刻 モード
$rows = & python -c "import to_probe as P; D={'MON':'Monday','TUE':'Tuesday','WED':'Wednesday','THU':'Thursday','FRI':'Friday'}; [print(n, D.get(d,'-'), t, m) for n,d,t,m in P.EXTRA_TASKS if m.startswith('live')]"
foreach ($r in $rows) { $f = "$r".Trim().Split(" "); if ($f.Count -eq 4) { $jobs += ,@($f[0], $f[3], $f[2], $f[1]) } }
$okN = 0; $ngN = 0
foreach ($j in $jobs) {
  $act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "$ps -Mode $($j[1])" -WorkingDirectory $here
  if (-not $j[2]) { $trg = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddMinutes(20) -RepetitionInterval (New-TimeSpan -Minutes 30) }
  elseif ($j.Count -ge 4 -and $j[3] -ne "-") { $trg = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $j[3] -At $j[2] }
  else { $trg = New-ScheduledTaskTrigger -Daily -At $j[2] }
  try { Register-ScheduledTask -TaskName $j[0] -Action $act -Trigger $trg -Settings $set -User "$env:USERDOMAIN\$env:USERNAME" -Password $pw -Force -ErrorAction Stop | Out-Null; $okN++ }
  catch { Write-Host "FAILED: $($j[0]) $_" -ForegroundColor Red; $ngN++ }
}
$pw = $null
Write-Host "tasks registered: $okN  failed: $ngN  (order tasks do nothing while this machine is STANDBY)" -ForegroundColor $(if ($ngN) { "Yellow" } else { "Green" })

Step "9. First check (no orders)"
& python (Join-Path $here "to_live.py") --preflight
Write-Host "`nDONE. Tell the chat: cloud setup done. (Never paste keys, URLs or passwords into the chat.)" -ForegroundColor Green
Read-Host "Press Enter to close"

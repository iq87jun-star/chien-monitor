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
foreach ($f in @('to_probe.py','to_summarize.py','to_setup.ps1','to_run.ps1','to_tenbai.py','to_live.py','to_setdiscord.bat','to_setdiscord.ps1','to_role.ps1','to_role_primary.bat','to_role_standby.bat','to_setkey_real.bat','to_setkey_real.ps1','to_sync.ps1')) {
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

Step "5. Settings from your home PC (API key + Discord + Drive pass, in one copy)"
# v1.54: 自宅の PC で to_drive_token.ps1 を実行すると、API キー・Discord の URL・Google ドライブの通行証をひとまとめにしてクリップボードに入れる。
#   リモートデスクトップはクリップボードを共有するので、ここでは Enter を押すだけで受け取れる。受け取った後はクリップボードを空にする。
$rc = Join-Path $here "rclone.exe"; $conf = Join-Path $here "rclone.conf"
$haveKey = [bool][Environment]::GetEnvironmentVariable("THEOPTION_API_KEY_REAL", "User")
if (-not $haveKey -or -not (Test-Path $conf)) {
  Write-Host "On your HOME PC: run the one line for the PC (to_drive_token.ps1), allow Google in the browser, and wait for 'copied'." -ForegroundColor Yellow
  Read-Host "Then come back to this window and press Enter (or just press Enter to skip)"
  $b = ""; try { $b = [string](Get-Clipboard -Raw) } catch { }
  if (-not $b -or -not $b.Trim().StartsWith("CHIEN1:")) { $b = Secret "Nothing found in the clipboard. Paste the bundle here (or Enter to skip)" }
  $b = "$b".Trim()
  if ($b.StartsWith("CHIEN1:")) {
    try {
      $j = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b.Substring(7))) | ConvertFrom-Json
      if ($j.key) { [Environment]::SetEnvironmentVariable("THEOPTION_API_KEY_REAL", [string]$j.key, "User"); Write-Host "API key: received" -ForegroundColor Green }
      if ($j.discord -and ([string]$j.discord -match '^https://(ptb\.|canary\.)?discord(app)?\.com/api/webhooks/')) { [Environment]::SetEnvironmentVariable("THEOPTION_DISCORD_WEBHOOK", [string]$j.discord, "User"); Write-Host "Discord: received" -ForegroundColor Green }
      if ($j.token -and ([string]$j.token).StartsWith("{")) { [IO.File]::WriteAllText($conf, "[gdrive]`r`ntype = drive`r`nscope = drive`r`ntoken = $([string]$j.token)`r`n", (New-Object Text.UTF8Encoding($false))); Write-Host "Drive pass: received" -ForegroundColor Green }
    } catch { Write-Host "Could not read the bundle: $_" -ForegroundColor Red }
    try { Set-Clipboard -Value " " } catch { }
  } else { Write-Host "skipped (you can run this setup again later)" -ForegroundColor Yellow }
  $b = $null; $j = $null
}

Step "5b. theoption REAL API key (only if still missing)"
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

Step "7. Google Drive sync (rclone, every 2 minutes)"
# v1.54: このサーバーのブラウザーでは Google にログインできないので、Google ドライブのアプリは使わない。通行証(rclone.conf)があれば rclone で合わせる。
$cfg.out = "C:\chien\out"; New-Item -ItemType Directory -Force -Path $cfg.out | Out-Null
$cfg | ConvertTo-Json | Set-Content $cfgPath -Encoding UTF8
if (Test-Path $conf) {
  if (-not (Test-Path $rc)) {
    $zip = Join-Path $env:TEMP "rclone.zip"; $dir = Join-Path $env:TEMP "rclone_x"
    curl.exe -s -o $zip "https://downloads.rclone.org/rclone-current-windows-amd64.zip"
    if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }; Expand-Archive $zip -DestinationPath $dir
    Copy-Item (Get-ChildItem $dir -Recurse -Filter rclone.exe | Select-Object -First 1).FullName $rc
  }
  $ls = & $rc lsf "gdrive:chien_ops/theoption" --max-depth 1 --config $conf 2>&1
  if ($LASTEXITCODE -ne 0) { Write-Host "Cannot read the Drive folder: $($ls | Select-Object -First 3)" -ForegroundColor Red }
  else {
    Write-Host ("Drive folder OK: " + @($ls).Count + " items") -ForegroundColor Green
    $sact = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $here 'to_sync.ps1')`"" -WorkingDirectory $here
    $strg = New-ScheduledTaskTrigger -Once -At (Get-Date).Date -RepetitionInterval (New-TimeSpan -Minutes 2)
    $sset = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
    $sprn = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    try { Register-ScheduledTask -TaskName "chien_theoption_sync" -Action $sact -Trigger $strg -Settings $sset -Principal $sprn -Force -ErrorAction Stop | Out-Null; Write-Host "registered: chien_theoption_sync" -ForegroundColor Green }
    catch { Write-Host "FAILED: chien_theoption_sync $_" -ForegroundColor Red }
    Write-Host "first sync (may take a minute)..."
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here "to_sync.ps1"); Write-Host ("sync exit code: " + $LASTEXITCODE + "  (0 = OK)")
    $hb = Join-Path $cfg.out "_diag\heartbeat_primary.json"
    if (Test-Path $hb) { Write-Host ("primary heartbeat: " + (Get-Content $hb -Raw)) -ForegroundColor Green } else { Write-Host "primary heartbeat not found yet" -ForegroundColor Yellow }
  }
} else { Write-Host "No Drive pass -> logging to C:\chien\out only (cannot watch the home PC). Run this setup again after the PC step." -ForegroundColor Yellow }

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

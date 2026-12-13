# 追補288: (自宅の PC で 1 回)記録専用の GitHub リポジトリとの同期を設定し、クラウドのサーバーに渡す設定をクリップボードに入れる。取引はしない。
# 先に GitHub で: (1) 非公開のリポジトリ(例 chien-records)を「Add a README file」に印を付けて作る。
#                 (2) Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token
#                     Repository access = Only select repositories → そのリポジトリだけ / Permissions → Repository permissions → Contents = Read and write
# この鍵は、そのリポジトリの中身の読み書きだけができる(ほかのリポジトリや Google には触れない)。チャットやメールには貼らない。
$here = "C:\chien\ops\theoption"; if ($MyInvocation.MyCommand.Path) { $here = Split-Path -Parent $MyInvocation.MyCommand.Path }; Set-Location $here
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
$raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/theoption"
function Secret($label){ $sec = Read-Host $label -AsSecureString; return [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim() }
$repo = [Environment]::GetEnvironmentVariable("CHIEN_RECORDS_REPO", "User"); $tok = [Environment]::GetEnvironmentVariable("CHIEN_RECORDS_TOKEN", "User")
if (-not $repo) { $repo = Read-Host "記録用のリポジトリ(そのまま Enter で iq87jun-star/chien-records)"; if (-not $repo) { $repo = "iq87jun-star/chien-records" } }
if (-not $tok) { Write-Host "GitHub で作った鍵(github_pat_ で始まる)を貼り付けて Enter(画面には表示されない)"; $tok = Secret "鍵" }
if (-not $tok) { Write-Host "鍵が空。中止" -ForegroundColor Red; exit 1 }
try { $r = Invoke-RestMethod -Uri "https://api.github.com/repos/$repo" -Headers @{ Authorization = "Bearer $tok"; "User-Agent" = "chien-records-sync" } -TimeoutSec 20 }
catch { Write-Host "リポジトリ $repo を読めません。名前と鍵の権限(そのリポジトリ・Contents = Read and write)を確かめてください: $($_.Exception.Message)" -ForegroundColor Red; exit 1 }
if (-not $r.private) { Write-Host "このリポジトリは公開です。非公開(Private)にしてからやり直してください。中止" -ForegroundColor Red; exit 1 }
[Environment]::SetEnvironmentVariable("CHIEN_RECORDS_REPO", $repo, "User"); [Environment]::SetEnvironmentVariable("CHIEN_RECORDS_TOKEN", $tok, "User")
$env:CHIEN_RECORDS_REPO = $repo; $env:CHIEN_RECORDS_TOKEN = $tok; $env:PYTHONUTF8 = "1"
Write-Host "保存しました($repo・非公開)。1 回目の同期をします(初回は数分かかることがあります)..." -ForegroundColor Green
foreach ($f in @("to_sync.py", "to_run.ps1")) { try { Invoke-WebRequest ("$raw/$f" + "?t=" + (Get-Date).Ticks) -OutFile (Join-Path $here ($f + ".new")) -UseBasicParsing -TimeoutSec 30; Move-Item -Force (Join-Path $here ($f + ".new")) (Join-Path $here $f) } catch { Write-Host "取得できない: $f" -ForegroundColor Yellow } }
try { $env:THEOPTION_OUT = (Get-Content (Join-Path $here "to_config.json") -Raw -Encoding UTF8 | ConvertFrom-Json).out } catch { }
for ($i = 0; $i -lt 6; $i++) { & python (Join-Path $here "to_sync.py"); if ($LASTEXITCODE -eq 0 -and -not ((Get-Content (Join-Path $here "sync_last.txt") -Tail 1) -match '"skip": [1-9]')) { break } }
$key = [Environment]::GetEnvironmentVariable("THEOPTION_API_KEY_REAL", "User"); $dc = [Environment]::GetEnvironmentVariable("THEOPTION_DISCORD_WEBHOOK", "User")
Write-Host ("実口座の API キー: " + $(if ($key) { "あり" } else { "なし(この PC に未設定)" })); Write-Host ("Discord のウェブフック: " + $(if ($dc) { "あり" } else { "なし(あとで設定できる)" }))
$bundle = "CHIEN1:" + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes((@{ key = "$key"; discord = "$dc"; records_repo = "$repo"; records_token = "$tok" } | ConvertTo-Json -Compress)))
Set-Clipboard -Value $bundle; $bundle = $null; $tok = $null; $key = $null
Write-Host "`nこの PC の設定は完了。以後、発注や測定のたびに記録が GitHub に送られます。" -ForegroundColor Green
Write-Host "サーバー用の設定をコピーしました。サーバー(リモートデスクトップ)の画面に戻って Enter を押してください(ほかのものをコピーする前に)。" -ForegroundColor Green

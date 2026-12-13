# v1.54: (自宅の PC で 1 回)クラウドのサーバーに渡す設定をひとまとめにして、クリップボードに入れる。取引はしない。
# 中身: この PC に保存してある実口座の API キー・Discord のウェブフック(設定済みなら)・Google ドライブの通行証(rclone のトークン。この PC のブラウザーでログインして作る)。
# サーバーのブラウザーでは Google にログインできない(「安全でない可能性」で拒否される)ため、信頼されているこの PC で作って渡す。
# 使い方: 先にサーバー(リモートデスクトップ)でセットアップを始め、「press Enter」で止まったらこの PC でこれを実行 →「コピーしました」と出たらサーバーの画面で Enter。
# 注意: 通行証はこの Google アカウントのドライブ全体を読み書きできる。チャットやメールに貼らない。ファイルには残さない(サーバーが受け取った後、クリップボードは空になる)。
#       取り消したい時: Google アカウント → セキュリティ → サードパーティ製のアプリとサービス → rclone → アクセス権を削除。
$here = "C:\chien\ops\theoption"; if ($MyInvocation.MyCommand.Path) { $here = Split-Path -Parent $MyInvocation.MyCommand.Path }; Set-Location $here
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
$key = [Environment]::GetEnvironmentVariable("THEOPTION_API_KEY_REAL", "User"); $dc = [Environment]::GetEnvironmentVariable("THEOPTION_DISCORD_WEBHOOK", "User")
Write-Host ("実口座の API キー: " + $(if ($key) { "あり" } else { "なし(この PC に未設定)" })) -ForegroundColor $(if ($key) { "Green" } else { "Yellow" })
Write-Host ("Discord のウェブフック: " + $(if ($dc) { "あり" } else { "なし(あとで設定できる)" }))
$rc = Join-Path $here "rclone.exe"
if (-not (Test-Path $rc)) {
  Write-Host "rclone(同期の道具)を取得します..."
  $zip = Join-Path $env:TEMP "rclone.zip"; $dir = Join-Path $env:TEMP "rclone_x"
  Invoke-WebRequest "https://downloads.rclone.org/rclone-current-windows-amd64.zip" -OutFile $zip -UseBasicParsing
  if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }; Expand-Archive $zip -DestinationPath $dir
  Copy-Item (Get-ChildItem $dir -Recurse -Filter rclone.exe | Select-Object -First 1).FullName $rc
}
Write-Host "ブラウザーが開きます。記録に使っている Google アカウントを選び、「許可」を押してください。" -ForegroundColor Yellow
Write-Host "(「Success!」と出たらブラウザーは閉じてかまいません。この画面はそのまま待つ)"
$o = (& $rc authorize "drive" 2>&1 | Out-String)
$tok = ""; $m = [regex]::Match($o, '(?s)--->\s*(.+?)\s*<---')
if ($m.Success) {
  $tok = $m.Groups[1].Value.Trim()
  if (-not $tok.StartsWith("{")) { try { $j = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($tok)) | ConvertFrom-Json; if ($j.token) { $tok = [string]$j.token } } catch { } }
}
if (-not $tok.StartsWith("{")) { Write-Host "Google ドライブの通行証を作れませんでした(API キーだけ渡します)。画面は送らずに、「通行証が作れない」とだけ伝えてください。" -ForegroundColor Red; $tok = "" }
$bundle = "CHIEN1:" + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes((@{ key = "$key"; discord = "$dc"; token = "$tok" } | ConvertTo-Json -Compress)))
Set-Clipboard -Value $bundle; $bundle = $null; $tok = $null; $key = $null
Write-Host "`nコピーしました。サーバー(リモートデスクトップ)の画面に戻って Enter を押してください。" -ForegroundColor Green
Write-Host "(ほかのものをコピーする前に行う。中身はチャットやメモに貼らない)"

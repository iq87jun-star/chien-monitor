# v1.53: (自宅の PC で 1 回だけ)クラウドのサーバーが Google ドライブの記録フォルダを読み書きするための「通行証」(rclone のトークン)を作る。取引はしない。
# サーバーのブラウザーでは Google にログインできない(「安全でない可能性」で拒否される)ため、信頼されているこの PC のブラウザーでログインし、
# できた通行証をファイル(rclone_token.txt)に保存する。そのファイルをサーバーの C:\chien\ops\theoption に写し、サーバーで to_cloud_drive.ps1 を実行する。
# 注意: 通行証はこの Google アカウントのドライブ全体を読み書きできる。チャットやメールに貼らない。サーバーに写したら、この PC の rclone_token.txt は消す。
#       取り消したい時: Google アカウント → セキュリティ → サードパーティ製のアプリとサービス → rclone → アクセス権を削除。
$here = Split-Path -Parent $MyInvocation.MyCommand.Path; Set-Location $here
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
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
$m = [regex]::Match($o, '(?s)--->\s*(.+?)\s*<---')
if (-not $m.Success) { Write-Host "通行証を読み取れませんでした。もう一度実行してください。" -ForegroundColor Red; exit 1 }
$tok = $m.Groups[1].Value.Trim()
if (-not $tok.StartsWith("{")) {   # 新しい版が別の形(base64)で出した場合は、中の token を取り出す
  try { $j = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($tok)) | ConvertFrom-Json; if ($j.token) { $tok = [string]$j.token } } catch { }
}
if (-not $tok.StartsWith("{")) { Write-Host "通行証の形が想定と違います。この画面は送らずに、「形が違う」とだけ伝えてください。" -ForegroundColor Red; exit 1 }
$f = Join-Path $here "rclone_token.txt"; [IO.File]::WriteAllText($f, $tok, (New-Object Text.UTF8Encoding($false)))
Write-Host "`n通行証を保存しました: $f" -ForegroundColor Green
Write-Host "次: このファイルをコピーして、サーバー(リモートデスクトップ)の C:\chien\ops\theoption に貼り付ける。"
Write-Host "    貼り付けたら、この PC の rclone_token.txt は削除する。中身はチャットに貼らない。"
Start-Process explorer.exe "/select,`"$f`""

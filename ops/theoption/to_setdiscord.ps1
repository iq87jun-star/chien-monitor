# v1.51: Discord のウェブフックの URL の入力だけを行う(画面に出さない・ユーザー環境変数に保存)→ テストの通知を 1 回送る。取引しない。
$here = Split-Path -Parent $MyInvocation.MyCommand.Path; Set-Location $here
Write-Host "Discord → 通知を受けたいチャンネルの設定(歯車)→ 連携サービス → ウェブフック → 新しいウェブフック → ウェブフックURLをコピー"
Write-Host "コピーした URL を貼り付けて Enter(画面には表示されない。チャットには貼らないでください)"
$sec = Read-Host "ウェブフックURL" -AsSecureString
$url = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)).Trim()
if (-not ($url -match '^https://(ptb\.|canary\.)?discord(app)?\.com/api/webhooks/')) { Write-Host "Discord のウェブフックの URL ではありません。中止" -ForegroundColor Red; exit 1 }
[Environment]::SetEnvironmentVariable("THEOPTION_DISCORD_WEBHOOK", $url, "User"); $env:THEOPTION_DISCORD_WEBHOOK = $url
Write-Host "保存しました。テストの通知を送ります..."
& python (Join-Path $here "to_live.py") --discord-test

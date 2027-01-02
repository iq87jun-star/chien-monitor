# 短期の商品の実測(お試し口座だけ)を、自宅の PC に入れる。使い方: irm <raw>/ops/theoption/s.ps1 | iex   何度実行しても同じ結果になる
$d = "C:\chien\ops\theoption"; $raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/theoption"
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; $ng = $null; $before = "前に入れた分があれば、そのままです"; $cfg = $null; $run = Join-Path $d "to_short.ps1"; $files = @('to_short.py','to_short.ps1'); $code = $null
try { $cfg = Get-Content (Join-Path $d "to_config.json") -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json } catch { }
if (-not $cfg -or -not (Test-Path (Join-Path $d "to_live.py"))) { $ng = "$d に theoption のプログラムと設定がありません。" }
elseif ($cfg.role -ne "standby" -or $cfg.demo_on_standby -ne $true) { $ng = "このパソコンは、お試し口座を動かしている自宅の PC ではありません(サーバーには入れません)。" }
elseif (-not [Environment]::GetEnvironmentVariable("THEOPTION_API_KEY", "User")) { $ng = "このパソコンにはお試し口座の鍵がありません。" }
if (-not $ng) {   # 2 つとも最後まで取れた時だけ、置き換える
  try {
    foreach ($f in $files) { $n = Join-Path $d ($f + ".new"); Invoke-WebRequest ("$raw/$f" + "?t=" + (Get-Date).Ticks) -OutFile $n -UseBasicParsing -TimeoutSec 30; if (-not (Get-Content $n -Raw -Encoding UTF8).TrimEnd().EndsWith("# end")) { throw "$f が途中で切れています" } }
    foreach ($f in $files) { Move-Item -Force (Join-Path $d ($f + ".new")) (Join-Path $d $f) }
  } catch { $ng = "プログラムを取れませんでした: $_" }
}
if (-not $ng) { & powershell -NoProfile -ExecutionPolicy Bypass -File $run -Window check; $code = $LASTEXITCODE; if (@(0, 4) -notcontains $code) { $ng = "確かめが通りませんでした(番号 $code)。" } }
if (-not $ng) {
  $made = New-Object Collections.ArrayList
  try {
    function Reg([string]$name, $trigger, [string]$win, [int]$hours, [string]$end) {   # $end を過ぎたら、もう起動しない(過ぎてから入れ直した時は、その分は登録しない)
      if ((Get-Date) -ge [datetime]$end) { Unregister-ScheduledTask -TaskName "chien_theoption_short_$name" -Confirm:$false -ErrorAction SilentlyContinue; return }
      [void]$made.Add($name)
      foreach ($x in $trigger) { $x.EndBoundary = $end }
      $set = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours $hours) -MultipleInstances IgnoreNew
      $act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$run`" -Window $win" -WorkingDirectory $d
      Register-ScheduledTask -TaskName "chien_theoption_short_$name" -Action $act -Trigger $trigger -Settings $set -Force -ErrorAction Stop | Out-Null
    }
    Reg "fix" @("09:43","09:50" | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ }) "fix" 1 "2027-02-27T00:00:00"   # 2 回目は、1 回目に起きられなかった時のため(動いている間は何もしない)
    Reg "noon" (New-ScheduledTaskTrigger -Daily -At "12:18") "noon" 1 "2027-02-27T00:00:00"
    Reg "ldn" (New-ScheduledTaskTrigger -Daily -At "00:55") "ldn" 1 "2027-02-27T12:00:00"
    Reg "coin" @("19:58","20:02" | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ }) "crypto" 1 "2027-02-01T00:00:00"
    Reg "wk" @("07:58","12:58","17:58","22:58" | ForEach-Object { New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday,Sunday -At $_ }) "wk" 22 "2027-03-29T06:00:00"   # 途中で PC が止まっても続きから残せるように 1 日 4 回起こす(動いている間の 2 回目からは何もしない)
    $cnt = @(Get-ScheduledTask -TaskName "chien_theoption_short_*" -ErrorAction SilentlyContinue).Count; if ($cnt -ne $made.Count -or $cnt -eq 0) { $ng = "登録がそろいません($cnt / $($made.Count))。" }
  } catch { $ng = "登録でつまずきました: $_" }
  if ($ng) {   # 一部だけが動く形を残さない。外せたかどうかも見る
    Get-ScheduledTask -TaskName "chien_theoption_short_*" -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false -ErrorAction SilentlyContinue
    $left = @(Get-ScheduledTask -TaskName "chien_theoption_short_*" -ErrorAction SilentlyContinue).Count
    $before = if ($left) { "登録が $left つ残っていて、外せませんでした" } else { "前に入れた分も含めて、登録は全部外しました" }
  }
}
if ($ng) { Write-Host "`n$ng`n入っていません($before)。この画面を写真で送ってください。" -ForegroundColor Yellow }
else {
  if ($code -eq 4) { Write-Host "`n業者の値はまだ読めていません(業者が閉まっている時間なら正常です)。" -ForegroundColor Yellow }
  Write-Host "`n完了(登録 $($made.Count) つ)。お試し口座だけで動きます。1 本 1,000 円です。" -ForegroundColor Green
  Write-Host "  買う: 1/8 から 2/26 までのゴトー日(月曜と水曜は除く)の 9:55 に 6 本まで。1/6 から 1/31 まで毎日 20:05 に暗号資産を 2 本。"
  Write-Host "  読むだけ: 平日の 9:45・12:20・0:57 から数分。土日は 8:00 から翌朝 4:50 まで(3/28 まで。この間パソコンはスリープしません)。"
  Write-Host "  パソコンを再起動した時は、サインインしておいてください(サインインするまで動きません)。"
  Write-Host "  買うのをやめる時: $d に short_off.txt という名前のファイルを置く(記録は続きます)。"
  Write-Host '  全部やめる時: Get-ScheduledTask chien_theoption_short_* | Unregister-ScheduledTask -Confirm:$false'
}
# end

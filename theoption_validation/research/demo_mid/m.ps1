# 候補 4〜6 の実測(お試し口座だけ)を、自宅の PC に入れる。使い方: irm <raw>/ops/theoption/m.ps1 | iex   何度実行しても同じ結果になる。先に s.ps1(短期の実測)を入れてあるかどうかは関係しない
$d = "C:\chien\ops\theoption"; $raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/ccr-dbb29a98-7cflzp/ops/theoption"
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; $ng = $null; $before = "前に入れた分があれば、そのままです"; $cfg = $null; $run = Join-Path $d "to_mid.ps1"; $files = @('to_short.py','to_mid.py','to_mid.ps1'); $code = $null
try { $cfg = Get-Content (Join-Path $d "to_config.json") -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json } catch { }
if (-not $cfg -or -not (Test-Path (Join-Path $d "to_live.py"))) { $ng = "$d に theoption のプログラムと設定がありません。" }
elseif ($cfg.role -ne "standby" -or $cfg.demo_on_standby -ne $true) { $ng = "このパソコンは、お試し口座を動かしている自宅の PC ではありません(サーバーには入れません)。" }
elseif (-not [Environment]::GetEnvironmentVariable("THEOPTION_API_KEY", "User")) { $ng = "このパソコンにはお試し口座の鍵がありません。" }
if (-not $ng) {   # 3 つとも最後まで取れた時だけ、置き換える
  try {
    foreach ($f in $files) { $n = Join-Path $d ($f + ".new"); Invoke-WebRequest ("$raw/$f" + "?t=" + (Get-Date).Ticks) -OutFile $n -UseBasicParsing -TimeoutSec 30; if (-not (Get-Content $n -Raw -Encoding UTF8).TrimEnd().EndsWith("# end")) { throw "$f が途中で切れています" } }
    foreach ($f in $files) { Move-Item -Force (Join-Path $d ($f + ".new")) (Join-Path $d $f) }
  } catch { $ng = "プログラムを取れませんでした: $_" }
}
if (-not $ng) { & powershell -NoProfile -ExecutionPolicy Bypass -File $run -Window check; $code = $LASTEXITCODE; if (@(0, 4) -notcontains $code) { $ng = "確かめが通りませんでした(番号 $code)。"; $before = "前に入れた登録があれば、そのまま残っています。プログラムは新しい版に替わりました" } }
if (-not $ng) {
  $made = New-Object Collections.ArrayList
  try {
    function Reg([string]$name, [string[]]$at, [string]$end) {   # $end を過ぎたら、もう起動しない(過ぎてから入れ直した時は、その分は登録しない)
      if ((Get-Date) -ge [datetime]$end) { Unregister-ScheduledTask -TaskName "chien_theoption_mid_$name" -Confirm:$false -ErrorAction SilentlyContinue; return }
      [void]$made.Add($name); $trigger = @($at | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ })
      foreach ($x in $trigger) { $x.EndBoundary = $end }
      $set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew
      $act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$run`" -Window $name" -WorkingDirectory $d
      Register-ScheduledTask -TaskName "chien_theoption_mid_$name" -Action $act -Trigger $trigger -Settings $set -Force -ErrorAction Stop | Out-Null
    }
    Reg "nyn" @("00:42","00:50","01:42","01:50") "2027-06-01T12:00:00"   # 夏は 0 時台、冬は 1 時台。出番でないほうは、すぐ終わる。2 つ目は、1 つ目に起きられなかった時のため
    Reg "l13" @("20:42","20:47","21:42","21:47") "2027-06-01T12:00:00"   # 夏は 20 時台、冬は 21 時台
    Reg "list" @("23:59","00:59") "2027-02-27T12:00:00"
    $cnt = @(Get-ScheduledTask -TaskName "chien_theoption_mid_*" -ErrorAction SilentlyContinue).Count; if ($cnt -ne $made.Count) { $ng = "登録がそろいません($cnt / $($made.Count))。" }
  } catch { $ng = "登録でつまずきました: $_" }
  if ($ng) {   # 一部だけが動く形を残さない。外せたかどうかも見る
    Get-ScheduledTask -TaskName "chien_theoption_mid_*" -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false -ErrorAction SilentlyContinue
    $left = @(Get-ScheduledTask -TaskName "chien_theoption_mid_*" -ErrorAction SilentlyContinue).Count
    $before = if ($left) { "登録が $left つ残っていて、外せませんでした" } else { "前に入れた分も含めて、登録は全部外しました" }
  }
}
if (-not $ng -and -not $made.Count) { Write-Host "`n期間(5/31 まで)が終わったので、入れる物はありません。" -ForegroundColor Yellow }
elseif ($ng) { Write-Host "`n$ng`n入っていません($before)。この画面を写真で送ってください。" -ForegroundColor Yellow }
else {
  if ($code -eq 4) { Write-Host "`n業者の値はまだ読めていません(業者が閉まっている時間なら正常です)。" -ForegroundColor Yellow }
  Write-Host "`n完了(登録 $($made.Count) つ)。お試し口座だけで動きます。1 本 1,000 円です。" -ForegroundColor Green
  Write-Host "  買うのは 1/12 の夜から 5/31 まで(それまでは読むだけ): 火〜土の 1:55 にドルカナダの下を 1 本(月の最後の平日は買いません)、金曜の 21:50 にユーロドルの下を 1 本、月〜木の 21:59 にユーロドルの上を 1 本(直前に下げた日だけ)。夏は 1 時間早くなります。"
  Write-Host "  読むだけ: 火〜土の 0:00 と 1:00 から 2 分ずつ(2/27 まで)。"
  Write-Host "  パソコンを再起動した時は、サインインしておいてください(サインインするまで動きません)。"
  Write-Host "  買うのをやめる時: $d に mid_off.txt という名前のファイルを置く(記録は続きます。短期の実測を止める short_off.txt でも、こちらの買いは止まります)。"
  $off = @(Get-ChildItem $d -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^(short_off|mid_off)" }); if ($off.Count) { Write-Host "  いまは $($off[0].Name) があるので、買いは止まっています。買うようにするには、このファイルを消してください。" -ForegroundColor Yellow }
  Write-Host '  全部やめる時: Get-ScheduledTask chien_theoption_mid_* | Unregister-ScheduledTask -Confirm:$false'
}
# end

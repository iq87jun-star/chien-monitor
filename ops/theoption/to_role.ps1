# v1.51: この PC の役割を切り替える。primary = 本番(発注する)/ standby = 予備(発注しない。点検と見張りだけ)。
# 同じ口座で 2 台が同時に発注すると二重の発注になるので、予備を本番にする前に、もう 1 台が止まっている(または予備になっている)ことを必ず確かめる。
param([ValidateSet("primary","standby")][string]$Role)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path; $p = Join-Path $here "to_config.json"
$cfg = @{}; if (Test-Path $p) { $o = Get-Content $p -Raw -Encoding UTF8 | ConvertFrom-Json; foreach ($k in $o.PSObject.Properties) { $cfg[$k.Name] = $k.Value } }
if ($Role -eq "primary") {
  Write-Host "この PC を本番(発注する)にします。もう 1 台の PC/クラウドが止まっているか、予備になっていることを確かめましたか?" -ForegroundColor Yellow
  $ans = Read-Host "確かめたら yes と入力"; if ($ans -ne "yes") { Write-Host "中止しました"; exit 1 }
}
$cfg["role"] = $Role; ($cfg | ConvertTo-Json -Depth 5) | Set-Content $p -Encoding UTF8
$env:PYTHONUTF8 = "1"; & python (Join-Path $here "to_live.py") --claim   # v1.52: 本番にした時は、生きている印を自分の名前に書き換える(もう 1 台が本番のままなら警告が出る)
Write-Host ("この PC の役割: " + $(if ($Role -eq "primary") { "本番(発注する)" } else { "予備(発注しない・点検と見張りだけ)" })) -ForegroundColor Green

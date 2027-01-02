# 1.66 を入れる前の確かめ(本物の Windows で 1 回。1 分ほど)。使い方: irm <raw>/theoption_validation/drafts/to_live_166/w.ps1 | iex
# 鍵・業者・Discord・本番の記録・登録ずみのタスクには触らない。つなぐ先は、下の 4 つのファイルを取る GitHub だけ。自分で作った仮のフォルダの中だけで試し、終わりに消す。
# やること: 公開ずみの 1.65 の to_live.py に 1.66 の差分を当てて 1.66 を作り(指紋が点検した物と同じ時だけ)、その 1.66 で win_check.py を動かす。
$ops = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/4d29c5c0f2c10a06045451b73a17d1ff3ed13665/ops/theoption"
$raw = "https://raw.githubusercontent.com/iq87jun-star/chien-monitor/claude/zaption-check-m776m7/theoption_validation/drafts/to_live_166"
$files = @(   # 取る場所・置く名前・確かめた中身の指紋(sha256)
  @("$ops/to_live.py", "to_live_165.py", "A0B50E84C94EE418B9AC132445467044D48FC236688617F2B5694B8A1471BEA8"),
  @("$raw/to_live_166.patch", "to_live_166.patch", "454358C94599F4C118C326642CA5A1AE63301A2C42FE75573437AA6A29C2AC5F"),
  @("$raw/apply166.py", "apply166.py", "4E20E91AEEC5A6FAF4F78677227330186B76DCA08214F6FED1D60CEF0909CABC"),
  @("$raw/win_check.py", "win_check.py", "A9A3E64A570AD255E1E8B53435BAA04D4ED2A145813595EFD73FCFA2B8C46335"))
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; $ng = $null; $d = Join-Path $env:TEMP ("chien166_" + (Get-Date -Format "MMdd_HHmmss"))
try {
  New-Item -ItemType Directory -Path $d -ErrorAction Stop | Out-Null
  foreach ($f in $files) {
    $p = Join-Path $d $f[1]; Invoke-WebRequest ($f[0] + "?t=" + (Get-Date).Ticks) -OutFile $p -UseBasicParsing -TimeoutSec 30 -ErrorAction Stop
    if ((Get-FileHash $p -Algorithm SHA256).Hash -ne $f[2]) { throw ($f[1] + " の中身が、確かめた物と違います") }
  }
} catch { $ng = "ファイルを取れませんでした: $_" }
if (-not $ng) {
  $old = $env:PYTHONUTF8; $env:PYTHONUTF8 = "1"; Push-Location $d   # 本番の起動(to_run.ps1)と同じ設定で動かす
  try {
    & python -B apply166.py to_live_165.py to_live_166.patch to_live.py
    if ($LASTEXITCODE -ne 0) { $ng = "1.66 を作れませんでした(番号 $LASTEXITCODE)。" }
    else { & python -B win_check.py; if ($LASTEXITCODE -ne 0) { $ng = "確かめのプログラムが途中で止まりました(番号 $LASTEXITCODE)。" } }
  } catch { $ng = "python を動かせませんでした: $_" }
  Pop-Location; $env:PYTHONUTF8 = $old
}
if (Test-Path $d) { try { [IO.Directory]::Delete($d, $true) } catch { Remove-Item -Recurse -Force $d -ErrorAction SilentlyContinue } }
if ($ng) { Write-Host "`n$ng" -ForegroundColor Yellow }
if (Test-Path $d) { Write-Host "`n仮のフォルダが残りました(害はありません。消してかまいません): $d" -ForegroundColor Yellow }
Write-Host "`nここまでの画面を、写真で送ってください(この機械の設定や記録は、何も変えていません)。" -ForegroundColor Green
# end

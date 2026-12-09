# IG 証券 2 時間物: 他の回号の検証(2026-12-09)

Q067(claude/zaption-check-m776m7 の追補174)の続き。データは claude/prop-trading-new-methods-a8y3l1 の
`research/data_dukascopy/*_hour.csv.gz` と `*_hour_ask.csv.gz`(1 時間足、bid と ask の平均 = 中値)。
使い方: 上のファイルを 1 つのフォルダに置き、`python3 -I ig_other_rounds.py <フォルダ>`(chk07*.py は `duka/` を読む)。

- `ig_other_rounds.py`: 全 12 回 × 4 通貨で、時刻だけ / 下げ→HIGH / 上げ→LOW。ゴトー日、月曜の最初の回、月末の値決め。
- `chk07.py`: 07:00 の回(NY 17:00 開始)がロールオーバーによるデータのゆがみでないかの確認(開始を 16:59 にする、1 時間遅らせる)。
- `chk07b.py`: 07:00 の回の USDJPY LOW の年別・ゴトー日・曜日・05:00 の回との重なり。

結果: 新しい候補は 冬 07:00→09:00 JST の USDJPY LOW(直前 4 時間に上げた日)= 64.4%(63.3/65.7、z 8.0、n 1,241)、
ゴトー日以外 66.7%。開始を 16:59 にしても 63.1%、1 時間遅れて買うと 52%(最初の 1 時間に集中)。他の回号・型は基準外。

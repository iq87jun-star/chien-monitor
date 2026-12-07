# domestic_fx — 国内の登録業者(通常の FX・CFD)へ移す検証と EA

2026-12-07 開始。ユーザー「バックテストでの優位性を取れそうなものをピックアップ」→「進めて下さい」。
元の研究は 2 つの branch にある:

- `claude/zaption-check-m776m7`(theoption のバイナリー): 仲値・月曜の円クロスなど。
- `claude/prop-trading-new-methods-a8y3l1`(プロップの EA): 月曜の円クロス 4 本(Mon4)・ロール・夜の指数など。

国内の口座では「勝ち負け」ではなく「値幅 − スプレッド」で損益が決まり、スワップは必ず付き、レバレッジは個人 25 倍(法人は変動)。
プロップの失格ライン・日次ガードは不要(docs/438 Q199: 入れると悪化)。

## 1. 作業
| 番号 | 内容 | ファイル | 状態 |
|---|---|---|---|
| D1 | 仲値の売り(ゴトー日 09:55 → 10:05)を費用込みで 10 年検証 | `D1_nakane_spot.md`・`nakane_spot_10y.py` | **USDJPY・EURJPY・GBPJPY 合格**、CHFJPY・CADJPY 不合格。デモ計測用 EA `mql5/Chien_Nakane_Domestic.mq5` |
| D2 | 月曜の円クロス 4 本の国内口座版 EA(ガード・失格ライン・利益ロックなし、数量 = 有効証拠金 × L) | `mql5/Chien_Mon4_Domestic.mq5`・`D2_mon4_domestic_ea.md` | v1.00 作成(コンパイル未確認・デモから)|

## 2. データ
- `data/nakane_margin_10y.json`: theoption branch の `theoption_validation/research/data/nakane_margin_10y.json` の写し。
  行 = [脚, 日付, 勝ち, 賭け金, 倍率, 直前の上げ(09:30→09:55), 建て − 判定(pip)]。建て = 09:55 JST の 1 分足の始値の中値、判定 = 10:05 の同じ値(FXCM 1 分足、欠けは Dukascopy ティック)。
  「建て − 判定」がそのまま「売って買い戻した値幅(スプレッド前)」になる。
- 建てる遅れの量り直しは theoption branch の `theoption_validation/research/data/duka_ticks.tar.gz`(ゴトー日 35 日 × 5 通貨のティック)。

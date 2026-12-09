# garmin — Garmin Connect のデータで毎朝のトレーニングの目安を出す

毎朝 8:13(日本時間)に Garmin Connect からデータを取り、**今日の練習の目安**と負荷・回復の様子を Discord に送ります。

```
🏃 今日のトレーニング
## 💪 ポイント練習OK / 🚶 軽め(回復走) / 🛌 休養 or ごく軽く / 📈 しっかり練習
回復: HRV・安静時心拍・睡眠・トレーニングレディネス・Body Battery
負荷: 直近7日 ÷ 4週の週平均(急に増やしていないか)、単調さ、28日の強度配分、VO2max
昨日の練習・週ごとの量・助言
```

## 何を見ているか

| 指標 | 中身 | 目安 |
|---|---|---|
| 負荷の比(ACWR) | 直近7日の負荷 ÷ 4週の週平均(Garmin のトレーニング負荷) | 0.8〜1.3 が適正。1.5 超は故障が増えやすい |
| 強度の配分 | 28日の心拍ゾーンの時間 | 低(Z1〜2)8割前後。Z3 が多すぎると疲れる割に伸びにくい |
| 単調さ | 7日の日ごとの負荷の 平均 ÷ ばらつき | 2 超は同じ負荷の繰り返し。きつい日と楽な日の差を |
| HRV | 昨夜の平均を Garmin のベースラインと比較 | ベースラインより低いと疲れのサイン |
| 安静時心拍 | 14日の平均との差 | +5拍以上は疲れ・体調不良のサイン |
| 睡眠・レディネス | Garmin の値 | 睡眠スコア 60 未満・6時間未満、レディネス 33 以下で注意 |

疲れのサインが2つ以上か負荷の比が 1.5 超 → 休養、1つか前日までに高強度 → 軽め、負荷が少なめで回復が良い → しっかり、それ以外 → ポイント練習OK。今朝すでにした練習は判断に入れません。

## 準備(最初に1回)

Garmin の公式 API は企業向けなので、非公式のライブラリ [garminconnect](https://github.com/cyberjunky/python-garminconnect) で、自分のアカウントとしてログインします。Garmin 側の変更で動かなくなることがあります(そのときは `requirements.txt` の版を上げる)。

1. **ログイン情報を作る(手元のパソコンで)**
   ```
   pip install -r garmin/requirements.txt
   python garmin/setup_token.py
   ```
   メールアドレス・パスワード(2段階認証があればコードも)を入れると、長い1行が出ます。
   これはパスワードと同じくらい大事なものです。チャットや公開の場所には貼らないでください。
2. **Discord のウェブフックを作る**: 自分だけが見るチャンネルの設定 → 連携サービス → ウェブフック → 新しいウェブフック → URL をコピー
3. **GitHub に登録する**: リポジトリの Settings → Secrets and variables → Actions → New repository secret
   - `GARMIN_TOKENS` … 1 で出た1行
   - `GARMIN_DISCORD_WEBHOOK` … 2 の URL
   - (任意)`GARMIN_EMAIL` / `GARMIN_PASSWORD` … ログイン情報が切れたときの予備。2段階認証がオフの場合だけ効きます
4. **試す**: Actions → **garmin-coach** → Run workflow。数十秒で Discord に届きます

「ログインできませんでした」と Discord に届いたら、1 をやり直して `GARMIN_TOKENS` を更新してください。

## データの扱い

- このリポジトリは公開なので、取ったデータは**コミットせず、Actions のログにも出しません**(件数だけ出ます)。毎回 Garmin から直近 42日分を取り直します
- 送り先は Discord のウェブフックだけです
- 手元で結果を見るとき: `GARMIN_TOKENS='…' GARMIN_PRINT=1 python garmin/coach.py`

## テスト

```
cd garmin && python -m unittest -v
```

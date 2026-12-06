# gametrade-watch

ゲームトレード(gametrade.jp)の出品一覧を10分ごとに確認し、次の2つを Discord に通知します。

- **新規出品**: 新しく作られた出品(出品IDが前回までに見た最大IDより大きいもの)
- **値下げ**: 記録していた価格より下がった出品、または一覧に「元の価格」が表示されている出品
  (価格帯の外から値下げで入ってきた出品も含む)

古い出品が説明文の編集などで一覧の上に来ただけのものは通知しません。

- 監視するURL・表示名は `config.json` で変更できます(価格は URL の `low_price` / `high_price` で絞り込み)。
  サイト側が価格の絞り込みを無視することがあるため、スクリプト側でも同じ価格帯で絞り込みます。
- 一覧の先頭 `pages` ページ(既定 3ページ ≒ 120件)を確認します。
- 初回実行は現在の出品と価格を記録するだけで、通知はしません。

## 仕組み

ゲームトレードはクラウドのサーバー(GitHub Actions・Cloudflare)からのアクセスを 403 で拒否するため、
取得と判定を分けています。

1. **取得**: Claude の定期実行(Routine、1時間ごと)が `relay.mjs` で一覧ページを取得し、Worker に送る
2. **判定・通知**: Cloudflare Worker(`src/worker.js`)の `POST /ingest` が出品を判定して Discord に通知し、状態(最大ID・価格)を D1 に保存

- `/ingest` には合言葉が必要です。合言葉は Routine の指示文にだけあり、`wrangler.toml` には SHA-256 だけを置いています
- `https://gametrade-watch.iq87jun.workers.dev/status` で最後の実行結果を確認できます
- 判定などの本体は `src/core.js`(テストは `npm test`)

## 自宅 PC からの取得(ゲームクラブ・ゲームトレード)

ゲームクラブとゲームトレードはクラウドのサーバーからのアクセスを拒否するため、**自宅 PC** の毎晩のタスク
`gameclub_watch`(22:40)が両方の一覧を取得して Worker に送る(`pc/gameclub-relay.ps1`)。
タスクは `pc/gameclub-run.ps1` を実行し、毎回 GitHub から最新の `gameclub-relay.ps1` を取り直す。
サイトごとに独立して動き、失敗はそのサイトの `/status?site=<site>` の `lastPcError` に出る。
Discord に1件だけ拒否された時は、その1件を飛ばして残りを届け、`/status` の `skipped` に残す。

## ゲームクラブ(gameclub.jp)

ゲームクラブはクラウドのサーバーからのアクセスにボット対策の確認画面を返すため、**自宅の PC** から送ります。

- `pc/gameclub-relay.ps1`: 一覧(`config.gameclub.json` の URL・価格帯。毎回 GitHub から読むので変更に再インストールは不要)の全ページを取得し、Worker の `POST /ingest` に `{"site": "gameclub", ...}` で送る
- `pc/install-gameclub.ps1 -Token <合言葉>`: `C:\chien\gameclub` にスクリプトを置き、毎日 22:40 のタスク `gameclub_watch` を登録して1回実行(ログは `relay.log`)
- 判定は `config.gameclub.json` と `src/core.js` の `parseGameclub`。価格帯の出品を毎回すべて見ているので、記録のない古い出品が現れたら【価格変更】として通知する(価格帯の外から入ってきた)
- 状態は価格帯ごとに保存する(価格帯を変えた次の回は記録のみ)。実行結果は `https://gametrade-watch.iq87jun.workers.dev/status?site=gameclub`

## 売れたアカウントの記録(査定ツールの学習用)

ゲームトレードは取引が終わった出品も一覧に **SOLD** と価格付きで残すので、それを集めて D1 の `sold` テーブルに貯めます。
「どのキャラ・何凸で、いくらで売れたか」を学習して、アカウント査定ツールの値付けに使うためのデータです。

- `sold-relay.mjs`: `config.sold.json` のゲーム(原神・崩壊スターレイル・ゼンレスゾーンゼロ・鳴潮・グラブル・ウマ娘・第五人格)の一覧(全ての商品・新着順・1万〜50万円)を
  `pages` ページ見て、SOLD の出品を Worker の `POST /sold` に送る(同じ出品は二重に入らない)。
  続けて、説明文の全文と画像がまだ無いものを `GET /sold/missing` で聞き、出品ページを1件ずつ(2秒おき)読んで `POST /sold/details` で足す
  (一覧の説明文は途中で切れているため)
- **自宅 PC のタスク(`pc/gameclub-relay.ps1`)が毎晩実行する**(Claude の定期実行は自動モードの判定で Worker への送信を止められるため)。
  一覧の HTML を `POST /sold/pages`(5ページずつ)に送り、`GET /sold/missing` で聞いた出品ページの HTML を `POST /sold/detail-html` に送る。
  読み取りは Worker 側(`src/sold.js`)。ゲーム・価格帯・ページ数・出品ページの件数は `config.sold.json`(毎回 GitHub から読む)
- 手元からも同じことができる: `GAMETRADE_INGEST_TOKEN=<合言葉> node sold-relay.mjs`(読み取りは手元で行い `POST /sold`・`/sold/details` に送る)
- 件数の確認: `https://gametrade-watch.iq87jun.workers.dev/sold/stats`
- 学習用の書き出し(合言葉が必要): `GET /sold/export?game=genshin-impact&after=<id>&limit=500`(続きは返ってきた `next` を `after` に)
- 「〇〇様専用」のような個別取引の出品も、そのまま記録する(学習の時に除く)

## 新キャラ完凸

`config.newchars.json` のキャラ(ゲームごと、`{ 名前: [別名] }`)が「完凸」と書かれた出品を【新キャラ完凸】(紫)として知らせる。

- 対象は `config.json` / `config.gameclub.json` の `game` が一致する監視先(今は原神のゲームトレード・ゲームクラブ)で、価格帯も同じ
- タイトルと一覧の説明文から「キャラ名 + 完凸/C6/6凸」を探す(`findNewC6`)。「コロンビーナ2凸、フリーナ完凸」のような書き方は対象外
- 新規・値下げでなくても、まだ知らせていなければ1回知らせる(状態の `c6seen`)。新規・値下げの通知には【新キャラ完凸】の印とキャラ名を付ける
- 新キャラが出たら `config.newchars.json` に足す(古くなったキャラは外す)
- `config.targets.json` の監視先に `"onlyC6": true` を付けると、新キャラ完凸に当たる出品だけを知らせる(今は鳴潮のゲームトレード・ゲームクラブ、¥50,000〜¥200,000)
- 凸の書き方は 完凸 / フル凸 / C6 / S6(鳴潮)/ 6凸

## 設定

1. Discord で通知したいチャンネルの「設定 → 連携サービス → ウェブフック → 新しいウェブフック」で URL をコピー
2. GitHub のリポジトリ「Settings → Secrets and variables → Actions」に `GAMETRADE_DISCORD_WEBHOOK` として登録
3. `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID` は notify と共用(追加の権限は不要)
4. main に入ると Worker がデプロイされます(「Actions → gametrade-watch → Run workflow」で再デプロイ)

## 手元で試す

```sh
cd gametrade-watch
node watch.mjs --dry-run   # 通知も保存もせず、通知対象を表示
node sold-relay.mjs --dry-run --pages 3   # 売れた出品の件数と例、出品ページ1件の読み取り結果を表示(送らない)
npm test
```

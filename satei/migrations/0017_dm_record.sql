-- DM のやり取りの記録(スクショと要点)。お客様・取引ごとにあとから引き出せるようにする(src/record.js)
--   who     … 相手の呼び名(例: ☆さん・りょうさん)。検索に使う
--   contact … 連絡先(X: @xxx / Discord: xxx)
--   kind/ref … ひも付け先(split / stock / consign / want と、その番号)。無ければ空
--   at      … やり取りの日付
--   note    … 要点のメモ
--   data    … スクショ(base64)。ログイン情報・認証コード・UID は黒塗りしてから入れる
CREATE TABLE IF NOT EXISTS dm_record (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  at TEXT,
  who TEXT NOT NULL,
  contact TEXT,
  kind TEXT,
  ref INTEGER,
  note TEXT,
  mime TEXT,
  data TEXT,
  w INTEGER,
  h INTEGER
);
CREATE INDEX IF NOT EXISTS dm_record_who ON dm_record (who, at);
CREATE INDEX IF NOT EXISTS dm_record_ref ON dm_record (kind, ref);

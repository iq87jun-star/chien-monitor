-- 仲介の分割の売り手ページ(game-souba.com/chukai/?t=…)と、取り返し対策シートのひも付け(src/portal.js)
--   split.seller        … 売り手の呼び名
--   split.seller_portal … 売り手ページのリンクに入れるランダムな文字列
--   split.sheet_id      … この取引の取り返し対策シート(sheet.id)。分割中に売り手が記入し、完済後に買い手へ渡す
--   split_msg.side      … 'buyer'(お客様ページ)/ 'seller'(売り手ページ)
ALTER TABLE split ADD COLUMN seller TEXT;
ALTER TABLE split ADD COLUMN seller_portal TEXT;
ALTER TABLE split ADD COLUMN sheet_id INTEGER;
CREATE UNIQUE INDEX IF NOT EXISTS split_seller_portal ON split (seller_portal);
ALTER TABLE split_msg ADD COLUMN side TEXT NOT NULL DEFAULT 'buyer';
CREATE INDEX IF NOT EXISTS split_msg_side ON split_msg (split_id, side, id);

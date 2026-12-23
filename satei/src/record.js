// DM のやり取りの記録(スクショと要点)。お客様・取引ごとにあとから引き出せるようにする
// 集計画面(在庫・分割の画面の「📒 DM記録」)と、Claude からの記録で使う
import { MAX_IMAGE_B64 } from "./stock.js";

export const RECORD_KINDS = ["split", "stock", "consign", "want"];
const MIMES = ["image/jpeg", "image/png", "image/webp"];
const clean = (s, max) => (typeof s === "string" ? s.trim().slice(0, max) : "");
const date = (v) => (typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v) ? v : null);
const size = (v) => (Number.isInteger(v) && v > 0 && v < 20000 ? v : null);

// 記録1件。相手の呼び名は必須。スクショは任意(要点のメモだけの記録もできる)
export function validRecord(body) {
  if (!body || typeof body !== "object") return null;
  const who = clean(body.who, 40);
  if (!who) return null;
  const kind = RECORD_KINDS.includes(body.kind) ? body.kind : null;
  const ref = kind && Number.isInteger(body.ref) && body.ref > 0 ? body.ref : null;
  const out = { who, contact: clean(body.contact, 60) || null, kind: ref ? kind : null, ref, at: date(body.at), note: clean(body.note, 2000) || null, mime: null, data: null, w: null, h: null };
  if (body.data != null) {
    if (!MIMES.includes(body.mime) || typeof body.data !== "string" || !body.data || body.data.length > MAX_IMAGE_B64 || !/^[A-Za-z0-9+/=]+$/.test(body.data)) return null;
    Object.assign(out, { mime: body.mime, data: body.data, w: size(body.w), h: size(body.h) });
  }
  if (!out.data && !out.note) return null;
  return out;
}

export async function addRecord(env, r) {
  const row = await env.DB.prepare(
    "INSERT INTO dm_record (created_at, at, who, contact, kind, ref, note, mime, data, w, h) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
  )
    .bind(new Date().toISOString(), r.at, r.who, r.contact, r.kind, r.ref, r.note, r.mime, r.data, r.w, r.h)
    .first();
  return row.id;
}

// 一覧(画像の中身は入れない)。q は呼び名・連絡先・メモの部分一致、kind/ref はひも付け先
export async function listRecords(env, { q, kind, ref } = {}) {
  const where = [];
  const args = [];
  if (q) {
    where.push("(who LIKE ? OR contact LIKE ? OR note LIKE ?)");
    const like = `%${String(q).slice(0, 40)}%`;
    args.push(like, like, like);
  }
  if (RECORD_KINDS.includes(kind)) {
    where.push("kind = ?");
    args.push(kind);
    if (Number.isInteger(ref) && ref > 0) {
      where.push("ref = ?");
      args.push(ref);
    }
  }
  const sql = `SELECT id, created_at, at, who, contact, kind, ref, note, w, h, data IS NOT NULL AS has_image FROM dm_record ${where.length ? `WHERE ${where.join(" AND ")}` : ""} ORDER BY COALESCE(at, substr(created_at, 1, 10)) DESC, id DESC LIMIT 300`;
  const { results } = await env.DB.prepare(sql).bind(...args).all();
  return results.map((r) => ({ ...r, has_image: Boolean(r.has_image) }));
}

export const getRecordImage = (env, id) => env.DB.prepare("SELECT mime, data FROM dm_record WHERE id = ? AND data IS NOT NULL").bind(id).first();
export async function deleteRecord(env, id) {
  const res = await env.DB.prepare("DELETE FROM dm_record WHERE id = ?").bind(id).run();
  return res.meta.changes > 0;
}

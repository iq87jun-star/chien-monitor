// 分割払いのお客様ページとチャット。お客様はリンクの token だけで自分の分割を見られる(public/shiharai.html)
// 仲介の分割には売り手ページもある(public/chukai.html)。チャットは split_msg.side で買い手('buyer')と売り手('seller')を分ける
//   見せるのは: 呼び名・ゲーム・総額・支払い済み・残り・予定(日付・金額・入金済みか)・メッセージ
//   見せないのは: 連絡先・仲介・メモ・予定のメモ・引き渡しのチェック
import { splitState, escrowState } from "../public/lib/stock.js";
import { createSheet } from "./sheet.js";

const now = () => new Date().toISOString();
const newToken = () => [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
export const MAX_MSG = 1000; // 1通の文字数
export const MAX_MSGS_PER_DAY = 40; // お客様が1日に送れる数
const today = () => new Date(Date.now() + 9 * 3600_000).toISOString().slice(0, 10);

const msgs = async (env, splitId, side = "buyer") =>
  (await env.DB.prepare("SELECT id, from_me, body, at FROM split_msg WHERE split_id = ? AND side = ? ORDER BY id DESC LIMIT 200").bind(splitId, side).all()).results.reverse();
// 取り返し対策シートの状況(買い手・売り手のページに出す)。シートが無ければ null
async function sheetOf(env, sheetId) {
  if (!sheetId) return null;
  const sh = await env.DB.prepare("SELECT token, submitted_at FROM sheet WHERE id = ?").bind(sheetId).first();
  return sh ? { token: sh.token, submitted: Boolean(sh.submitted_at) } : null;
}

// 管理画面: リンクを作る(あれば同じものを返す)
export async function portalToken(env, splitId) {
  const s = await env.DB.prepare("SELECT portal FROM split WHERE id = ?").bind(splitId).first();
  if (!s) return null;
  if (s.portal) return s.portal;
  const token = newToken();
  await env.DB.prepare("UPDATE split SET portal = ? WHERE id = ?").bind(token, splitId).run();
  return token;
}

// お客様ページの中身
export async function portalView(env, token) {
  const s = await env.DB.prepare("SELECT id, buyer, game, total, due_day, status, sheet_id FROM split WHERE portal = ?").bind(token).first();
  if (!s) return null;
  const { results: pays } = await env.DB.prepare("SELECT due_on, amount, paid_on FROM split_pay WHERE split_id = ? ORDER BY due_on, id").bind(s.id).all();
  const st = splitState(s, pays, today());
  return {
    buyer: s.buyer, game: s.game, total: s.total, due_day: s.due_day, status: s.status,
    paid: st.paid, remaining: st.remaining, count: st.count, next: st.next ? { due_on: st.next.due_on, amount: st.next.amount } : null,
    late: st.late, pays, msgs: await msgs(env, s.id), today: today(),
    // 取り返し対策シート: 買い手には記入済みかどうかだけ見せる(中身は完済後に渡す)
    sheet: s.sheet_id ? { submitted: Boolean((await sheetOf(env, s.sheet_id))?.submitted) } : null,
  };
}

const cleanBody = (v) => (typeof v === "string" ? v.trim().slice(0, MAX_MSG) : "");

// お客様からのメッセージ。送りすぎは false
export async function portalPost(env, token, body) {
  const text = cleanBody(body);
  if (!text) return { ok: false, error: "メッセージを入力してください" };
  const s = await env.DB.prepare("SELECT id FROM split WHERE portal = ?").bind(token).first();
  if (!s) return { ok: false, error: "リンクが正しくありません" };
  const since = new Date(Date.now() - 86400_000).toISOString();
  const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM split_msg WHERE split_id = ? AND from_me = 0 AND at >= ?").bind(s.id, since).first();
  if ((n?.n ?? 0) >= MAX_MSGS_PER_DAY) return { ok: false, error: "今日はこれ以上送れません。X の DM でご連絡ください" };
  await env.DB.prepare("INSERT INTO split_msg (split_id, from_me, body, at, side) VALUES (?, 0, ?, ?, 'buyer')").bind(s.id, text, now()).run();
  return { ok: true };
}

// 管理画面: メッセージを見る(お客様からのものを既読にする)・送る
export async function adminMsgs(env, splitId) {
  await env.DB.prepare("UPDATE split_msg SET seen = 1 WHERE split_id = ? AND from_me = 0 AND seen = 0 AND side = 'buyer'").bind(splitId).run();
  return msgs(env, splitId);
}
export async function adminPost(env, splitId, body) {
  const text = cleanBody(body);
  if (!text) return false;
  const s = await env.DB.prepare("SELECT id FROM split WHERE id = ?").bind(splitId).first();
  if (!s) return false;
  await env.DB.prepare("INSERT INTO split_msg (split_id, from_me, body, at, seen, side) VALUES (?, 1, ?, ?, 1, 'buyer')").bind(splitId, text, now()).run();
  return true;
}
// まだ読んでいないお客様からのメッセージの数 { split_id: n }
export async function unreadCounts(env) {
  const { results } = await env.DB.prepare("SELECT split_id, COUNT(*) AS n FROM split_msg WHERE from_me = 0 AND seen = 0 AND side = 'buyer' GROUP BY split_id").all();
  return Object.fromEntries(results.map((r) => [r.split_id, r.n]));
}

// ── 仲介の売り手ページ ──
// 管理画面: リンクを作る(あれば同じものを返す)。仲介(escrow)の分割だけ
export async function sellerPortalToken(env, splitId) {
  const s = await env.DB.prepare("SELECT seller_portal, escrow FROM split WHERE id = ?").bind(splitId).first();
  if (!s || !s.escrow) return null;
  if (s.seller_portal) return s.seller_portal;
  const token = newToken();
  await env.DB.prepare("UPDATE split SET seller_portal = ? WHERE id = ?").bind(token, splitId).run();
  return token;
}
// 売り手ページの中身: 買い手の入金状況・預かり額・受け取る額と日・取り返し対策シート・メッセージ
//   見せないのは: 買い手の連絡先・メモ・引き渡しのチェック
export async function sellerPortalView(env, token) {
  const s = await env.DB.prepare("SELECT id, seller, buyer, game, total, due_day, status, escrow, fee, payout_on, handed_on, sheet_id FROM split WHERE seller_portal = ?").bind(token).first();
  if (!s) return null;
  const { results: pays } = await env.DB.prepare("SELECT due_on, amount, paid_on FROM split_pay WHERE split_id = ? ORDER BY due_on, id").bind(s.id).all();
  const st = splitState(s, pays, today());
  const es = escrowState(s, pays, today());
  const sh = await sheetOf(env, s.sheet_id);
  return {
    no: s.id, seller: s.seller ?? "", buyer: s.buyer, game: s.game, total: s.total, status: s.status,
    paid: st.paid, remaining: st.remaining, count: st.count, late: st.late,
    held: es?.held ?? 0, fee: es?.fee ?? 0, toSeller: es?.toSeller ?? 0, payDay: es?.payDay ?? null, phase: es?.phase ?? "", payout_on: s.payout_on,
    pays, sheet: sh ? { submitted: sh.submitted, url: sh.submitted ? "" : `https://game-souba.com/torihiki/form/?t=${sh.token}` } : null,
    msgs: await msgs(env, s.id, "seller"), today: today(),
  };
}
export async function sellerPortalPost(env, token, body) {
  const text = cleanBody(body);
  if (!text) return { ok: false, error: "メッセージを入力してください" };
  const s = await env.DB.prepare("SELECT id FROM split WHERE seller_portal = ?").bind(token).first();
  if (!s) return { ok: false, error: "リンクが正しくありません" };
  const since = new Date(Date.now() - 86400_000).toISOString();
  const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM split_msg WHERE split_id = ? AND side = 'seller' AND from_me = 0 AND at >= ?").bind(s.id, since).first();
  if ((n?.n ?? 0) >= MAX_MSGS_PER_DAY) return { ok: false, error: "今日はこれ以上送れません。X の DM でご連絡ください" };
  await env.DB.prepare("INSERT INTO split_msg (split_id, from_me, body, at, side) VALUES (?, 0, ?, ?, 'seller')").bind(s.id, text, now()).run();
  return { ok: true };
}
export async function sellerPortalAdminMsgs(env, splitId) {
  await env.DB.prepare("UPDATE split_msg SET seen = 1 WHERE split_id = ? AND from_me = 0 AND seen = 0 AND side = 'seller'").bind(splitId).run();
  return msgs(env, splitId, "seller");
}
export async function sellerPortalAdminPost(env, splitId, body) {
  const text = cleanBody(body);
  if (!text) return false;
  const s = await env.DB.prepare("SELECT id FROM split WHERE id = ?").bind(splitId).first();
  if (!s) return false;
  await env.DB.prepare("INSERT INTO split_msg (split_id, from_me, body, at, seen, side) VALUES (?, 1, ?, ?, 1, 'seller')").bind(splitId, text, now()).run();
  return true;
}
export async function sellerPortalUnread(env) {
  const { results } = await env.DB.prepare("SELECT split_id, COUNT(*) AS n FROM split_msg WHERE from_me = 0 AND seen = 0 AND side = 'seller' GROUP BY split_id").all();
  return Object.fromEntries(results.map((r) => [r.split_id, r.n]));
}
// 管理画面: この取引の取り返し対策シートのリンクを作る(あれば同じもの)。{ id, token, submitted }
export async function splitSheet(env, splitId) {
  const s = await env.DB.prepare("SELECT id, game, seller, buyer, sheet_id FROM split WHERE id = ?").bind(splitId).first();
  if (!s) return null;
  if (s.sheet_id) {
    const sh = await env.DB.prepare("SELECT id, token, submitted_at FROM sheet WHERE id = ?").bind(s.sheet_id).first();
    if (sh) return { id: sh.id, token: sh.token, submitted: Boolean(sh.submitted_at) };
  }
  const { id, token } = await createSheet(env, { consign_id: null, game: s.game, label: `分割 No.${s.id} ${s.seller ?? ""}→${s.buyer}`.slice(0, 60) });
  await env.DB.prepare("UPDATE split SET sheet_id = ? WHERE id = ?").bind(id, s.id).run();
  return { id, token, submitted: false };
}

// 国土交通省「自動車燃費一覧」の最新年度版Excelを data/raw/ に保存する。
// 年1回(3月)しか更新されないため、取得は1ファイルごとに間隔を空けて行う。
import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { MLIT_BASE, MLIT_INDEX, RAW_DIR, TARGETS, UA } from './config.mjs';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function get(url) {
  const res = await fetch(url, { headers: { 'User-Agent': UA } });
  if (!res.ok) throw new Error(`${res.status} ${url}`);
  return res;
}

const abs = (href) => new URL(href, MLIT_BASE + '/jidosha/').href;
const strip = (s) => s.replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').replace(/\s+/g, '').trim();

function links(html) {
  return [...html.matchAll(/<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/g)].map((m) => ({
    href: m[1],
    text: strip(m[2]),
  }));
}

const index = await (await get(MLIT_INDEX)).text();
// 一覧の先頭にある「自動車燃費一覧（R８.３）」のようなリンクが最新年度
const latest = links(index).find((l) => /自動車燃費一覧（/.test(l.text));
if (!latest) throw new Error('最新年度ページのリンクが見つかりません(ページ構成が変わった可能性)');
const edition = latest.text.match(/（(.+?)）/)[1];
const pageUrl = abs(latest.href);
console.log(`最新版: ${edition} ${pageUrl}`);

await sleep(2000);
const page = await (await get(pageUrl)).text();
const pageLinks = links(page).filter((l) => /\.xlsx$/i.test(l.href));

await mkdir(RAW_DIR, { recursive: true });
const saved = [];
for (const t of TARGETS) {
  const hit = pageLinks.find((l) => t.match.test(l.text));
  if (!hit) throw new Error(`${t.label} のExcelが見つかりません`);
  await sleep(2000);
  const url = abs(hit.href);
  const buf = Buffer.from(await (await get(url)).arrayBuffer());
  await writeFile(join(RAW_DIR, `${t.key}.xlsx`), buf);
  saved.push({ key: t.key, label: t.label, url, bytes: buf.length });
  console.log(`保存: ${t.key}.xlsx (${buf.length} bytes) ${url}`);
}
await writeFile(
  join(RAW_DIR, 'meta.json'),
  JSON.stringify({ edition, pageUrl, fetchedAt: new Date().toISOString().slice(0, 10), files: saved }, null, 2),
);

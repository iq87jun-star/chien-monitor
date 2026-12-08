// 国土交通省「自動車燃費一覧」の各年度版Excelを data/raw/ に保存する。
// 既に保存済みのファイルは取得し直さない(過去年度は内容が変わらないため)。
// 最新年度だけは毎回取り直す(公開後に差し替えられる場合に追従するため)。
import { existsSync } from 'node:fs';
import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { FIRST_YEAR, MLIT_BASE, MLIT_INDEX, MODES, RAW_DIR, TARGETS, UA, editionYear } from './config.mjs';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const WAIT = 1500; // 取得間隔。相手は官公庁サイトなので控えめにする

async function get(url) {
  const res = await fetch(url, { headers: { 'User-Agent': UA } });
  if (!res.ok) throw new Error(`${res.status} ${url}`);
  return res;
}
// 古い年度ページは Shift_JIS のため、文字化けしたら読み直す
async function html(url) {
  const buf = Buffer.from(await (await get(url)).arrayBuffer());
  const utf8 = new TextDecoder('utf-8').decode(buf);
  return utf8.includes('�') ? new TextDecoder('shift_jis').decode(buf) : utf8;
}
const norm = (s) => s.replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').normalize('NFKC').replace(/\s+/g, '');
const links = (h, baseUrl) => [...h.matchAll(/<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/g)].map((m) => ({
  url: new URL(m[1], baseUrl).href.replace(/^http:/, 'https:'),
  text: norm(m[2]),
}));

const index = await html(MLIT_INDEX);
const editions = links(index, `${MLIT_BASE}/jidosha/`)
  .filter((l) => /自動車燃費一覧\(/.test(l.text) && /\.html$/.test(l.url))
  .map((l) => ({ edition: l.text.match(/\((.+?)\)/)[1], pageUrl: l.url }))
  .map((e) => ({ ...e, year: editionYear(e.edition) }))
  .filter((e) => e.year && e.year >= FIRST_YEAR)
  .sort((a, b) => b.year - a.year);
if (!editions.length) throw new Error('年度ページのリンクが見つかりません(ページ構成が変わった可能性)');
console.log(`対象: ${editions.length} 版(${editions.at(-1).edition} 〜 ${editions[0].edition})`);

await mkdir(RAW_DIR, { recursive: true });
const files = [];
for (const [i, ed] of editions.entries()) {
  await sleep(WAIT);
  const pageLinks = links(await html(ed.pageUrl), ed.pageUrl).filter((l) => /\.xlsx?$/i.test(l.url));
  for (const t of TARGETS) {
    for (const mode of MODES) {
      const hit = pageLinks.find((l) => t.match.test(l.text) && l.text.includes(mode));
      if (!hit) continue;
      const name = `${ed.year}_${t.key}_${mode}.${hit.url.split('.').pop().toLowerCase()}`;
      const path = join(RAW_DIR, name);
      if (i === 0 || !existsSync(path)) {
        await sleep(WAIT);
        await writeFile(path, Buffer.from(await (await get(hit.url)).arrayBuffer()));
        console.log(`保存: ${name}`);
      }
      files.push({ file: name, year: ed.year, edition: ed.edition, cls: t.key, mode, url: hit.url });
    }
  }
}
// 最新年度の主要ファイルが取れていなければ、ページ構成の変更を疑って止める
for (const t of TARGETS) {
  if (!files.some((f) => f.year === editions[0].year && f.cls === t.key && f.mode === MODES[0])) {
    throw new Error(`最新版(${editions[0].edition})の ${t.label} ${MODES[0]} が見つかりません`);
  }
}
await writeFile(join(RAW_DIR, 'meta.json'), JSON.stringify({
  edition: editions[0].edition, year: editions[0].year, pageUrl: editions[0].pageUrl, indexUrl: MLIT_INDEX,
  fetchedAt: new Date().toISOString().slice(0, 10), files,
}, null, 1));
console.log(`${files.length} ファイル`);

// data/raw/*.xlsx(国土交通省 自動車燃費一覧)を data/cars.json に変換する。
// 1行=1型式(類別)。通称名ごとに重量・燃費の幅を集計した models も作る。
import ExcelJS from 'exceljs';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { DATA_FILE, RAW_DIR, TARGETS } from './config.mjs';

// シート名(メーカー英字)→ 表示名とURL用スラッグ
const MAKERS = {
  daihatsu: 'ダイハツ', honda: 'ホンダ', lexus: 'レクサス', mazda: 'マツダ', mitsubishi: '三菱',
  nissan: '日産', subaru: 'スバル', suzuki: 'スズキ', toyota: 'トヨタ',
};
const DRIVE = { F: 'FF', R: 'FR', A: '4WD', M: 'MR', RR: 'RR' };

function text(cell) {
  const v = cell.value;
  if (v == null) return '';
  if (typeof v === 'object') {
    if (v.richText) return v.richText.map((t) => t.text).join('');
    if (v.result != null) return String(v.result);
    if (v.text != null) return String(v.text);
    return '';
  }
  return String(v);
}
// 全角英数・記号を半角にそろえ、空白を1つにまとめる(Ｎ－ＢＯＸ → N-BOX)
const clean = (s) => s.normalize('NFKC').replace(/\s+/g, ' ').trim();
const zen2han = (s) => s.replace(/[０-９．]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0xfee0));

// "650～670" "1,080" "700~710" → [min, max]
function range(s) {
  const nums = zen2han(s).replace(/,/g, '').match(/\d+(?:\.\d+)?/g);
  if (!nums) return null;
  const n = nums.map(Number);
  return [Math.min(...n), Math.max(...n)];
}

// ヘッダー行(4〜8行目)から列位置を特定する。年度で列がずれても追従できるようにする
function findColumns(ws) {
  const col = {};
  const want = {
    type: /^型式$/, displacement: /^総排気量/, transmission: /^変速装置/, weight: /^車両重量/,
    capacity: /^乗車定員/, wltc: /^燃費値/, drive: /^駆動/,
  };
  // 左の列から順に見て、見出しが前方一致した最初の列を採用する
  // (右側の「燃費基準値」等の列や、原動機の「型式」を拾わないため)
  for (let c = 1; c <= 30; c++) {
    for (let r = 4; r <= 8; r++) {
      const t = clean(text(ws.getRow(r).getCell(c))).replace(/ /g, '');
      for (const [k, re] of Object.entries(want)) {
        if (col[k] == null && re.test(t)) col[k] = c;
      }
    }
  }
  for (const k of Object.keys(want)) if (col[k] == null) throw new Error(`${ws.name}: 列「${k}」が見つかりません`);
  col.engine = col.displacement - 1; // 原動機型式は総排気量の左隣
  return col;
}

const meta = JSON.parse(await readFile(join(RAW_DIR, 'meta.json'), 'utf8'));
const rows = [];
for (const t of TARGETS) {
  const wb = new ExcelJS.Workbook();
  await wb.xlsx.readFile(join(RAW_DIR, `${t.key}.xlsx`));
  for (const ws of wb.worksheets) {
    const makerSlug = ws.name.trim().toLowerCase();
    const maker = MAKERS[makerSlug];
    if (!maker) { console.warn(`未知のシート名をスキップ: ${ws.name}`); continue; }
    const col = findColumns(ws);
    let name = '';
    let oem = false;
    for (let r = 9; r <= ws.rowCount; r++) {
      const row = ws.getRow(r);
      const type = clean(text(row.getCell(col.type)));
      // 通称名は列2〜3。列2に「※1」(OEM印)、列3に名前が入る。空欄は直前の通称名の続き
      const n2 = clean(text(row.getCell(2)));
      const n3 = clean(text(row.getCell(3)));
      const nm = n3 || (/^※/.test(n2) ? '' : n2);
      if (nm) { name = nm.replace(/^※\d*\s*/, ''); oem = /^※/.test(n2) || /^※/.test(nm); }
      // 型式が「5BA-LA350S」の形でない行は注記・空行
      if (!/^[0-9A-Z]{2,4}-[0-9A-Z]+/.test(type) || !name) continue;
      const weight = range(text(row.getCell(col.weight)));
      const wltc = range(text(row.getCell(col.wltc)));
      if (!weight || !wltc) continue;
      const d = clean(text(row.getCell(col.drive)));
      rows.push({
        cls: t.key, maker, makerSlug, name, oem, type,
        engine: clean(text(row.getCell(col.engine))),
        displacement: Number(zen2han(text(row.getCell(col.displacement)))) || null,
        transmission: clean(text(row.getCell(col.transmission))).replace(/\s*\(.*$/, '').replace(/^[-―ー]$/, '') || null,
        weightMin: weight[0], weightMax: weight[1],
        capacity: range(text(row.getCell(col.capacity)))?.[1] ?? null,
        wltc: wltc[1], // 同一行に幅がある場合は良い方の値
        drive: DRIVE[d] ?? (d || null),
      });
    }
  }
}

// 通称名ごとの集計
const models = new Map();
for (const r of rows) {
  // 軽と普通車で同じ通称名がある(ジムニー等)ため、区分もキーに含める
  const key = `${r.cls}/${r.makerSlug}/${r.name}`;
  let m = models.get(key);
  if (!m) {
    m = { cls: r.cls, maker: r.maker, makerSlug: r.makerSlug, name: r.name, oem: r.oem, variants: 0,
      weightMin: Infinity, weightMax: -Infinity, wltcMin: Infinity, wltcMax: -Infinity,
      capacity: r.capacity, drives: new Set(), displacements: new Set() };
    models.set(key, m);
  }
  m.variants++;
  m.weightMin = Math.min(m.weightMin, r.weightMin); m.weightMax = Math.max(m.weightMax, r.weightMax);
  m.wltcMin = Math.min(m.wltcMin, r.wltc); m.wltcMax = Math.max(m.wltcMax, r.wltc);
  if (r.capacity) m.capacity = Math.max(m.capacity ?? 0, r.capacity);
  if (r.drive) m.drives.add(r.drive);
  if (r.displacement) m.displacements.add(r.displacement);
}
// URL用ID。年度が変わっても同じ車種は同じURLになるよう、メーカー+通称名のハッシュで決める
const modelId = (m) => `${m.makerSlug}-${createHash('sha1').update(`${m.cls}/${m.makerSlug}/${m.name}`).digest('hex').slice(0, 6)}`;
const modelList = [...models.values()].map((m) => ({
  ...m, id: modelId(m), drives: [...m.drives].sort(), displacements: [...m.displacements].sort(),
}));

await writeFile(DATA_FILE, JSON.stringify({ source: meta, models: modelList, variants: rows }, null, 1));
const by = (k) => modelList.filter((m) => m.cls === k).length;
console.log(`型式 ${rows.length} 行 / 車種 ${modelList.length}(軽 ${by('kei')}・普通小型 ${by('futsu')})→ ${DATA_FILE}`);

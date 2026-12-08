// data/raw/*.xls(x)(国土交通省 自動車燃費一覧・全年度)を data/cars.json に変換する。
// 1行=1型式。通称名ごとに重量・燃費の幅を集計し、年度ごとの履歴も作る。
import * as XLSX from 'xlsx';
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { DATA_FILE, MODES, RAW_DIR } from './config.mjs';

XLSX.set_fs(fs);

// シート名は年度によって英字・カナ・漢字が混ざるため、すべて同じメーカーに寄せる
const MAKER_ALIASES = {
  daihatsu: ['daihatsu', 'ダイハツ'], honda: ['honda', 'ホンダ'], lexus: ['lexus', 'レクサス'],
  mazda: ['mazda', 'マツダ'], mitsubishi: ['mitsubishi', '三菱', 'ミツビシ'], nissan: ['nissan', '日産', 'ニッサン'],
  subaru: ['subaru', 'スバル'], suzuki: ['suzuki', 'スズキ'], toyota: ['toyota', 'トヨタ'],
};
const MAKER_NAME = {
  daihatsu: 'ダイハツ', honda: 'ホンダ', lexus: 'レクサス', mazda: 'マツダ', mitsubishi: '三菱',
  nissan: '日産', subaru: 'スバル', suzuki: 'スズキ', toyota: 'トヨタ',
};
const makerOf = (sheet) => {
  const s = sheet.normalize('NFKC').trim().toLowerCase();
  return Object.keys(MAKER_ALIASES).find((k) => MAKER_ALIASES[k].some((a) => s.startsWith(a)));
};
// 元データでセルが途中で折り返され、車名の後半だけが別行になっているもの(前半の行で集計済み)
const BROKEN_NAMES = new Set(['リューション']);
const DRIVE = { F: 'FF', R: 'FR', A: '4WD', M: 'MR' };

// 全角英数・半角カナを標準の字形にそろえ、空白を1つにまとめる(Ｎ－ＢＯＸ → N-BOX、ﾐﾗｲｰｽ → ミライース)
const clean = (v) => String(v ?? '').normalize('NFKC').replace(/\s+/g, ' ').trim();
// 年度によって「ミラ イース」「ミライース」、「N BOX」「N-BOX」と表記が揺れるため、
// 照合用には空白と記号を除く。英字とカナの揺れは ALIASES(記号を除いた形で記述)で寄せる
const ALIASES = {
  FREED: 'フリード', ODYSSEY: 'オデッセイ', STEPWGN: 'ステップワゴン', FIT: 'フィット', ヴェゼル: 'VEZEL',
  SHUTTLE: 'シャトル', CIVIC: 'シビック', ACCORD: 'アコード', INSIGHT: 'インサイト', LEGEND: 'レジェンド',
  GRACE: 'グレイス', JADE: 'ジェイド', デイズ: 'DAYZ', ルークス: 'ROOX', デイズルークス: 'ROOX',
  MAZDAROADSTER: 'ロードスター', ランサーエボ: 'ランサーエボリューション',
};
const nameKey = (s) => {
  // 「+」は別車種(N-BOX + など)の区別に使われるため残す。マツダは「MAZDA CX-5」と「CX-5」が混在する
  const k = s.replace(/[\s\-・:、]/g, '').toUpperCase().replace(/^MAZDA(?=CX|MX|\d)/, '');
  return ALIASES[k] ?? k;
};
// 通称名の表示用。OEM印(※ *)と番号を取り、1文字ずつ空白で区切られた表記(パ ジ ェ ロ)を詰める
const displayName = (s) => {
  const t = s.replace(/^[※*]\d*\s*/, '').replace(/\s*[※*]\d*$/, '').replace(/\s*[※*]\d*\s*/g, ' ').trim();
  return /^(\S )+\S$/.test(t) ? t.replace(/ /g, '') : t;
};

// 型式は年度によってハイフンが別の字(‐ – − 等)だったり、途中で改行されていたりするため、そろえる
const typeText = (v) => clean(v).replace(/[\u2010-\u2015\u2212]/g, '-').replace(/-\s+/g, '-');

// "650～670" "1,080" "700~710" → [min, max]
function range(v) {
  const nums = clean(v).replace(/,/g, '').match(/\d+(?:\.\d+)?/g);
  if (!nums) return null;
  const n = nums.map(Number);
  return [Math.min(...n), Math.max(...n)];
}

// 見出し行から列位置を特定する。年度で列がずれ、見出しが「総排」「気量」のように
// 複数行に分かれることもあるため、列ごとに見出し行を縦につないだ文字列で探す。
// 左の列から順に見て最初に合った列を採用する(右側の「燃費基準値」等を拾わないため)
function findColumns(rows, sheet) {
  // 上の行にある社名や注記が同じ列に重なることがあるため、前方一致ではなく「含む」で探す
  const want = {
    type: /^(?!.*原動機).*型式$/, displacement: /総排気量/, transmission: /変速装置/, weight: /車両重量\(kg\)/,
    capacity: /乗車定員/, fuel: /燃費値\(km/, drive: /駆動/,
  };
  // 見出しは最初のデータ行(型式が入る行)より上にある
  const first = rows.findIndex((r) => r.slice(0, 6).some((c) => /^[0-9A-Z]{2,4}-[0-9A-Z]+/.test(typeText(c))));
  const head = rows.slice(0, first < 0 ? 10 : first);
  const col = {};
  for (let c = 0; c < 40; c++) {
    const t = head.map((r) => clean(r[c]).replace(/ /g, '')).join('');
    for (const [k, re] of Object.entries(want)) if (col[k] == null && re.test(t)) col[k] = c;
  }
  for (const k of Object.keys(want)) if (col[k] == null) throw new Error(`${sheet}: 列「${k}」が見つかりません`);
  col.engine = col.displacement - 1; // 原動機型式は総排気量の左隣
  return col;
}

function parseFile(f) {
  const wb = XLSX.readFile(join(RAW_DIR, f.file));
  const out = [];
  for (const sheet of wb.SheetNames) {
    const makerSlug = makerOf(sheet);
    if (!makerSlug) { console.warn(`${f.file}: 未知のシート「${sheet}」をスキップ`); continue; }
    const rows = XLSX.utils.sheet_to_json(wb.Sheets[sheet], { header: 1, defval: '' });
    if (!rows.length) continue;
    const col = findColumns(rows, `${f.file}/${sheet}`);
    let name = '';
    let oem = false;
    for (const row of rows) {
      const type = typeText(row[col.type]);
      // 通称名は「車名」と「型式」の間の列。空欄は直前の通称名の続き。※印は他社からの供給車(OEM)
      const cells = row.slice(1, col.type).map(clean).filter(Boolean);
      const label = cells.find((c) => !/^[※*]\d*$/.test(c));
      if (label && !/^(通称名|型式)$/.test(label)) {
        name = displayName(label);
        oem = cells.some((c) => /^[※*]/.test(c)) || /[※*]\d*$/.test(label);
      }
      // 型式が「5BA-LA350S」「DBA-HA36S」の形でない行は見出し・注記・空行
      if (!/^[0-9A-Z]{2,4}-[0-9A-Z]+/.test(type) || !name || BROKEN_NAMES.has(name)) continue;
      const weight = range(row[col.weight]);
      const fuel = range(row[col.fuel]);
      if (!weight || !fuel) continue;
      const d = clean(row[col.drive]);
      out.push({
        year: f.year, mode: f.mode, cls: f.cls, makerSlug, name, oem, type,
        engine: clean(row[col.engine]),
        displacement: Number(clean(row[col.displacement])) || null,
        transmission: clean(row[col.transmission]).replace(/\s*\(.*$/, '').replace(/^[-―ー]$/, '') || null,
        weightMin: weight[0], weightMax: weight[1],
        capacity: range(row[col.capacity])?.[1] ?? null,
        fuel: fuel[1], // 同一行に幅がある場合は良い方の値
        drive: DRIVE[d] ?? (d || null),
      });
    }
  }
  return out;
}

const meta = JSON.parse(fs.readFileSync(join(RAW_DIR, 'meta.json'), 'utf8'));
const all = meta.files.flatMap(parseFile);

// 車種(区分+メーカー+通称名)ごとにまとめる
const keyOf = (r) => `${r.cls}/${r.makerSlug}/${nameKey(r.name)}`;
const groups = new Map();
for (const r of all) {
  if (!groups.has(keyOf(r))) groups.set(keyOf(r), []);
  groups.get(keyOf(r)).push(r);
}

const agg = (rows) => ({
  variants: rows.length,
  weightMin: Math.min(...rows.map((r) => r.weightMin)), weightMax: Math.max(...rows.map((r) => r.weightMax)),
  fuelMin: Math.min(...rows.map((r) => r.fuel)), fuelMax: Math.max(...rows.map((r) => r.fuel)),
});

const models = [];
const variants = [];
for (const [key, rows] of groups) {
  // 年度ごとの履歴。同じ年にWLTCとJC08の両方がある場合は新しいモード(WLTC)を採用する
  const history = [];
  for (const year of [...new Set(rows.map((r) => r.year))].sort((a, b) => a - b)) {
    const mode = MODES.find((m) => rows.some((r) => r.year === year && r.mode === m));
    history.push({ year, mode, ...agg(rows.filter((r) => r.year === year && r.mode === mode)) });
  }
  const last = history.at(-1);
  const cur = rows.filter((r) => r.year === last.year && r.mode === last.mode);
  const id = `${cur[0].makerSlug}-${createHash('sha1').update(key).digest('hex').slice(0, 6)}`;
  models.push({
    id, cls: cur[0].cls, makerSlug: cur[0].makerSlug, maker: MAKER_NAME[cur[0].makerSlug],
    name: cur[0].name, oem: cur.some((r) => r.oem),
    // 最新版に WLTC で載っている車種だけを「現行」として一覧・ランキングに出す
    current: last.year === meta.year && last.mode === MODES[0],
    year: last.year, mode: last.mode, ...agg(cur),
    capacity: Math.max(0, ...cur.map((r) => r.capacity ?? 0)) || null,
    drives: [...new Set(cur.map((r) => r.drive).filter(Boolean))].sort(),
    displacements: [...new Set(cur.map((r) => r.displacement).filter(Boolean))].sort(),
    history,
  });
  for (const r of cur) variants.push({ id, type: r.type, engine: r.engine, displacement: r.displacement,
    transmission: r.transmission, drive: r.drive, weightMin: r.weightMin, weightMax: r.weightMax, capacity: r.capacity, fuel: r.fuel });
}
models.sort((a, b) => a.id.localeCompare(b.id));

const years = [...new Set(meta.files.map((f) => f.year))].sort((a, b) => a - b);
fs.writeFileSync(DATA_FILE, JSON.stringify({
  source: { edition: meta.edition.normalize('NFKC'), year: meta.year, pageUrl: meta.pageUrl, indexUrl: meta.indexUrl, fetchedAt: meta.fetchedAt, years },
  models, variants,
}));
const cur = models.filter((m) => m.current);
console.log(`全年度 ${all.length} 行 → 車種 ${models.length}(現行 ${cur.length}: 軽 ${cur.filter((m) => m.cls === 'kei').length}・普通小型 ${cur.filter((m) => m.cls === 'futsu').length})、${years[0]}〜${years.at(-1)}年版`);

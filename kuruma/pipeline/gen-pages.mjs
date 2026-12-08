// data/cars.json から静的HTML一式(dist/)を生成する。
// 一覧(車両重量・燃費)× 区分、歴代の燃費1位、メーカー別、車種別(年度ごとの推移つき)を出力する。
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { DATA_FILE, DIST_DIR, SITE_NAME, SITE_URL, SOURCE_NAME } from './config.mjs';

const { models, variants, source } = JSON.parse(await readFile(DATA_FILE, 'utf8'));
const current = models.filter((m) => m.current);
const CLS = { kei: '軽自動車', futsu: '普通・小型車' };
const edition = source.edition; // 例: R8.3
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const span = (a, b, unit = '') => (a === b ? `${a.toLocaleString()}${unit}` : `${a.toLocaleString()}〜${b.toLocaleString()}${unit}`);
const signed = (n, unit) => `${n > 0 ? '+' : ''}${Number.isInteger(n) ? n : n.toFixed(1)}${unit}`;

const pages = []; // sitemap 用

function layout({ path, title, description, body }) {
  pages.push(path);
  return `<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)} | ${SITE_NAME}</title>
<meta name="description" content="${esc(description)}">
<link rel="canonical" href="${SITE_URL}${path}">
<link rel="stylesheet" href="/style.css">
</head>
<body>
<header><a class="logo" href="/">${SITE_NAME}</a>
<nav><a href="/weight/">車両重量</a><a href="/nenpi/">燃費</a><a href="/nenpi/rekidai/">歴代の燃費1位</a><a href="/maker/">メーカー別</a></nav></header>
<main>
${body}
</main>
<footer>
<p>出典: <a href="${esc(source.indexUrl)}" rel="noopener">${SOURCE_NAME}</a>(${source.years[0]}〜${source.years.at(-1)}年の各3月版)をもとに作成。数値は届出値で、グレードや装備により異なります。購入時は販売店・メーカーの最新情報をご確認ください。</p>
<p>データ取得日: ${esc(source.fetchedAt)}</p>
</footer>
<script src="/sort.js" defer></script>
</body>
</html>
`;
}

async function write(path, html) {
  const file = join(DIST_DIR, path.endsWith('/') ? `${path}index.html` : path);
  await mkdir(dirname(file), { recursive: true });
  await writeFile(file, html);
}

const carLink = (m) => `<a href="/car/${m.id}/">${esc(m.name)}</a>`;

function modelTable(list, { rank = true } = {}) {
  const rows = list.map((m, i) => `<tr>${rank ? `<td class="n">${i + 1}</td>` : ''}
<td>${carLink(m)}</td><td><a href="/maker/${m.makerSlug}/">${esc(m.maker)}</a></td><td>${CLS[m.cls]}</td>
<td class="n" data-v="${m.weightMin}">${span(m.weightMin, m.weightMax)}</td>
<td class="n" data-v="${m.fuelMax}">${span(m.fuelMin, m.fuelMax)}</td>
<td class="n" data-v="${m.capacity ?? 0}">${m.capacity ?? '-'}</td><td>${esc(m.drives.join('・'))}</td></tr>`).join('\n');
  return `<div class="tw"><table class="sortable">
<thead><tr>${rank ? '<th>順位</th>' : ''}<th>車種</th><th>メーカー</th><th>区分</th><th data-sort="n">車両重量(kg)</th><th data-sort="n">WLTC燃費(km/L)</th><th data-sort="n">定員</th><th>駆動</th></tr></thead>
<tbody>
${rows}
</tbody></table></div>
<p class="note">見出し(車両重量・燃費・定員)を押すと並び替えできます。</p>`;
}

// 説明文は数値から機械的に組み立てる定型文だけにする(作文はしない)
function summary(list, kind) {
  if (!list.length) return '';
  if (kind === 'weight') {
    const light = list[0], heavy = list.reduce((a, b) => (b.weightMax > a.weightMax ? b : a));
    return `掲載${list.length}車種のうち、最も軽いのは${light.maker} ${light.name}(${span(light.weightMin, light.weightMax, 'kg')})、最も重いのは${heavy.maker} ${heavy.name}(${span(heavy.weightMin, heavy.weightMax, 'kg')})です。`;
  }
  const best = list[0], worst = list.at(-1);
  return `掲載${list.length}車種のうち、WLTCモード燃費が最も良いのは${best.maker} ${best.name}(最良グレードで${best.fuelMax}km/L)、最も低いのは${worst.maker} ${worst.name}(同${worst.fuelMax}km/L)です。`;
}

// 車両重量(最軽量グレード)の推移を折れ線で描く。年が飛んでいる区間は線をつながない
function weightChart(history) {
  if (history.length < 3) return '';
  const W = 640, H = 220, L = 52, R = 14, T = 14, B = 30;
  const ys = history.map((h) => h.weightMin);
  let lo = Math.min(...ys), hi = Math.max(...ys);
  const pad = Math.max(10, (hi - lo) * 0.15); lo = Math.floor((lo - pad) / 10) * 10; hi = Math.ceil((hi + pad) / 10) * 10;
  const y0 = source.years[0], y1 = source.years.at(-1);
  const x = (yr) => L + ((yr - y0) / (y1 - y0)) * (W - L - R);
  const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const segs = [];
  for (const [i, h] of history.entries()) {
    if (i === 0 || h.year !== history[i - 1].year + 1) segs.push([]);
    segs.at(-1).push(`${x(h.year).toFixed(1)},${y(h.weightMin).toFixed(1)}`);
  }
  const ticks = [lo, (lo + hi) / 2, hi];
  return `<figure><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="車両重量(最軽量グレード)の推移">
${ticks.map((t) => `<line x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}" class="grid"/><text x="${L - 6}" y="${y(t) + 4}" text-anchor="end">${Math.round(t).toLocaleString()}</text>`).join('')}
${source.years.filter((yr) => (yr - y0) % 2 === 0 || yr === y1).map((yr) => `<text x="${x(yr)}" y="${H - 8}" text-anchor="middle">${yr}</text>`).join('')}
${segs.map((s) => `<polyline points="${s.join(' ')}" class="line"/>`).join('')}
${history.map((h) => `<circle cx="${x(h.year).toFixed(1)}" cy="${y(h.weightMin).toFixed(1)}" r="3.5" class="dot"><title>${h.year}年版 ${h.weightMin.toLocaleString()}kg</title></circle>`).join('')}
</svg><figcaption>車両重量(最軽量グレード・kg)の推移</figcaption></figure>`;
}

function historySection(m) {
  const hs = m.history;
  if (hs.length < 2) return '';
  const first = hs[0], last = hs.at(-1);
  const dw = last.weightMin - first.weightMin;
  // 燃費は測定モードが違うと比べられないため、同じモードの最初と最後だけで差を出す
  const same = hs.filter((h) => h.mode === last.mode);
  const fuelNote = same.length >= 2
    ? `${last.mode}モード燃費(最良グレード)は${same[0].year}年版の${same[0].fuelMax}km/Lから${last.year}年版の${last.fuelMax}km/Lへ、${signed(last.fuelMax - same[0].fuelMax, 'km/L')}の変化です。`
    : '';
  const rows = [...hs].reverse().map((h) => `<tr><td>${h.year}年3月版</td><td class="n">${span(h.weightMin, h.weightMax)}</td><td class="n">${span(h.fuelMin, h.fuelMax)}</td><td>${h.mode}</td><td class="n">${h.variants}</td></tr>`).join('\n');
  return `<h2>年度ごとの推移(${first.year}〜${last.year}年版)</h2>
<p>最軽量グレードの車両重量は、${first.year}年版の${first.weightMin.toLocaleString()}kgから${last.year}年版の${last.weightMin.toLocaleString()}kgへ、${signed(dw, 'kg')}の変化です。${fuelNote}</p>
${weightChart(hs)}
<div class="tw"><table><thead><tr><th>版</th><th>車両重量(kg)</th><th>燃費(km/L)</th><th>測定モード</th><th>型式数</th></tr></thead>
<tbody>
${rows}
</tbody></table></div>
<p class="note">JC08モードとWLTCモードは測定方法が異なるため、燃費の数値をそのまま比べることはできません。モデルチェンジや改良で重量・燃費が変わります。</p>`;
}

const scopes = [
  { key: '', label: '国産乗用車', filter: () => true },
  { key: 'kei', label: '軽自動車', filter: (m) => m.cls === 'kei' },
  { key: 'futsu', label: '普通・小型車', filter: (m) => m.cls === 'futsu' },
];
const scopeNav = (base, cur) => `<p class="tabs">${scopes.map((s) => (s.key === cur ? `<strong>${s.label}</strong>` : `<a href="/${base}/${s.key ? `${s.key}/` : ''}">${s.label}</a>`)).join(' ')}</p>`;

await rm(DIST_DIR, { recursive: true, force: true });

// 車両重量一覧・燃費一覧(現行車種)
for (const s of scopes) {
  const list = current.filter(s.filter);
  const sub = s.key ? `${s.key}/` : '';
  const byWeight = [...list].sort((a, b) => a.weightMin - b.weightMin || a.weightMax - b.weightMax);
  await write(`/weight/${sub}`, layout({
    path: `/weight/${sub}`,
    title: `${s.label}の車両重量一覧(${edition}版・軽い順)`,
    description: `${s.label}${list.length}車種の車両重量を軽い順に一覧にしました。国土交通省の公表データ(${edition}版)にもとづきます。`,
    body: `<h1>${s.label}の車両重量一覧(軽い順)</h1>${scopeNav('weight', s.key)}
<p>${summary(byWeight, 'weight')}</p>
${modelTable(byWeight)}
<h2>車両重量と税金の関係</h2>
<p>自動車重量税は、車両重量0.5トンごとに税額が上がります(軽自動車は重量にかかわらず定額)。1,000kg・1,500kg・2,000kgの境目をまたぐかどうかが目安になります。</p>`,
  }));
  const byNenpi = [...list].sort((a, b) => b.fuelMax - a.fuelMax || b.fuelMin - a.fuelMin);
  await write(`/nenpi/${sub}`, layout({
    path: `/nenpi/${sub}`,
    title: `${s.label}の燃費ランキング(${edition}版・WLTCモード)`,
    description: `${s.label}${list.length}車種のWLTCモード燃費を良い順に並べました。国土交通省の公表データ(${edition}版)にもとづきます。`,
    body: `<h1>${s.label}の燃費ランキング(WLTCモード)</h1>${scopeNav('nenpi', s.key)}
<p>${summary(byNenpi, 'nenpi')} 過去の年の1位は<a href="/nenpi/rekidai/">歴代の燃費1位</a>にまとめています。</p>
${modelTable(byNenpi)}
<h2>WLTCモード燃費とは</h2>
<p>市街地・郊外・高速道路の走行を組み合わせた国際的な測定方法による燃費です。実際の燃費は、運転のしかたや季節、エアコンの使用などで変わります。</p>`,
  }));
}

// 歴代の燃費1位(年度×区分)。その年の版で最も多くの車種が載っている測定モードで比べる
{
  const blocks = [];
  for (const cls of ['kei', 'futsu']) {
    const rows = [];
    for (const year of [...source.years].reverse()) {
      const entries = models.filter((m) => m.cls === cls).flatMap((m) => m.history.filter((h) => h.year === year).map((h) => ({ m, h })));
      if (!entries.length) continue;
      const count = (mode) => entries.filter((e) => e.h.mode === mode).length;
      const mode = count('WLTC') >= count('JC08') ? 'WLTC' : 'JC08';
      const top = entries.filter((e) => e.h.mode === mode).sort((a, b) => b.h.fuelMax - a.h.fuelMax).slice(0, 3);
      rows.push(`<tr><td>${year}年3月版</td><td>${mode}</td>${top.map((e) => `<td>${carLink(e.m)}<br><span class="sub">${esc(e.m.maker)}・${e.h.fuelMax}km/L</span></td>`).join('')}${'<td>-</td>'.repeat(3 - top.length)}</tr>`);
    }
    blocks.push(`<h2 id="${cls}">${CLS[cls]}</h2>
<div class="tw"><table><thead><tr><th>版</th><th>測定モード</th><th>1位</th><th>2位</th><th>3位</th></tr></thead><tbody>
${rows.join('\n')}
</tbody></table></div>`);
  }
  await write('/nenpi/rekidai/', layout({
    path: '/nenpi/rekidai/',
    title: `歴代の燃費1位(${source.years[0]}〜${source.years.at(-1)}年・軽自動車/普通車)`,
    description: `${source.years[0]}年から${source.years.at(-1)}年まで、各年の燃費上位3車種を軽自動車と普通・小型車に分けて掲載しています。`,
    body: `<h1>歴代の燃費1位(${source.years[0]}〜${source.years.at(-1)}年)</h1>
<p>国土交通省が毎年3月に公表する一覧をもとに、各年の燃費上位3車種(最良グレードの値)を並べました。ガソリン車とハイブリッド車が対象です。</p>
${blocks.join('\n')}
<p class="note">2019〜2020年ごろを境に、測定方法がJC08モードからWLTCモードへ切り替わりました。WLTCモードの方が実走行に近く、同じ車でも数値が低く出ます。</p>`,
  }));
}

// メーカー別(現行+過去の掲載車種)
const makers = [...new Map(models.map((m) => [m.makerSlug, m.maker])).entries()].sort((a, b) => a[0].localeCompare(b[0]));
await write('/maker/', layout({
  path: '/maker/', title: 'メーカー別の車種一覧', description: '国産メーカー別に、車両重量と燃費の一覧を掲載しています。',
  body: `<h1>メーカー別の車種一覧</h1><ul class="cards">${makers.map(([slug, name]) => `<li><a href="/maker/${slug}/">${esc(name)}</a>(現行${current.filter((m) => m.makerSlug === slug).length}車種)</li>`).join('')}</ul>`,
}));
for (const [slug, name] of makers) {
  const cur = current.filter((m) => m.makerSlug === slug).sort((a, b) => a.weightMin - b.weightMin);
  const past = models.filter((m) => m.makerSlug === slug && !m.current).sort((a, b) => b.year - a.year || a.name.localeCompare(b.name, 'ja'));
  const pastRows = past.map((m) => `<tr><td>${carLink(m)}</td><td>${CLS[m.cls]}</td><td class="n">${m.history[0].year}〜${m.year}</td><td class="n">${span(m.weightMin, m.weightMax)}</td><td class="n">${span(m.fuelMin, m.fuelMax)}</td><td>${m.mode}</td></tr>`).join('\n');
  await write(`/maker/${slug}/`, layout({
    path: `/maker/${slug}/`, title: `${name}の車種一覧(車両重量・燃費)`,
    description: `${name}の現行${cur.length}車種と過去の掲載${past.length}車種について、車両重量と燃費を一覧にしました(${edition}版)。`,
    body: `<h1>${esc(name)}の車種一覧(車両重量・燃費)</h1>
<h2>現行(${edition}版に掲載)${cur.length}車種</h2>${modelTable(cur, { rank: false })}
${past.length ? `<h2>過去に掲載されていた${past.length}車種</h2>
<div class="tw"><table><thead><tr><th>車種</th><th>区分</th><th>掲載年</th><th>車両重量(kg)</th><th>燃費(km/L)</th><th>測定モード</th></tr></thead><tbody>
${pastRows}
</tbody></table></div><p class="note">数値は最後に掲載された年の版のものです。</p>` : ''}`,
  }));
}

// 車種別
for (const m of models) {
  const vs = variants.filter((v) => v.id === m.id);
  const rows = vs.map((v) => `<tr><td>${esc(v.type)}</td><td>${esc(v.engine)}</td><td class="n">${v.displacement ?? '-'}</td><td>${esc(v.transmission ?? '-')}</td><td>${esc(v.drive ?? '-')}</td>
<td class="n" data-v="${v.weightMin}">${span(v.weightMin, v.weightMax)}</td><td class="n" data-v="${v.fuel}">${v.fuel}</td><td class="n">${v.capacity ?? '-'}</td></tr>`).join('\n');
  let rankNote = '';
  if (m.current) {
    const same = current.filter((x) => x.cls === m.cls);
    const wRank = [...same].sort((a, b) => a.weightMin - b.weightMin).indexOf(m) + 1;
    const nRank = [...same].sort((a, b) => b.fuelMax - a.fuelMax).indexOf(m) + 1;
    rankNote = `<p>${CLS[m.cls]}${same.length}車種の中で、車両重量は軽い方から${wRank}番目、燃費(最良グレード)は良い方から${nRank}番目です。</p>`;
  } else {
    rankNote = `<p class="notice">この車種は${edition}版には掲載されていません。下の数値は、最後に掲載された${m.year}年3月版のものです。</p>`;
  }
  await write(`/car/${m.id}/`, layout({
    path: `/car/${m.id}/`,
    title: `${m.maker} ${m.name}の車両重量・燃費${m.history.length > 1 ? 'と推移' : ''}(型式別)`,
    description: `${m.maker} ${m.name}の車両重量は${span(m.weightMin, m.weightMax, 'kg')}、${m.mode}モード燃費は${span(m.fuelMin, m.fuelMax, 'km/L')}です(${m.year}年3月版)。型式別の一覧${m.history.length > 1 ? `と${m.history[0].year}年からの推移` : ''}を掲載しています。`,
    body: `<p class="crumb"><a href="/">トップ</a> › <a href="/maker/${m.makerSlug}/">${esc(m.maker)}</a></p>
<h1>${esc(m.maker)} ${esc(m.name)}の車両重量・燃費</h1>
${rankNote}
<table class="kv">
<tr><th>車両重量</th><td>${span(m.weightMin, m.weightMax, 'kg')}</td></tr>
<tr><th>${m.mode}モード燃費</th><td>${span(m.fuelMin, m.fuelMax, 'km/L')}</td></tr>
<tr><th>乗車定員</th><td>${m.capacity ?? '-'}名</td></tr>
<tr><th>駆動方式</th><td>${esc(m.drives.join('・') || '-')}</td></tr>
<tr><th>総排気量</th><td>${esc(m.displacements.map((d) => `${d}L`).join('・') || '-')}</td></tr>
<tr><th>区分</th><td>${CLS[m.cls]}${m.oem ? '(他社からの供給車)' : ''}</td></tr>
</table>
${historySection(m)}
<h2>型式別の一覧(${m.year}年3月版・${vs.length}件)</h2>
<div class="tw"><table class="sortable"><thead><tr><th>型式</th><th>原動機</th><th>排気量(L)</th><th>変速機</th><th>駆動</th><th data-sort="n">車両重量(kg)</th><th data-sort="n">${m.mode}燃費(km/L)</th><th>定員</th></tr></thead>
<tbody>
${rows}
</tbody></table></div>
<p><a href="/weight/${m.cls}/">${CLS[m.cls]}の車両重量一覧</a> ／ <a href="/nenpi/${m.cls}/">${CLS[m.cls]}の燃費ランキング</a></p>`,
  }));
}

// トップ
const kei = current.filter((m) => m.cls === 'kei');
await write('/', layout({
  path: '/', title: '車両重量・燃費の一覧と推移',
  description: `国産乗用車${current.length}車種の車両重量とWLTCモード燃費、${source.years[0]}年からの推移を、国土交通省の公表データから一覧にしています。`,
  body: `<h1>車の車両重量・燃費を一覧と推移で比較</h1>
<p>国土交通省が公表している「自動車燃費一覧」をもとに、国産ガソリン乗用車の車両重量と燃費を掲載しています。現行${current.length}車種(軽自動車${kei.length}・普通小型車${current.length - kei.length})に加え、${source.years[0]}年以降に掲載された過去の${models.length - current.length}車種と、年度ごとの推移も見られます。</p>
<ul class="cards">
<li><a href="/weight/">車両重量一覧(軽い順)</a></li><li><a href="/weight/kei/">軽自動車の車両重量一覧</a></li>
<li><a href="/nenpi/">燃費ランキング</a></li><li><a href="/nenpi/kei/">軽自動車の燃費ランキング</a></li>
<li><a href="/nenpi/rekidai/">歴代の燃費1位</a></li><li><a href="/maker/">メーカー別</a></li></ul>
<h2>軽自動車 車両重量が軽い10車種</h2>
${modelTable([...kei].sort((a, b) => a.weightMin - b.weightMin).slice(0, 10))}`,
}));

// 共通ファイル
await writeFile(join(DIST_DIR, 'style.css'), `body{font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP",sans-serif;margin:0;color:#1f2933;line-height:1.7;background:#fff}
header{display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;padding:12px 16px;border-bottom:1px solid #d9e0e6}
.logo{font-weight:700;font-size:1.1rem;color:#1f2933;text-decoration:none}
nav{display:flex;flex-wrap:wrap;gap:4px 14px}a{color:#0b5cad}
main{max-width:960px;margin:0 auto;padding:16px}
h1{font-size:1.5rem;line-height:1.4}h2{font-size:1.2rem;margin-top:2em}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.95rem}
th,td{border:1px solid #d9e0e6;padding:6px 8px;text-align:left;white-space:nowrap}
th{background:#f1f4f7}th[data-sort]{cursor:pointer}th[data-sort]::after{content:" ⇅";color:#7b8794}
td.n{text-align:right;font-variant-numeric:tabular-nums}
.kv{width:auto}.kv th{width:9em}
.tabs a,.tabs strong{display:inline-block;margin-right:12px}
.cards{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:8px}.cards li{border:1px solid #d9e0e6;border-radius:6px;padding:8px 12px}
.note,.crumb,.sub,footer,figcaption{color:#52606d;font-size:.85rem}
.notice{background:#fff8e1;border:1px solid #f0d58c;border-radius:6px;padding:8px 12px}
figure{margin:16px 0}svg{width:100%;max-width:640px;height:auto}svg text{font-size:12px;fill:#52606d}
.grid{stroke:#e4e9ee;stroke-width:1}.line{fill:none;stroke:#0b5cad;stroke-width:2}.dot{fill:#0b5cad}
footer{max-width:960px;margin:32px auto;padding:16px;border-top:1px solid #d9e0e6}
`);
await writeFile(join(DIST_DIR, 'sort.js'), `// 見出しクリックで数値列を並び替える
document.querySelectorAll('table.sortable').forEach((t) => {
  t.querySelectorAll('th[data-sort]').forEach((th) => {
    th.addEventListener('click', () => {
      const i = [...th.parentNode.children].indexOf(th);
      const asc = th.dataset.dir !== 'asc';
      th.dataset.dir = asc ? 'asc' : 'desc';
      const body = t.tBodies[0];
      const val = (r) => Number(r.children[i].dataset.v ?? r.children[i].textContent.replace(/,/g, ''));
      [...body.rows].sort((a, b) => (asc ? val(a) - val(b) : val(b) - val(a))).forEach((r) => body.appendChild(r));
    });
  });
});
`);
await writeFile(join(DIST_DIR, 'robots.txt'), `User-agent: *\nAllow: /\nSitemap: ${SITE_URL}/sitemap.xml\n`);
await writeFile(join(DIST_DIR, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${pages.map((p) => `<url><loc>${SITE_URL}${p}</loc><lastmod>${source.fetchedAt}</lastmod></url>`).join('\n')}
</urlset>
`);
console.log(`${pages.length} ページを生成 → ${DIST_DIR}`);

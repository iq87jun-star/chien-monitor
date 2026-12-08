// data/cars.json から静的HTML一式(dist/)を生成する。
// 一覧ページ(車両重量・燃費)× 区分(全体・軽・普通小型)、メーカー別、車種別ページを出力する。
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { DATA_FILE, DIST_DIR, SITE_NAME, SITE_URL, SOURCE_NAME } from './config.mjs';

const data = JSON.parse(await readFile(DATA_FILE, 'utf8'));
const { models, variants, source } = data;
const CLS = { kei: '軽自動車', futsu: '普通・小型車' };
const edition = source.edition.normalize('NFKC'); // 例: R8.3
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const span = (a, b, unit = '') => (a === b ? `${a.toLocaleString()}${unit}` : `${a.toLocaleString()}〜${b.toLocaleString()}${unit}`);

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
<nav><a href="/weight/">車両重量</a><a href="/nenpi/">燃費</a><a href="/maker/">メーカー別</a></nav></header>
<main>
${body}
</main>
<footer>
<p>出典: <a href="${esc(source.pageUrl)}" rel="noopener">${SOURCE_NAME}(${esc(edition)}版)</a>をもとに作成。数値は届出値で、グレードや装備により異なります。購入時は販売店・メーカーの最新情報をご確認ください。</p>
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

// 車種一覧の表。sortKey 列の初期並びで順位を付ける
function modelTable(list, { rank = true } = {}) {
  const rows = list.map((m, i) => `<tr>${rank ? `<td class="n">${i + 1}</td>` : ''}
<td>${carLink(m)}</td><td><a href="/maker/${m.makerSlug}/">${esc(m.maker)}</a></td><td>${CLS[m.cls]}</td>
<td class="n" data-v="${m.weightMin}">${span(m.weightMin, m.weightMax)}</td>
<td class="n" data-v="${m.wltcMax}">${span(m.wltcMin, m.wltcMax)}</td>
<td class="n" data-v="${m.capacity ?? 0}">${m.capacity ?? '-'}</td><td>${esc(m.drives.join('・'))}</td></tr>`).join('\n');
  return `<div class="tw"><table class="sortable">
<thead><tr>${rank ? '<th>順位</th>' : ''}<th>車種</th><th>メーカー</th><th>区分</th><th data-sort="n">車両重量(kg)</th><th data-sort="n">WLTC燃費(km/L)</th><th data-sort="n">定員</th><th>駆動</th></tr></thead>
<tbody>
${rows}
</tbody></table></div>
<p class="note">見出し(車両重量・燃費・定員)を押すと並び替えできます。</p>`;
}

// 数字の変化や特徴を1〜2文で説明する定型文(作文はしない。数値から機械的に組み立てる)
function summary(list, kind) {
  if (!list.length) return '';
  if (kind === 'weight') {
    const light = list[0], heavy = list.reduce((a, b) => (b.weightMax > a.weightMax ? b : a));
    return `掲載${list.length}車種のうち、最も軽いのは${light.maker} ${light.name}(${span(light.weightMin, light.weightMax, 'kg')})、最も重いのは${heavy.maker} ${heavy.name}(${span(heavy.weightMin, heavy.weightMax, 'kg')})です。`;
  }
  const best = list[0], worst = list[list.length - 1];
  return `掲載${list.length}車種のうち、WLTCモード燃費が最も良いのは${best.maker} ${best.name}(最良グレードで${best.wltcMax}km/L)、最も低いのは${worst.maker} ${worst.name}(同${worst.wltcMax}km/L)です。`;
}

const scopes = [
  { key: '', label: '国産乗用車', filter: () => true },
  { key: 'kei', label: '軽自動車', filter: (m) => m.cls === 'kei' },
  { key: 'futsu', label: '普通・小型車', filter: (m) => m.cls === 'futsu' },
];
const scopeNav = (base, cur) => `<p class="tabs">${scopes.map((s) => (s.key === cur ? `<strong>${s.label}</strong>` : `<a href="/${base}/${s.key ? `${s.key}/` : ''}">${s.label}</a>`)).join(' ')}</p>`;

await rm(DIST_DIR, { recursive: true, force: true });

// 車両重量一覧・燃費一覧
for (const s of scopes) {
  const list = models.filter(s.filter);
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
  const byNenpi = [...list].sort((a, b) => b.wltcMax - a.wltcMax || b.wltcMin - a.wltcMin);
  await write(`/nenpi/${sub}`, layout({
    path: `/nenpi/${sub}`,
    title: `${s.label}の燃費ランキング(${edition}版・WLTCモード)`,
    description: `${s.label}${list.length}車種のWLTCモード燃費を良い順に並べました。国土交通省の公表データ(${edition}版)にもとづきます。`,
    body: `<h1>${s.label}の燃費ランキング(WLTCモード)</h1>${scopeNav('nenpi', s.key)}
<p>${summary(byNenpi, 'nenpi')}</p>
${modelTable(byNenpi)}
<h2>WLTCモード燃費とは</h2>
<p>市街地・郊外・高速道路の走行を組み合わせた国際的な測定方法による燃費です。実際の燃費は、運転のしかたや季節、エアコンの使用などで変わります。</p>`,
  }));
}

// メーカー別
const makers = [...new Map(models.map((m) => [m.makerSlug, m.maker])).entries()];
await write('/maker/', layout({
  path: '/maker/', title: 'メーカー別の車種一覧', description: '国産メーカー別に、車両重量と燃費の一覧を掲載しています。',
  body: `<h1>メーカー別の車種一覧</h1><ul class="cards">${makers.map(([slug, name]) => `<li><a href="/maker/${slug}/">${esc(name)}</a>(${models.filter((m) => m.makerSlug === slug).length}車種)</li>`).join('')}</ul>`,
}));
for (const [slug, name] of makers) {
  const list = models.filter((m) => m.makerSlug === slug).sort((a, b) => a.weightMin - b.weightMin);
  await write(`/maker/${slug}/`, layout({
    path: `/maker/${slug}/`, title: `${name}の車種一覧(車両重量・燃費)`,
    description: `${name}の${list.length}車種について、車両重量とWLTCモード燃費を一覧にしました(${edition}版)。`,
    body: `<h1>${esc(name)}の車種一覧(車両重量・燃費)</h1><p>${esc(name)}の乗用車${list.length}車種を、車両重量の軽い順に掲載しています。</p>${modelTable(list, { rank: false })}`,
  }));
}

// 車種別
for (const m of models) {
  const vs = variants.filter((v) => v.cls === m.cls && v.makerSlug === m.makerSlug && v.name === m.name);
  const same = models.filter((x) => x.cls === m.cls);
  const wRank = [...same].sort((a, b) => a.weightMin - b.weightMin).indexOf(m) + 1;
  const nRank = [...same].sort((a, b) => b.wltcMax - a.wltcMax).indexOf(m) + 1;
  const rows = vs.map((v) => `<tr><td>${esc(v.type)}</td><td>${esc(v.engine)}</td><td class="n">${v.displacement ?? '-'}</td><td>${esc(v.transmission ?? '-')}</td><td>${esc(v.drive ?? '-')}</td>
<td class="n" data-v="${v.weightMin}">${span(v.weightMin, v.weightMax)}</td><td class="n" data-v="${v.wltc}">${v.wltc}</td><td class="n">${v.capacity ?? '-'}</td></tr>`).join('\n');
  await write(`/car/${m.id}/`, layout({
    path: `/car/${m.id}/`,
    title: `${m.maker} ${m.name}の車両重量・燃費(型式別)`,
    description: `${m.maker} ${m.name}の車両重量は${span(m.weightMin, m.weightMax, 'kg')}、WLTCモード燃費は${span(m.wltcMin, m.wltcMax, 'km/L')}です。型式別の一覧を掲載しています。`,
    body: `<p class="crumb"><a href="/">トップ</a> › <a href="/maker/${m.makerSlug}/">${esc(m.maker)}</a></p>
<h1>${esc(m.maker)} ${esc(m.name)}の車両重量・燃費</h1>
<table class="kv">
<tr><th>車両重量</th><td>${span(m.weightMin, m.weightMax, 'kg')}</td></tr>
<tr><th>WLTCモード燃費</th><td>${span(m.wltcMin, m.wltcMax, 'km/L')}</td></tr>
<tr><th>乗車定員</th><td>${m.capacity ?? '-'}名</td></tr>
<tr><th>駆動方式</th><td>${esc(m.drives.join('・') || '-')}</td></tr>
<tr><th>総排気量</th><td>${esc(m.displacements.map((d) => `${d}L`).join('・') || '-')}</td></tr>
<tr><th>区分</th><td>${CLS[m.cls]}${m.oem ? '(他社からの供給車)' : ''}</td></tr>
</table>
<p>${CLS[m.cls]}${same.length}車種の中で、車両重量は軽い方から${wRank}番目、燃費(最良グレード)は良い方から${nRank}番目です。</p>
<h2>型式別の一覧(${vs.length}件)</h2>
<div class="tw"><table class="sortable"><thead><tr><th>型式</th><th>原動機</th><th>排気量(L)</th><th>変速機</th><th>駆動</th><th data-sort="n">車両重量(kg)</th><th data-sort="n">WLTC燃費(km/L)</th><th>定員</th></tr></thead>
<tbody>
${rows}
</tbody></table></div>
<p><a href="/weight/${m.cls}/">${CLS[m.cls]}の車両重量一覧</a> ／ <a href="/nenpi/${m.cls}/">${CLS[m.cls]}の燃費ランキング</a></p>`,
  }));
}

// トップ
const kei = models.filter((m) => m.cls === 'kei');
await write('/', layout({
  path: '/', title: '車両重量・燃費の一覧',
  description: `国産乗用車${models.length}車種の車両重量とWLTCモード燃費を、国土交通省の公表データ(${edition}版)から一覧にしています。`,
  body: `<h1>車の車両重量・燃費を一覧で比較</h1>
<p>国土交通省が公表している「自動車燃費一覧」(${esc(edition)}版)をもとに、国産ガソリン乗用車${models.length}車種(軽自動車${kei.length}・普通小型車${models.length - kei.length})、${variants.length}型式の車両重量と燃費を掲載しています。</p>
<ul class="cards">
<li><a href="/weight/">車両重量一覧(軽い順)</a></li><li><a href="/weight/kei/">軽自動車の車両重量一覧</a></li>
<li><a href="/nenpi/">燃費ランキング</a></li><li><a href="/nenpi/kei/">軽自動車の燃費ランキング</a></li>
<li><a href="/maker/">メーカー別</a></li></ul>
<h2>軽自動車 車両重量が軽い10車種</h2>
${modelTable([...kei].sort((a, b) => a.weightMin - b.weightMin).slice(0, 10))}`,
}));

// 共通ファイル
await writeFile(join(DIST_DIR, 'style.css'), `body{font-family:system-ui,-apple-system,"Hiragino Sans","Noto Sans JP",sans-serif;margin:0;color:#1f2933;line-height:1.7;background:#fff}
header{display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;padding:12px 16px;border-bottom:1px solid #d9e0e6}
.logo{font-weight:700;font-size:1.1rem;color:#1f2933;text-decoration:none}
nav a{margin-right:14px}a{color:#0b5cad}
main{max-width:960px;margin:0 auto;padding:16px}
h1{font-size:1.5rem;line-height:1.4}h2{font-size:1.2rem;margin-top:2em}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.95rem}
th,td{border:1px solid #d9e0e6;padding:6px 8px;text-align:left;white-space:nowrap}
th{background:#f1f4f7}th[data-sort]{cursor:pointer}th[data-sort]::after{content:" ⇅";color:#7b8794}
td.n{text-align:right;font-variant-numeric:tabular-nums}
.kv{width:auto}.kv th{width:9em}
.tabs a,.tabs strong{display:inline-block;margin-right:12px}
.cards{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:8px}.cards li{border:1px solid #d9e0e6;border-radius:6px;padding:8px 12px}
.note,.crumb,footer{color:#52606d;font-size:.85rem}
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

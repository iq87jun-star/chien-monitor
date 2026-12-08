// 車スペックデータベース 共通設定
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

export const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
export const RAW_DIR = join(ROOT, 'data', 'raw');
export const DATA_FILE = join(ROOT, 'data', 'cars.json');
export const DIST_DIR = join(ROOT, 'dist');

// 公開時に実ドメインへ差し替える(sitemap・canonical 用)
export const SITE_URL = process.env.KURUMA_SITE_URL ?? 'https://example.com';
export const SITE_NAME = '車スペック一覧';

// 国土交通省「自動車燃費一覧」の年度一覧ページ(毎年3月に新年度版が追加される)
export const MLIT_BASE = 'https://www.mlit.go.jp';
export const MLIT_INDEX = `${MLIT_BASE}/jidosha/jidosha_mn10_000002.html`;
export const SOURCE_NAME = '国土交通省「自動車燃費一覧」';

// 取り込む区分。年度ページ内でリンク文字列が match に合うExcelのうち、
// 測定モードごとに最初のものを使う(同じ文字列の貨物車用が後ろにあるため)
export const TARGETS = [
  { key: 'kei', label: '軽自動車', match: /^軽自動車/ },
  { key: 'futsu', label: '普通・小型車', match: /^普通\/小型自動車/ },
];
// 取り込む測定モード(新しい順)。10・15モードは古く比較しにくいため対象外
export const MODES = ['WLTC', 'JC08'];
// Excelで公開されている最初の版。これより前はPDFのみ
export const FIRST_YEAR = 2013;

export const UA = 'kuruma-spec-db/0.1 (static site generator)';

// 版の表記(R8.3 / H25.3)→ 西暦
export function editionYear(ed) {
  const m = ed.normalize('NFKC').replace(/\s/g, '').match(/^([RH])(\d+)/);
  if (!m) return null;
  return (m[1] === 'R' ? 2018 : 1988) + Number(m[2]);
}

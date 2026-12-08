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

// 取り込むファイル。年度ページ内でリンク文字列が match に合う最初のExcelを使う
// (同じ文字列の貨物車用が後ろにあるため「最初」に限定する)
export const TARGETS = [
  { key: 'kei', label: '軽自動車', match: /^軽自動車（WLTCモード）$/ },
  { key: 'futsu', label: '普通・小型車', match: /^普通\/小型自動車（WLTCモード）$/ },
];

export const UA = 'kuruma-spec-db/0.1 (static site generator)';

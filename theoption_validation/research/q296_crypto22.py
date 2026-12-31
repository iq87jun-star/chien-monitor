#!/usr/bin/env python3
"""Q296: 暗号資産(ビットコイン・イーサリアム)の翌朝 6:00 判定の商品(22H、1.85)を、2022 年からの値だけで機械的に選び(1 段目)、2017-08〜2021 年で 1 回だけ確かめる(2 段目)。登録文 = ideas.csv の Q296。発注・設定には触らない。Q295(金)と同じやり方。
値 = 取引所 Binance の公開の 1 分足(BTCUSDT・ETHUSDT、fetch_crypto.py → q249_crypto_table.py の表。0.01 ドル = 1 の整数)。
使い方: python3 -I -B q296_crypto22.py <q249_crypto_table.py の表 cr2.npz> --null 種の始め 回数 … 結果の向きを日ごとにでたらめに替えて何個通るか(2 つの銘柄は同じ札)
        同 --shift 種の始め 回数 … 結果はそのまま、条件だけを 30〜400 日ずらして何個通るか
        同 --pick 一覧.csv … 1 段目。2021 年までの値は使わない      同 --check 一覧.csv … 2 段目"""
import sys, os, csv, json, datetime as dt
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, q295_gold as G
D, EP, DAY = dt.date, G.EP, G.DAY; N0, N1, CUT, O0, O1, S1 = D(2022, 1, 1), D(2026, 11, 29), D(2024, 1, 1), D(2017, 8, 18), D(2021, 12, 30), D(2020, 8, 31)
BE = 1 / 1.85; ENT = range(8 * 60, 29 * 60 + 1, 60); COIN = ('BTC', 'ETH'); COND = ('1h', '4h', '24h', '株', '差')
def alldays(a, b): return [a + DAY * i for i in range((b - a).days + 1) if ((a + DAY * i).month, (a + DAY * i).day) not in ((12, 24), (12, 25), (12, 31), (1, 1))]
def stocks():
    j = json.load(open(os.path.join(HERE, 'calendars', 'gspc_daily.json')))['chart']['result'][0]; c = [(dt.datetime.fromtimestamp(t, G.U).date(), x) for t, x in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if x]; s = {b[0]: (b[1] > a[1]) - (b[1] < a[1]) for a, b in zip(c, c[1:])}; k = sorted(s)
    def f(d): i = G.bisect.bisect_left(k, d); return s[k[i - 1]] if i and (d - k[i - 1]).days <= 5 else 0
    return f
def build(tab, days):
    """(銘柄、時刻) ごとの (結果の向き、数えられるか、条件ごとの向き)"""
    Z = np.load(tab); T0 = int(Z['t0']); base = np.array([(d.toordinal() - EP) * 1440 - 540 for d in days]); st = stocks(); st = np.array([st(d) for d in days]); sat = np.array([d.weekday() == 5 for d in days]) * 1; P = {c: G.reader(Z[c + '_o'], Z[c + '_c'], T0) for c in COIN}; T = {}
    for c in COIN:
        at, ot = P[c], P[COIN[1 - COIN.index(c)]]; end = at(base + 1800)
        for m in ENT:
            t = base + m; e, y, oe, oy = at(t), at(t - 1440), ot(t), ot(t - 1440); g = (e > 0) & (y > 0) & (oe > 0) & (oy > 0); df = np.where(g, np.sign(e.astype(object) * oy - y.astype(object) * oe).astype(int), 0); T[c, m] = (G.sg(e, end, 1), (e > 0) & (end > 0), {'1h': G.sg(at(t - 60), e, 1), '4h': G.sg(at(t - 240), e, 1), '24h': G.sg(y, e, 1), '株': st, '差': df, '土曜': sat})
    return T
def scan(T, days, flip=None, shift=None):
    a = np.array([d < CUT for d in days]); out = []; cells = 0
    for (c, m), (r, ok, S) in T.items():
        r = r if flip is None else r * flip
        for cond in COND:
            s = S[cond] if shift is None else np.roll(S[cond], shift)
            for state in (1, -1):
                k = ok & (s == state); n = int(k.sum())
                for side in (1, -1):
                    cells += 1; w = (r == side) & k
                    if n < 500 or w.sum() < (BE + .01) * n: continue
                    h = [(w & x).sum() / max((k & x).sum(), 1) for x in (a, ~a)]
                    if min(h) >= BE: q = w.sum() / n; out.append((c, m, side, cond, state, n, int(w.sum()), 100 * q, (q - BE) / (q * (1 - q) / n) ** .5, 100 * h[0], 100 * h[1], 100 * ((r == side) & ok).sum() / ok.sum()))
    return out, cells
def thin(C):
    """z の大きい順に取り、同じ向きで時刻が 2 時間以内のもの(もう片方の銘柄も含む)は 1 つにまとめる。6 個まで"""
    r = []
    for x in sorted(C, key=lambda x: -x[8]):
        if all(not (y[2] == x[2] and abs(y[1] - x[1]) <= 120) for y in r): r.append(x)
    return r[:6], len(r)
CW = {'土曜': '', '1h': '直前 1 時間にその銘柄が', '4h': '直前 4 時間にその銘柄が', '24h': '前の日の同じ時刻からその銘柄が', '株': '前の晩までの米国株が', '差': '前の日の同じ時刻から、もう片方の銘柄より'}
name = lambda c, m, side, cond, state: '%s %s の%s・%s' % (c, G.hm(m), G.SD[side], '土曜だけ(追補33 で見張っている形)' if cond == '土曜' else CW[cond] + ({1: '強い', -1: '弱い'}[state] if cond == '差' else G.CN[state]))
if __name__ == '__main__':
    tab, mode = sys.argv[1:3]
    if mode != '--check':
        days = alldays(N0, N1); T = build(tab, days)
        if mode in ('--null', '--shift'):
            a, k = int(sys.argv[3]), int(sys.argv[4]); R = []
            for s in range(a, a + k): g = np.random.default_rng(s); C, n = scan(T, days, g.choice((-1, 1), len(days))) if mode == '--null' else scan(T, days, None, int(g.integers(30, 401))); R.append((len(C), len(thin(C)[0])))
            R = np.array(R); print('%s: セル %d、%d 回: 通ったセルの平均 %.2f(最大 %d)、1 つも通らない回 %d、まとめた後の平均 %.2f(最大 %d)' % (mode, n, len(R), R[:, 0].mean(), R[:, 0].max(), (R[:, 0] == 0).sum(), R[:, 1].mean(), R[:, 1].max())); sys.exit()
        f = sys.argv[3]; assert mode == '--pick' and not os.path.exists(f), '一覧がもうある'; C, n = scan(T, days); P, nt = thin(C); print('日 %d、セル %d、通ったセル %d、まとめた後 %d、残す %d' % (len(days), n, len(C), nt, len(P)))
        for x in sorted(C, key=lambda x: -x[8]): print('  %s %s: %d 本 %d 勝ち %.1f%%(z %.2f)〜2023 %.1f / 2024〜 %.1f | 条件なしの同じ時刻 %.1f%%' % ('*' if x in P else ' ', name(*x[:5]), *x[5:]))
        with open(f, 'w', newline='', encoding='utf-8') as h: w = csv.writer(h); w.writerow('coin minute side cond state n wins name'.split()); [w.writerow([*x[:7], name(*x[:5])]) for x in [('ETH', 480, 1, '土曜', 1, 0, 0)] + P]
        print('一覧を書いた:', f)
    else:
        days = alldays(O0, O1); T = build(tab, days); yr = np.array([x.year for x in days]); before = np.array([x <= S1 for x in days]); print('日 %d。形 | 2022〜2026(選んだ値) | 2017-08〜2021 | 〜2019 / 2020〜2021 | 条件なし | 判定' % len(days))
        for x in csv.DictReader(open(sys.argv[3], encoding='utf-8')):
            c, m, side, cond, state = x['coin'], int(x['minute']), int(x['side']), x['cond'], int(x['state']); r, ok, S = T[c, m]; k = ok & (S[cond] == state) & (before if cond == '土曜' else True); w = (r[k] == side).astype(float); n, q, g, z = G.stats(w, BE); y = yr[k]; h = G.stats(w[y < 2020], BE), G.stats(w[y >= 2020], BE)
            line = g >= 1.5 and (cond == '土曜' or min(h[0][2], h[1][2]) >= 0); j = '合格(仮)' if line and z >= 2 else '惜しい' if line and z >= 1.3 else '不合格'
            print('  %s | %s 本 %s 勝ち | %d 本 %d 勝ち %.1f%%(余り %+.1fpt、z %.2f)年 %s | %.1f%%(%d)/ %.1f%%(%d) | %.1f%% | %s' % (x['name'], x['n'], x['wins'], n, w.sum(), q, g, z, ' '.join('%02d:%.0f' % (a % 100, 100 * w[y == a].mean()) for a in range(2017, 2022) if (y == a).any()), h[0][1], h[0][0], h[1][1], h[1][0], 100 * ((r == side) & ok).sum() / ok.sum(), j))

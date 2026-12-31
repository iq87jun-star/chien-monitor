#!/usr/bin/env python3
"""Q294: 2012〜2026 年の値だけで候補を機械的に選び(1 段目)、選ぶ時に使っていない 2003〜2011 年で 1 回だけ確かめる(2 段目)。登録文 = ideas.csv の Q294。発注・設定には触らない。
商品はザオプションの時刻固定の 3 つ: 23H(翌 6:00 判定、1.95)・1H(1.90)・15M(1.85)。16 通貨。ドルの 7 組から 9 つの掛け合わせを作る(2 つの時代で同じ作り方)。
使い方: python3 -I -B q294_two_stage.py <fd7.npz> <o2.npz> <to_live.py のある場所> --null 種の始め 回数 … 結果の向きを日ごとにでたらめに替えて、わけの無い値で何個通るか
        同                                                                     --pick 一覧.csv    … 1 段目。古い側は読まない
        python3 -I -B q294_two_stage.py <古い表 npz,…> <French の zip> <to_live.py のある場所> --check 一覧.csv  … 2 段目"""
import sys, os, csv, io, json, bisect, zipfile, datetime as dt
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, sys.argv[3])
import numpy as np, to_live as L
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); N0, N1, CUT, Y3, O0, O1 = D(2012, 1, 2), D(2026, 12, 21), D(2020, 1, 1), D(2023, 12, 22), D(2003, 1, 2), D(2011, 12, 30)
MAJ = ('USDJPY', 'EURUSD', 'GBPUSD', 'AUDUSD', 'NZDUSD', 'USDCHF', 'USDCAD'); CROSS = {'EURJPY': ('EURUSD', 'USDJPY', 1), 'GBPJPY': ('GBPUSD', 'USDJPY', 1), 'AUDJPY': ('AUDUSD', 'USDJPY', 1), 'NZDJPY': ('NZDUSD', 'USDJPY', 1), 'CHFJPY': ('USDJPY', 'USDCHF', -1), 'CADJPY': ('USDJPY', 'USDCAD', -1), 'EURGBP': ('EURUSD', 'GBPUSD', -1), 'EURAUD': ('EURUSD', 'AUDUSD', -1), 'GBPAUD': ('GBPUSD', 'AUDUSD', -1)}
PAIRS = MAJ + tuple(CROSS); K = lambda p: 1000. if p.endswith('JPY') else 100000.
COLS = np.arange(4 * 60, 30 * 60 + 1, 15); COL = {int(m): i for i, m in enumerate(COLS)}                       # 日本時間 0:00 からの分。4:00〜翌 6:00 の 15 分きざみ
BE = {'23H': 1 / 1.95, '1H': 1 / 1.9, '15M': 1 / 1.85}; ENT = {'23H': range(8 * 60, 29 * 60 + 1, 60), '1H': range(8 * 60, 28 * 60 + 1, 60), '15M': range(8 * 60, 29 * 60 + 31, 15)}
COND = ('なし', '1h', '4h', '24h', '株')
def weekdays(a, b):
    r = []
    while a <= b:
        if a.weekday() < 5 and (a.month, a.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)): r.append(a)     # 業者が休む日は除く
        a += DAY
    return r
def stocks(french=None):
    """その日の日本の朝 6:00 までに引けた、直前の米国の取引日の向き(+1/−1)"""
    j = json.load(open(os.path.join(HERE, 'calendars', 'gspc_daily.json')))['chart']['result'][0]; c = [(dt.datetime.fromtimestamp(t, U).date(), x) for t, x in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if x]; s = {b[0]: 1 if b[1] > a[1] else -1 for a, b in zip(c, c[1:])}
    if french:
        z = zipfile.ZipFile(french)
        for l in z.read(z.namelist()[0]).decode('latin-1').splitlines():
            q = [x.strip() for x in l.split(',')]
            if len(q) >= 5 and len(q[0]) == 8 and q[0].isdigit() and q[0] < '20100105': s[D(int(q[0][:4]), int(q[0][4:6]), int(q[0][6:]))] = 1 if float(q[1]) + float(q[4]) > 0 else -1
    k = sorted(s)
    def f(d): i = bisect.bisect_left(k, d); return s[k[i - 1]] if i and (d - k[i - 1]).days <= 5 else 0        # d = 日本の日付。前の日までの米国の日付
    return f
def table(files, days):
    """通貨 → (値 [日 × 時刻]、6:00 の直前の値、幅が広いか)。値は 真ん中 × 2 × 桁 の整数(0.1 pip = 2)、無ければ −1"""
    has = {f: set(np.load(f).files) for f in files}; base = np.array([(d.toordinal() - 719163) * 1440 - 540 for d in days]); M = {}
    for p in MAJ:
        f = [f for f in files if p + '_o' in has[f]][0]; Z = np.load(f); t0 = int(Z['t0']); o, c = Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64); n = len(o); i = np.arange(n); ok = o >= 0; last = np.maximum.accumulate(np.where(ok, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; near = i - prev <= 10; bf = np.where(near, c[np.maximum(prev, 0)], -1); at = np.where(ok, o, bf); new = p + '_w' in has[f]
        w = Z[p + '_w'] > 3 * float(np.median(Z[p + '_w'][(i % 60 == 0) & (Z[p + '_s'] == 1)])) if new else np.zeros(n, bool); ix = base[:, None] + COLS[None, :] - t0; g = (ix >= 0) & (ix < n); jx = np.clip(ix, 0, n - 1); k = 1 if new else 2
        A = np.where(g & (at[jx] >= 0), at[jx] * k, -1); e = base + 1800 - t0; h = (e >= 0) & (e < n); J = np.where(h & (bf[np.clip(e, 0, n - 1)] >= 0), bf[np.clip(e, 0, n - 1)] * k, -1); M[p] = (A, J, g & w[jx]); del Z, o, c, at, bf, w, last, prev, near
    for p, (a, b, s) in CROSS.items():
        def mix(x, y): u, v = x / 2 / K(a), y / 2 / K(b); r = np.where((x > 0) & (y > 0), 2 * np.rint((u * v if s > 0 else u / np.where(v > 0, v, 1)) * K(p)), -1); return r.astype(np.int64)
        M[p] = (mix(M[a][0], M[b][0]), mix(M[a][1], M[b][1]), M[a][2] | M[b][2])
    return M
sg = lambda x, y: np.where((x < 0) | (y < 0), 0, np.where(y - x >= 2, 1, np.where(y - x <= -2, -1, 0)))
def signals(M, p, m, days, st):
    A, J, W = M[p]; e = A[:, COL[m]]; r = {'なし': np.ones(len(days), int)}
    for k, b in (('1h', 60), ('4h', 240)): r[k] = np.where(W[:, COL[m - b]], 0, sg(A[:, COL[m - b]], e)) if m - b in COL else np.zeros(len(days), int)
    q = np.r_[-1, e[:-1]]; gap = np.r_[99, np.diff([d.toordinal() for d in days])]; r['24h'] = np.where(gap <= 3, sg(q, e), 0); r['株'] = st; return r
def outcome(M, p, prod, m):
    A, J, W = M[p]; e = A[:, COL[m]]; x = J if prod == '23H' else A[:, COL[m + (60 if prod == '1H' else 15)]]; ok = (e >= 0) & (x >= 0) & ~W[:, COL[m]]
    if prod != '23H': ok &= ~W[:, COL[m + (60 if prod == '1H' else 15)]]
    return sg(e, x), ok
def known(prod, p, m, side, cond, state):
    """すでに使っている・閉じた系統。候補に数えない"""
    y = p.endswith('JPY')
    if y and side == 1 and m >= 21 * 60: return '夜の円の上(本番)'
    if y and 9 * 60 + 30 <= m <= 10 * 60 + 15: return '仲値の前後(本番)'
    if p in ('EURAUD', 'GBPAUD') and side == -1 and m <= 9 * 60: return '朝のユーロ豪ドルの下(本番)'
    if prod == '15M' and 23 * 60 + 30 <= m <= 25 * 60 + 15: return 'ロンドンの値決めの前後(Q191・Q242〜)'
    if ('AUD' in p or 'NZD' in p) and prod == '15M' and 8 * 60 <= m <= 9 * 60: return 'シドニーの値決め・朝 8:00 の豪ドル(Q169・Q247〜Q252)'
    if p == 'USDCHF' and side == 1 and prod == '23H' and m == 29 * 60: return 'USDCHF 5:00(Q080〜・Q293 で不合格)'
    return ''
def stats(w, b): n = len(w); q = w.mean() if n else float('nan'); s = (q * (1 - q) / n) ** .5 if n else 0; return n, 100 * q, 100 * (q - b), (q - b) / s if s else float('nan')
def scan(M, days, flip=None):
    """通ったセルの一覧。flip = 日ごとの符号(結果だけに掛ける)"""
    d = np.array([x.toordinal() for x in days]); a, c = d < CUT.toordinal(), d >= Y3.toordinal(); st = np.array([ST(x) for x in days]); out = []; cells = 0
    for prod in BE:
        be = BE[prod]
        for p in PAIRS:
            for m in ENT[prod]:
                r, ok = outcome(M, p, prod, m); r = r if flip is None else r * flip; S = signals(M, p, m, days, st)
                for cond in COND:
                    for state in ((1,) if cond == 'なし' else (1, -1)):
                        k = ok & (S[cond] == state); n = int(k.sum())
                        if n < 500: cells += 2; continue
                        for side in (1, -1):
                            cells += 1; w = (r == side) & k; q = w.sum() / n
                            if q < be + .03: continue
                            z = (q - be) / (q * (1 - q) / n) ** .5; h = [(w & x).sum() / max((k & x).sum(), 1) for x in (a, ~a, c)]
                            if z >= 2.5 and h[0] >= be + .01 and h[1] >= be + .01 and h[2] >= be: out.append((prod, p, m, side, cond, state, n, 100 * q, 100 * (q - be), z, 100 * h[0], 100 * h[1], 100 * h[2], known(prod, p, m, side, cond, state)))
    return out, cells
def thin(C):
    """z の大きい順に取り、同じ商品・通貨・向きで時刻が近いもの(23H は 2 時間、1H は 1 時間、15M は 30 分まで)は 1 つにまとめる。12 個まで"""
    near = {'23H': 120, '1H': 60, '15M': 30}; r = []
    for x in sorted((x for x in C if not x[13]), key=lambda x: -x[9]):
        if all(not (y[0] == x[0] and y[1] == x[1] and y[3] == x[3] and abs(y[2] - x[2]) <= near[x[0]]) for y in r): r.append(x)
    return r[:12], len(r)
hm = lambda m: '%d:%02d' % (m // 60 % 24, m % 60) + ('(翌)' if m >= 1440 else ''); SD = {1: '上', -1: '下'}; CN = {1: '上げ', -1: '下げ'}
name = lambda x: '%s %s %s の%s・%s' % (x[0], x[1], hm(x[2]), SD[x[3]], '条件なし' if x[4] == 'なし' else {'1h': '直前 1 時間', '4h': '直前 4 時間', '24h': '前の日の同じ時刻から', '株': '前の晩の米国株'}[x[4]] + CN[x[5]])
if __name__ == '__main__':
    if '--check' not in sys.argv:
        ST = stocks(); days = weekdays(N0, N1); M = table(sys.argv[1:3], days)
        if '--null' in sys.argv:
            R = []
            a = int(sys.argv[sys.argv.index('--null') + 1])
            for s in range(a, a + int(sys.argv[sys.argv.index('--null') + 2])): C, n = scan(M, days, np.random.default_rng(s).choice((-1, 1), len(days))); R.append((len(C), len(thin(C)[0])))
            R = np.array(R); print('セル %d。でたらめ %d 回: 通ったセルの平均 %.2f(最大 %d)、1 つも通らない回 %d、まとめた後の平均 %.2f(最大 %d)' % (n, len(R), R[:, 0].mean(), R[:, 0].max(), (R[:, 0] == 0).sum(), R[:, 1].mean(), R[:, 1].max())); sys.exit()
        f = sys.argv[sys.argv.index('--pick') + 1]; assert not os.path.exists(f), '一覧がもうある'; C, n = scan(M, days); T, nt = thin(C); print('セル %d、通ったセル %d(うち既知 %d)、まとめた後 %d、残す %d' % (n, len(C), sum(bool(x[13]) for x in C), nt, len(T)))
        import collections
        for k, v in collections.Counter((x[13], x[0]) for x in C if x[13]).items(): print('  既知: %s %s %d セル' % (k[0], k[1], v))
        for x in sorted((x for x in C if not x[13]), key=lambda x: -x[9]): print('  %s %s: %d 本 %.1f%%(余り %+.1fpt、z %.2f)〜2019 %.1f / 2020〜 %.1f / 直近 3 年 %.1f' % ('*' if x in T else ' ', name(x), x[6], x[7], x[8], x[9], *x[10:13]))
        with open(f, 'w', newline='', encoding='utf-8') as h: w = csv.writer(h); w.writerow('product pair minute side cond state n rate margin z y1219 y2026 y3 name'.split()); [w.writerow([*x[:6], x[6], *('%.3f' % v for v in x[7:13]), name(x)]) for x in T]
        print('一覧を書いた:', f)
    else:
        ST = stocks(sys.argv[2]); days = weekdays(O0, O1); M = table(sys.argv[1].split(','), days); st = np.array([ST(x) for x in days]); yr = np.array([x.year for x in days]); print('形 | 2012〜2026(選んだ時) | 2003〜2011 | 判定')
        for x in csv.DictReader(open(sys.argv[sys.argv.index('--check') + 1], encoding='utf-8')):
            prod, p, m, side, cond, state = x['product'], x['pair'], int(x['minute']), int(x['side']), x['cond'], int(x['state']); r, ok = outcome(M, p, prod, m); k = ok & (signals(M, p, m, days, st)[cond] == state); r = r[k]; w = np.where(r == side, 1., np.where(r == 0, .5, 0.)); n, q, g, z = stats(w, BE[prod]); y = yr[k]
            j = '合格(仮)' if g >= 1.5 and z >= 2 else '惜しい' if g >= 1.5 and z >= 1.3 else '不合格'; print('  %s | %s 本 %.1f%%(余り %+.1f、z %.2f) | %d 本 %.1f%%(余り %+.1fpt、z %.2f、動きなし %d)年 %s | %s' % (x['name'], x['n'], float(x['rate']), float(x['margin']), float(x['z']), n, q, g, z, int((r == 0).sum()), ' '.join('%02d:%.0f' % (a % 100, 100 * w[y == a].mean()) for a in range(2003, 2012) if (y == a).any()), j))

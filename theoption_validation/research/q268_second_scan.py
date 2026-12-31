#!/usr/bin/env python3
"""Q268: 値決めの時刻(仲値 9:55、シドニー = 日本の 8:55、ロンドン 16:00)のまわりを、5 秒きざみ × 15・30 秒の商品 × 4 つの向きで総当たりする。登録文面(ideas.csv の Q268)どおり、計算は 1 回。
使い方: python3 -I -B q268_second_scan.py <ティックの窓の置き場(q264_fetch_ticks.py の出力)> <q239_build_table.py の npz> <to_live.py のある場所> <q224_london60_days.csv> <出力のフォルダー> [--flip 種]
値 = その時刻か直前の最後のティックの(買値 + 売値)の整数。30 秒より古ければ数えない。買った向きに 0.1 pip(2)以上動いた時だけ勝ち。2026 年のファイルは読まない(登録の決まり)
--flip = ティックの並びを日ごとに乱数で上下ひっくり返した作り物(直前 15 分の向きはそのまま)"""
import sys, os, glob, csv, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
A = sys.argv[1:]; FLIP = np.random.default_rng(int(A[A.index('--flip') + 1])) if '--flip' in A else None
sys.path.insert(0, A[2]); import to_live as L
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'); Z = np.load(A[1]); T0 = int(Z['t0']); PAIRS = ('USDJPY', 'EURJPY', 'GBPJPY')
PAY = lambda p, n: {15: 2.05, 30: 2.00}[n] if p == 'USDJPY' else {15: 2.00, 30: 1.95}[n]
WIN = {'東京': (JST, 9, 40, 1770), '朝': (JST, 8, 50, 690), 'ロンドン': (LDN, 15, 55, 990)}; DIR = ('上', '下', '同じ', '逆'); LEN = (15, 30)
ME = {r['ldn'] for r in csv.DictReader(open(A[3], encoding='utf-8-sig'))}
def sun(y, m): d = D(y, m, 1); return d + dt.timedelta(days=(6 - d.weekday()) % 7)
def group(w, d):
    if w == '東京': return 'ゴトー日' if L.is_gotobi(d) else 'ほかの営業日' if L.is_bizday(d) else None
    if w == '朝': return '4〜9 月' if sun(d.year, 4) <= d < sun(d.year, 10) else '10〜3 月'
    return '月末' if d.isoformat() in ME else '月末でない'
def load(p):
    T, Q = [], []
    for f in sorted(glob.glob(os.path.join(A[0], p + '_*.npz'))):
        if int(f[-10:-6]) > 2025: continue
        z = np.load(f); t = z['t']; q = z['b'].astype(np.int64) + z['a']; ok = np.ones(len(t), bool)
        for g, e in zip(z['days'], z['err']):
            if e > 1e8: s = int(g) * 86400000; ok &= ~((t >= s + 240 * 60000) & (t < s + 86400000 + 300 * 60000))   # 時計を合わせられなかった日
        T.append(t[ok]); Q.append(q[ok])
    t, q = np.concatenate(T), np.concatenate(Q); k = np.argsort(t, kind='stable'); print(p, 'ティックの月', len(T), '本数', len(t)); return t[k], q[k]
def table(p):
    o, c = Z[p + '_o'], Z[p + '_c']; has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; return v
def outcomes(p, w, y0):
    """(日付, 日の分け方, X)。X[長さ][向き] = 日 × 買う時刻の 1(勝ち)・0・−1(数えない)"""
    t, q = TK[p]; v = V[p]; tz, h, m, span = WIN[w]; days, gr, base = [], [], []; d = D(y0, 1, 1)
    while d <= D(2025, 12, 31):
        u = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=tz).astimezone(U); j = u.astimezone(JST).date(); g = group(w, d) if d.weekday() < 5 and (j.month, j.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)) else None
        if g: days.append(d); gr.append(g); base.append(int(u.timestamp()) * 1000)
        d += DAY
    base = np.array(base); k = np.arange(0, span + 31, 5); x = base[:, None] + k[None] * 1000; i = np.searchsorted(t, x.ravel(), 'right').reshape(x.shape) - 1; val = np.where((i >= 0) & (x - t[np.maximum(i, 0)] <= 30000), q[np.maximum(i, 0)], -1)
    if FLIP is not None: f = np.where(val >= 0, val, 0).max(1)[:, None]; val = np.where((val >= 0) & (FLIP.integers(0, 2, len(days)) == 1)[:, None], 2 * f - val, val)
    K = span // 5 + 1; mi = x[:, :K] // 60000 - T0; a, b = v[mi - 15], v[mi]; pre = np.where((a >= 0) & (b >= 0), np.sign(b - a) * (np.abs(b - a) >= 2), 0); X = {}
    for n in LEN:
        e, f = val[:, :K], val[:, n // 5:n // 5 + K]; ok = (e >= 0) & (f >= 0); mv = f - e; up, dn = mv >= 2, mv <= -2; X[n] = {'上': np.where(ok, up, -1), '下': np.where(ok, dn, -1), '同じ': np.where(ok & (pre != 0), np.where(pre > 0, up, dn), -1), '逆': np.where(ok & (pre != 0), np.where(pre > 0, dn, up), -1)}
    return np.array([d.year for d in days]), np.array(gr), X
def st(M, be):
    """列(買う時刻)ごとの 回数・勝ち・平均 − 分岐(pt)・z"""
    ok = M >= 0; n = ok.sum(0); w = (M == 1).sum(0)
    with np.errstate(all='ignore'): r = w / n; return n, w, 100 * (r - be), (r - be) / np.sqrt(r * (1 - r) / (n - 1))
V = {p: table(p) for p in PAIRS}; TK = {p: load(p) for p in PAIRS}; OUT = []
for w, (tz, h, m, span) in WIN.items():
    Y, G, X = outcomes('USDJPY', w, 2012); C = {p: outcomes(p, w, 2020) for p in PAIRS[1:]}; K = span // 5 + 1; lab = ['%02d:%02d:%02d' % ((h * 3600 + m * 60 + 5 * i) // 3600, (h * 3600 + m * 60 + 5 * i) % 3600 // 60, 5 * i % 60) for i in range(K)]
    for g in sorted(set(G)):
        for n in LEN:
            be = 1 / PAY('USDJPY', n)
            for r in DIR:
                M = X[n][r][G == g]; y = Y[G == g]; S = [st(M[s], be) for s in (y >= 0, y <= 2018, y >= 2019, y >= 2023)]; cn = cw = 0; cs = 0.
                for p in PAIRS[1:]: q = C[p][2][n][r][C[p][1] == g]; a, b = (q >= 0).sum(0), (q == 1).sum(0); cn = cn + a; cw = cw + b; cs = cs + b - a / PAY(p, n)
                with np.errstate(all='ignore'): cr = 100 * cs / cn
                for i in range(K): OUT.append([w, g, lab[i], n, r] + [x for s in S for x in (int(s[0][i]), int(s[1][i]), float(s[2][i]), float(s[3][i]))] + [int(cn[i]), int(cw[i]), float(cr[i])])
key = {tuple(o[:5]): i for i, o in enumerate(OUT)}; sec = lambda s: int(s[:2]) * 3600 + int(s[3:5]) * 60 + int(s[6:]); lb = lambda x: '%02d:%02d:%02d' % (x // 3600, x % 3600 // 60, x % 60)
def known(o): return o[0] == '東京' and o[4] == '下' and '09:54:30' <= o[2] <= '09:55:15' or o[0] == '朝' and o[4] == '下' and '08:54:30' <= o[2] <= '08:55:30' or o[0] == 'ロンドン' and o[4] == '逆' and '16:01:30' <= o[2] <= '16:03:30'
def judge(o):
    """2 = 候補、1 = 惜しい、0 = どちらでもない"""
    nb = [OUT[key[k]][7] for x in (-5, 5) for k in ((o[0], o[1], lb(sec(o[2]) + x), o[3], o[4]),) if k in key]
    base = o[5] >= 300 and all(o[i] >= 3 for i in (7, 11, 15)) and o[12] >= 2.5 and o[16] >= 2.5 and all(x >= 0 for x in nb) and o[19] >= 1 and o[23] >= 0; return 0 if not base or not o[8] >= 4 else 2 if o[8] >= 5 else 1
J = [judge(o) for o in OUT]; print('セル', len(OUT))
fmt = lambda o: '%s・%s・%s・%d 秒・%s: %d/%d = %.1f%%(分岐との差 %+.1f、z %.2f)前半 %+.1f(z %.2f)後半 %+.1f(z %.2f)2023〜25 %+.1f(%d/%d)| EURJPY・GBPJPY %d/%d %+.1f' % (*o[:5], o[6], o[5], 100 * o[6] / max(o[5], 1), o[7], o[8], o[11], o[12], o[15], o[16], o[19], o[18], o[17], o[22], o[21], o[23])
def groups(lv):
    r = []
    for o, x in zip(OUT, J):
        if x < lv or known(o): continue
        if r and r[-1][-1][:2] == o[:2] and r[-1][-1][3:5] == o[3:5] and sec(o[2]) - sec(r[-1][-1][2]) == 5: r[-1].append(o)
        else: r.append([o])
    return r
print('\n===== 新しい形の候補'); G2 = groups(2)
for g in G2: b = max(g, key=lambda o: o[8]); print('  %s〜%s(%d セル)いちばん良い所: %s' % (g[0][2], g[-1][2], len(g), fmt(b)))
print('  候補の形', len(G2), 'セル', sum(map(len, G2)))
print('\n===== 惜しい(z 4 以上 5 未満)'); [print('  ' + fmt(o)) for o, x in zip(OUT, J) if x == 1 and not known(o)]
print('\n===== 知っている形の中'); [print('  ' + ('候補の線 ○ ' if x == 2 else '惜しい ' if x == 1 else '× ') + fmt(o)) for o, x in zip(OUT, J) if known(o) and FLIP is None]
print('\n===== 窓 × 日の分け方ごとの、z の高い 5 つ(知っている形を除く)')
for w in WIN:
    for g in sorted({o[1] for o in OUT if o[0] == w}): print(' ', w, g); [print('    ' + fmt(o)) for o in sorted((o for o in OUT if o[0] == w and o[1] == g and not known(o) and o[8] == o[8] and o[5] >= 300), key=lambda o: -o[8])[:5]]
if FLIP is None:
    with open(os.path.join(A[4], 'q268_cells.csv'), 'w', encoding='utf-8', newline='') as f: wr = csv.writer(f); wr.writerow('window,group,time,length,dir,n,w,d,z,n1,w1,d1,z1,n2,w2,d2,z2,n3,w3,d3,z3,cn,cw,cd,judge'.split(',')); wr.writerows([[('%.4f' % x if isinstance(x, float) else x) for x in o] + [q] for o, q in zip(OUT, J)])

#!/usr/bin/env python3
"""Q292: いまの本番の脚と、Deriv の本口座で始める予定の 7 本を、選ぶ時に一度も使っていない 2003〜2011 年の値で数える(登録文 = ideas.csv の Q292)。発注・設定には触らない。金額は出さない(比だけ)。
脚・条件・向き・時刻・重みは、本番の 15 年の計算(q125・q126・q185・q204)と同じ。新しい側(2012 年から)でも同じプログラムを動かし、これまでの一覧(非公開の表)と 1 本ずつ同じかを先に確かめる。
値: 古い側 = HistData の 1 分足(買値だけ。2011 年の秋まで 1 pip きざみ)を q247_hist_table.py の決まりで UTC に直した表。新しい側 = q239_build_table.py の表(FXCM だけ。埋めた足は使わない)。
値の取り方 2 通り: 元 = その分から 3 分以内の最初の足の始値、6:00 の判定は 20:59 UTC からさかのぼった最初の足の始値、Deriv の脚はその分ちょうどの足だけ。直前 = その分に始まる足の始値、無ければ直前 10 分以内の最後の足の終値。21:00 UTC ちょうどの判定は、その直前の最後の値。
使い方: python3 -I -B q292_old_years.py <古い表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所> [--check 一覧.csv] [--count] [--walk 種]
 --check = 新しい側だけを数え、これまでの一覧と比べる(古い側は読まない)。--count = 古い側の本数と日数だけ(勝ちは出さない)。--walk = 古い側の 1 分ごとの動きの向きを、全部の通貨に共通のでたらめな符号で替えて、数え方の偏りを見る。"""
import sys, os, csv, io, json, math, zipfile, bisect, collections, datetime as dt
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); D = dt.date; DAY = dt.timedelta(days=1); U = dt.timezone.utc
opt = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
CHECK, COUNT, WALK = opt('--check'), '--count' in sys.argv, opt('--walk'); ARG = sys.argv[1:6]
if len(ARG) < 5 or any(a.startswith('--') for a in ARG): sys.exit(__doc__)
OLD, FD7, O2, FF, OPS = ARG; sys.path.insert(0, OPS); import to_live as L
SYN = {'AUDJPY': ('AUDUSD', 'USDJPY', 1), 'CHFJPY': ('USDJPY', 'USDCHF', -1), 'CADJPY': ('USDJPY', 'USDCAD', -1), 'EURAUD': ('EURUSD', 'AUDUSD', -1)}
RAW = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDUSD', 'EURUSD', 'GBPUSD', 'USDCHF', 'USDCAD'); dg = lambda p: 3 if p.endswith('JPY') else 5
class Prices:
    """1 分の値。how = '元' か '直前'(上の説明)"""
    def __init__(s, new, walk=None, step=False):
        s.new = new; s.o, s.k, s.b, s.w = {}, {}, {}, {}; sign = None
        for f in ((FD7, O2) if new else OLD.split(',')):
            z = np.load(f); s.t0 = int(z['t0'])
            for p in RAW:
                if p + '_o' not in z.files or p in s.o: continue
                o, c = z[p + '_o'].astype(np.int32), z[p + '_c'].astype(np.int32); has = o >= 0
                if step: o, c = o // 20 * 20, c // 20 * 20                                          # 新しい側の値を、古い側と同じ 1 pip きざみに切り捨てる
                if new: has &= z[p + '_s'] == 1; w = z[p + '_w']; h = np.arange(len(o)) % 60 == 0; s.w[p] = has & (w <= 3 * float(np.median(w[h & has])))
                elif walk is not None:                                                           # でたらめな値: 足の中の動きと、足と足の間の動きに、その分の符号(通貨に共通)を掛けて積み直す
                    if sign is None: sign = np.random.default_rng(int(walk)).choice((-1, 1), len(o))
                    i = np.flatnonzero(has); a = np.empty(2 * len(i), np.int64); a[::2], a[1::2] = o[i], c[i]; r = np.r_[a[0], np.diff(a) * np.repeat(sign[i], 2)[1:]].cumsum(); r += max(0, a.min() // 2 - r.min()); o, c = o.copy(), c.copy(); o[i], c[i] = r[::2], r[1::2]
                n = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, n, -10 ** 9)); prev = np.r_[-10 ** 9, last[:-1]]; near = n - prev <= 10; q = c[np.maximum(prev, 0)]; s.b[p] = np.where(near, q, -1).astype(np.int32); s.o[p] = np.where(has, o, -1).astype(np.int32); s.k[p] = np.where(has, o, s.b[p]).astype(np.int32)
    def get(s, T, p, i):
        if p in SYN:
            a, b, g = SYN[p]; x, y = s.get(T, a, i), s.get(T, b, i); return None if x is None or y is None else x * y if g > 0 else x / y
        v = T[p]
        if not 0 <= i < len(v) or v[i] < 0: return None
        return float(v[i]) / ((2 if s.new else 1) * (1000. if p.endswith('JPY') else 100000.))
    def ix(s, d, h, m=0): return (d.toordinal() - 719163) * 1440 + h * 60 + m - s.t0
    def at(s, p, i, how):
        if how == '直前': return s.get(s.k, p, i)
        for j in range(3):
            v = s.get(s.o, p, i + j)
            if v: return v
    def last(s, p, d, how):
        """日本の 6:00(21:00 UTC)の判定の値"""
        i = s.ix(d, 21)
        if how == '直前': return s.get(s.b, p, i)
        for j in range(1, 6):
            v = s.get(s.o, p, i - j)
            if v: return v
def sg(p, a, b):
    """a → b の向き: 上 1・同じ 0・下 −1(最小の桁に丸めて比べる。元の計算と同じ)"""
    x, y = round(a, dg(p)), round(b, dg(p)); return (y > x) - (y < x)
def spx_table():
    """S&P500 の終値(2010 年から)の前に、米国株の市場全体の値(Ken French の日次、配当込み)をつなぐ"""
    j = json.load(open(os.path.join(HERE, 'calendars', 'gspc_daily.json')))['chart']; j = j['result'][0] if isinstance(j, dict) else j[0]; S = {dt.datetime.fromtimestamp(t, U).date(): c for t, c in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if c}
    z = zipfile.ZipFile(FF); lv = 100.; F = {}
    for l in io.TextIOWrapper(z.open(z.namelist()[0]), 'latin-1'):
        a = [x.strip() for x in l.split(',')]
        if len(a) >= 5 and len(a[0]) == 8 and a[0].isdigit() and a[0] >= '20020601': lv *= 1 + (float(a[1]) + float(a[4])) / 100; F[D(int(a[0][:4]), int(a[0][4:6]), int(a[0][6:]))] = lv
    f0 = min(S); k = S[f0] / F[f0]; T = {d: v * k for d, v in F.items() if d < f0}; T.update(S); return T
SPX = spx_table(); SD = sorted(SPX)
def spx_up(d):
    i = bisect.bisect_left(SD, d); return None if i < 2 else SPX[SD[i - 1]] > SPX[SD[i - 2]]
def spx_month(d):
    i = bisect.bisect_left(SD, d); j = bisect.bisect_left(SD, D(d.year, d.month, 1)); return None if i < 1 or j < 1 or SD[i - 1] < D(d.year, d.month, 1) else SPX[SD[i - 1]] / SPX[SD[j - 1]] - 1
def nydst(d):
    a, b = (D(d.year, 3, 8), D(d.year, 11, 1)) if d.year >= 2007 else (D(d.year, 4, 1), D(d.year, 10, 25)); a += DAY * ((6 - a.weekday()) % 7); b += DAY * ((6 - b.weekday()) % 7); return a <= d < b
def driver(P, i0, i1, how):
    v = [[P.at(b, i, how) for b in RAW[:4]] for i in (i0, i1)]
    if None in v[0] or None in v[1]: return None
    u, e, g, a = [math.log(y / x) for x, y in zip(*v)]; return -(e + g + a + u) / 3 > ((e - u) + (g - u) + a) / 3
DV = (('EJ02', 'EURJPY', 17, 0, 240, 0), ('EJ04', 'EURJPY', 19, 0, 120, 0), ('UJ0430', 'USDJPY', 19, 30, 60, 0), ('UJ0445', 'USDJPY', 19, 45, 60, 0), ('UJ05', 'USDJPY', 20, 0, 60, 0), ('UJ0515', 'USDJPY', 20, 15, 60, 1), ('UJ0545', 'USDJPY', 20, 45, 60, 1))
def legs(P, d0, d1, how):
    """1 本ずつ (脚, 日〔UTC〕, 通貨, 勝ち 1・同じ 0・負け −1, 額の重み, 添え字)。重み = 本番の額の比(仲値の条件 1 つの 1 本 = 1)"""
    R = []; add = lambda g, d, p, s, w=1., x='': R.append((g, d, p, s, w, x)); d = d0; T = P.ix; at = lambda p, i: P.at(p, i, how)
    while d <= d1:
        wd = d.weekday()
        if wd < 5:
            if L.is_gotobi(d):
                s = spx_up(d); km = L.GOTOBI_MULT.get(L.gotobi_kind(d), 1.)
                for p in ('USDJPY', 'EURJPY', 'GBPJPY', 'CHFJPY', 'CADJPY'):
                    b, c, q = at(p, T(d, 0, 55)), at(p, T(d, 1, 5)), at(p, T(d, 0, 30))
                    if b and c and q and s is not None: n = int(b > q) + int(s); add('仲値' if n else '(仲値の見送り)', d, p, -sg(p, b, c), km * (1.5 if n == 2 else 1.), n)
            if wd < 4:
                b, c, q = at('AUDJPY', T(d, 17)), P.last('AUDJPY', d, how), at('AUDJPY', T(d, 13))
                if b and c and q: add('AUDJPY 2:00' if b < q else '(AUDJPY 2:00 下げていない日)', d, 'AUDJPY', sg('AUDJPY', b, c), 24000 / 23400)
                for p in RAW[:3]:
                    c = P.last(p, d, how)
                    for h in (15, 17, 20):
                        b, q = at(p, T(d, h)), at(p, T(d, h - 4))
                        if b and q and c and b < q:
                            w = 16700 / 23400
                            if p == 'USDJPY': r = driver(P, T(d, h - 4), T(d, h), how); w = 33400 / 23400 * (1. if r is None else 1.25 if r else .75)
                            add('夜の USDJPY 3 本' if p == 'USDJPY' else '夜の EURJPY・GBPJPY 6 本', d, p, sg(p, b, c), w, h)
            if wd in (1, 2, 3):
                i1 = T(d, 21) - 22 * 60; i0 = i1 - 240; b, q, c, a1, a0 = at('EURAUD', i1), at('EURAUD', i0), P.last('EURAUD', d, how), at('AUDUSD', i1), at('AUDUSD', i0)
                if b and q and c and a1 and a0 and b > q and a1 < a0: add('EURAUD 8:00', d, 'EURAUD', -sg('EURAUD', b, c), 40000 / 23400)
            if d == L.london_last_bizday(d.year, d.month):
                x = spx_month(d)
                if x is not None:
                    f = T(d, 15 if L.london_bst(d) else 16)
                    for p, u in (('EURUSD', 1), ('GBPUSD', 1), ('AUDUSD', 1), ('USDCHF', -1)):
                        b, c, e = at(p, f - 60), at(p, f), at(p, f + 60); w = (40000 if p == 'USDCHF' else 26700) / 23400
                        if b and c and x != 0 and (x > 0 or p == 'USDCHF'): add('月末の直前 4 本', d, p, sg(p, b, c) * (u if x > 0 else -u), w)
                        if c and e and x > .025: add('月末の直後 5 本', d, p, -u * sg(p, c, e), 53400 / 23400)
                    c, e = at('USDJPY', f), at('USDJPY', f + 60)
                    if c and e and x > .025: add('月末の直後 5 本', d, 'USDJPY', sg('USDJPY', c, e), 53400 / 23400)
        if wd < 4:                                                                                # Deriv の 7 本(q204。新しい側は、幅の広い回を除く)
            for g, p, h, m, du, win in DV:
                if win and nydst(d): continue
                i = T(d, h, m)
                if how == '直前': b, q, c = P.get(P.k, p, i), P.get(P.k, p, i - 240), P.get(P.b if h * 60 + m + du == 1260 else P.k, p, i + du)
                else: b, q, c = P.get(P.o, p, i), P.get(P.o, p, i - 240), P.get(P.o, p, i + du)
                if not (b and q and c) or (P.new and how == '元' and not (P.w[p][i] and P.w[p][i - 240] and P.w[p][i + du])): continue
                if round(b, 3) < round(q, 3): add('Deriv ' + g, d, p, sg(p, b, c), 1., g)
        d += DAY
    return R
LIVE = ('仲値', '夜の USDJPY 3 本', '夜の EURJPY・GBPJPY 6 本', 'AUDJPY 2:00', 'EURAUD 8:00', '月末の直前 4 本', '月末の直後 5 本'); NIGHT = LIVE[1:4]; DERIV = tuple('Deriv ' + g[0] for g in DV); OFF = ('(仲値の見送り)', '(AUDJPY 2:00 下げていない日)')
be = lambda g: .55 if g.startswith('Deriv') else 1 / 1.85 if '仲値' in g else 1 / 1.9 if g.startswith('月末') else 1 / 1.95
def rate(S, b, tie):
    """本数・勝ち・日数・勝率(%)・日でまとめた誤差(pt)・z(分岐に対して)。tie = 動きが無い時の勝ちの数え方"""
    n = len(S)
    if not n: return None
    v = [1. if r[3] > 0 else tie if r[3] == 0 else 0. for r in S]; p = sum(v) / n; y = collections.defaultdict(float)
    for r, x in zip(S, v): y[r[1]] += x - p
    se = sum(e * e for e in y.values()) ** .5 / n; return n, sum(v), len(y), 100 * p, 100 * se, (p - b) / se if se else float('nan')
fmt = lambda a: '-' if a is None else '%.1f%%(%g/%d、%d 日、誤差 %.1f、z %.2f)' % (a[3], a[1], a[0], a[2], a[4], a[5])
def split(R):
    B = collections.defaultdict(list); [B[r[0]].append(r) for r in R]; return B
def join(B, gs): return [r for g in gs for r in B[g]]
def margin(B, gs, tie):
    """余り = 勝率 − 分岐(pt)。本番の額と本数で重みづけ。誤差は日でまとめる"""
    v = [(r[1], r[4], (1. if r[3] > 0 else tie if r[3] == 0 else 0.) - be(r[0])) for r in join(B, gs)]; den = sum(w for _, w, _ in v); m = sum(w * x for _, w, x in v) / den; y = collections.defaultdict(float)
    for d, w, x in v: y[d] += w * (x - m)
    return 100 * m, 100 * sum(e * e for e in y.values()) ** .5 / den
def path(B, d0, d1, half, up, tie, gs=LIVE):
    """紙の上の累計の落ち込みが half を超えたら翌日から半分、half の半分に戻ったら元へ(本番の決まりと同じ形)。up = 仲値のほかの脚の額の倍率。返す = (1 年の利益, 最大の落ち込み, 半分の日の割合)。単位 = 仲値の 1 本ぶんの額"""
    x = collections.defaultdict(float)
    for r in join(B, gs): v = 1. if r[3] > 0 else tie if r[3] == 0 else 0.; x[r[1]] += r[4] * (1. if r[0] == '仲値' else up) * (v * (1 / be(r[0]) - 1) - (1 - v))
    c = pk = real = top = low = 0.; h = False; n = nh = 0; d = d0
    while d <= d1: v = x.get(d, 0.); real += v * (.5 if h else 1.); top = max(top, real); low = max(low, top - real); n += 1; nh += h; c += v; pk = max(pk, c); h = True if pk - c > half else False if pk - c <= half / 2 else h; d += DAY
    return real / (n / 365.25), low, nh / n
def check(R):
    C = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0])); K = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0])); NM = {'USDJPY': LIVE[1], 'AUDJPY02 下げた日': LIVE[3], 'EURAUD': LIVE[4], '月末 USDCHF': LIVE[5], '月末の直前 3': LIVE[5], '月末の直後': LIVE[6], '仲値': LIVE[0]}
    for r in R: x = C[r[0]][r[1]]; x[0] += 1; x[1] += r[3] > 0
    for r in csv.DictReader(open(CHECK, encoding='utf-8-sig')):
        if r['layer'] in '12': g = 'Deriv ' + r['group'] if r['layer'] == '2' else LIVE[2] if r['group'][:2] in ('EU', 'GB') and r['group'][2:].isdigit() else NM[r['group']]; x = K[g][D.fromisoformat(r['date'])]; x[0] += 1; x[1] += r['win'] == '1'
    for g in LIVE + DERIV: b = K[g]; hi = max(b); a = {d: v for d, v in C[g].items() if d <= hi}; bad = [d for d in set(a) | set(b) if a.get(d, [0, 0]) != b.get(d, [0, 0])]; f = lambda t: '%d 本 %d 勝' % tuple(sum(v[i] for v in t.values()) for i in (0, 1)); print('  %s: ここ %s | 一覧 %s | 本数か勝ちが違う日 %d(%d 日のうち)' % (g, f(a), f(b), len(bad), len(set(a) | set(b))))
def main():
    N0, N1 = D(2012, 1, 2), D(2026, 8, 28); O0, O1 = D(2003, 1, 2), D(2011, 12, 30); YR = range(2003, 2012)
    if CHECK: return check(legs(Prices(True), N0, D(2026, 12, 4), '元'))
    P = Prices(False, WALK); by = split(legs(P, O0, O1, '直前'))
    if COUNT:
        bo = split(legs(P, O0, O1, '元'))
        for g in LIVE + DERIV + OFF: S = by[g]; print('  %s: %d 本・%d 日(元の取り方 %d 本・%d 日)| 年 %s | 動きなし %d' % (g, len(S), len({r[1] for r in S}), len(bo[g]), len({r[1] for r in bo[g]}), ' '.join('%02d:%d' % (y % 100, sum(r[1].year == y for r in S)) for y in YR), sum(r[3] == 0 for r in S)))
        return
    if WALK: print('種 %s | ' % WALK + ' | '.join('%s %.2f %.2f %.2f' % ((nm,) + rate(join(by, gs), .5, .5)[3:]) for nm, gs in [(g, (g,)) for g in LIVE + DERIV] + [('夜の円 10 本', NIGHT), ('Deriv 7 本', DERIV)])); return
    Q = Prices(True); nb, n2, bo = split(legs(Q, N0, N1, '元')), split(legs(Q, N0, N1, '直前')), split(legs(P, O0, O1, '元')); del Q; Q = Prices(True, step=True); nc = split(legs(Q, N0, N1, '直前')); del Q
    print('脚 | 分岐 | 古い側 2003〜2011(直前の値、動きなし = 0.5) | 新しい側 2012-01〜2026-08(元の取り方、動きなし = 負け) | 読み')
    def line(nm, gs, b): a = rate(join(by, gs), b, .5); r = '○ 古い値でも当たる' if a[5] >= 2 and a[3] >= 100 * b + 1 else '× 古い値では当たらない' if a[3] <= 100 * b else '△ はっきりしない'; print('  %s | %.2f | %s | %s | %s' % (nm, 100 * b, fmt(a), fmt(rate(join(nb, gs), b, 0.)), r))
    for g in LIVE: line(g, (g,), be(g))
    line('夜の円 10 本まとめ', NIGHT, 1 / 1.95)
    for g in DERIV: line(g, (g,), .55)
    line('Deriv 7 本まとめ', DERIV, .55); print('--- 余り(勝率 − 分岐)。新しい側は、古い側と同じ取り方(直前の値・1 pip きざみに切り捨て・動きなし = 0.5)にそろえる')
    for nm, gs in (('本番の全部', LIVE), ('本番の全部(月末の直前を除く)', LIVE[:5] + LIVE[6:]), ('夜の円 10 本', NIGHT), ('Deriv 7 本', DERIV)): (mo, eo), (mn, en) = margin(by, gs, .5), margin(nc, gs, .5); print('  %s: 古い側 %+.1fpt(誤差 %.1f)、新しい側 %+.1fpt(誤差 %.1f)、下がり %.1fpt(誤差 %.1f)、残る割合 %.2f(そろえる前の新しい側 %+.1fpt)' % (nm, mo, eo, mn, en, mn - mo, (eo ** 2 + en ** 2) ** .5, mo / mn, margin(nb, gs, 0.)[0]))
    H = 5100 / 367                                                                                 # 半分にする線 ÷ 仲値の 1 本の額(どちらも、いまの大きさの時。比だけを書く)
    for nm, up in (('いまの大きさ', 1.), ('50 万円版(仲値のほかを 1.664 倍)', 1.664)):
        for kn, k in (('決まりなし', 1e18), ('半分にする決まり込み', H * up)): a, b = path(by, O0, O1, k, up, .5), path(nb, N0, N1, k, up, 0.); print('  全体(%s、%s): 1 年の利益 古い側 %.0f 本ぶん・新しい側 %.0f 本ぶん(比 %.2f)、最大の落ち込み %.0f・%.0f 本ぶん(比 %.2f)、半分の日 %.0f%%・%.0f%%' % (nm, kn, a[0], b[0], a[0] / b[0], a[1], b[1], a[1] / b[1], 100 * a[2], 100 * b[2]))
    a, b = path(by, O0, O1, 1e18, 1., .5, DERIV), path(nb, N0, N1, 1e18, 1., 0., DERIV); print('  Deriv 7 本(止める線なし、単位 = 1 本の額): 1 年の利益 古い側 %.1f・新しい側 %.1f(比 %.2f)、最大の落ち込み %.1f・%.1f' % (a[0], b[0], a[0] / b[0], a[1], b[1]))
    print('--- 並べるだけ')
    for nm, gs, half, up, ln in (('本番の全部(いまの大きさ、決まり込み)', LIVE, H, 1., None), ('本番の全部(50 万円版、決まり込み)', LIVE, H * 1.664, 1.664, None), ('Deriv 7 本(止める線なし)', DERIV, 1e18, 1., 33.2)):
        o = [(y, path(B, D(y, 1, 1), min(D(y, 12, 31), N1), half, up, t, gs)[:2]) for B, t, Y in ((by, .5, YR), (nb, 0., range(2012, 2027))) for y in Y]; print('  その年の 1/1 に始めた時の 1 年の利益 / いちばん深い落ち込み %s: %s%s' % (nm, ' '.join('%02d:%.0f/%.0f' % (y % 100, *v) for y, v in o), '' if ln is None else ' | 落ち込みが %.1f 本ぶんを超えた年 古い側 %d・新しい側 %d' % (ln, sum(v[1] > ln for y, v in o if y < 2012), sum(v[1] > ln for y, v in o if y >= 2012))))
    GR = [(g, (g,)) for g in LIVE] + [('夜の円 10 本', NIGHT), ('Deriv 7 本', DERIV)]
    for nm, gs in GR: b = be(gs[0]); print('  ほかの数え方 %s: 古い側・動きなし = 負け %s | 古い側・元の取り方 %s | 新しい側・直前の値 %s | 新しい側・取り方をそろえた値 %s' % (nm, fmt(rate(join(by, gs), b, 0.)), fmt(rate(join(bo, gs), b, .5)), fmt(rate(join(n2, gs), b, 0.)), fmt(rate(join(nc, gs), b, .5))))
    for nm, gs in GR: S = join(by, gs); print('  年ごと %s %s' % (nm, ' '.join('%02d:%s' % (y % 100, '-' if not T else '%.0f(%d)' % (rate(T, .5, .5)[3], len(T))) for y in YR for T in [[r for r in S if r[1].year == y]])))
    for a, b, n in ((D(2003, 1, 1), D(2006, 12, 31), '2003〜2006'), (D(2007, 1, 1), D(2009, 12, 31), '2007〜2009(危機の前後)'), (D(2010, 1, 1), D(2011, 12, 31), '2010〜2011')): print('  期 %s %s' % (n, ' | '.join('%s %s' % (nm, '-' if not S else '%.1f%%(%d、誤差 %.1f)' % (rate(S, .5, .5)[3], len(S), rate(S, .5, .5)[4])) for nm, gs in GR for S in [[r for r in join(by, gs) if a <= r[1] <= b]])))
    two = lambda t, g, f: print('  %s: 古い側 %s | 新しい側 %s' % (t, fmt(rate([r for r in by[g] if f(r)], be(g), .5)), fmt(rate([r for r in nb[g] if f(r)], be(g), 0.))))
    for g in (LIVE[0], LIVE[1], LIVE[2], LIVE[6]):
        for p in sorted({r[2] for r in by[g]}): two('通貨 %s %s' % (g, p), g, lambda r: r[2] == p)
    for g in LIVE[1:3]:
        for h, n in ((15, '0:00'), (17, '2:00'), (20, '5:00')): two('時刻 %s %s' % (g, n), g, lambda r: r[5] == h)
    for k in (2, 1): two('仲値 条件 %d つ' % k, '仲値', lambda r: r[5] == k)
    for g in OFF: two(g, g, lambda r: True)
    for g in LIVE[1:5]: two('夏 %s' % g, g, lambda r: nydst(r[1])); two('冬 %s' % g, g, lambda r: not nydst(r[1]))
if __name__ == '__main__': main()

#!/usr/bin/env python3
"""Q293: お試し口座で記録中の脚と、「合格(仮)」「惜しい」で残っている候補の形を、選ぶ時に使っていない 2003〜2011 年の 1 分足で数える(登録文 = ideas.csv の Q293)。発注・設定には触らない。金額は出さない。
形はどれも、前に登録した時のまま(時刻・通貨・条件・長さ・倍率を変えない)。例外は 1 つ: ロンドンの値決めの戻りは、値決めの窓が 1 分だった 2015-02-15 より前は 16:00 に始まるので、古い側は 16:00 の形(Q242 の M2)で数える。
値の取り方は fd_common.Bars(その分に始まる足の始値、無ければ直前 10 分以内の最後の終値)。日本の 6:00 の判定 = 21:00 UTC の直前の最後の値。古い側は HistData の買値だけ、新しい側は FXCM の真ん中の値(無い日は Deriv の足)。
使い方: python3 -I -B q293_old_candidates.py <古い表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所> [--new] [--base] [--count] [--walk 種]
 --new = 新しい側だけ(前の記録の数字が再現するかを見る。古い側は読まない)。--base = いまの本番だけ(Q292 と同じ数字になるか)。--count = 古い側の日数・本数だけ(勝ちは出さない)。--walk = 古い側の動きの向きをでたらめに替えて、数え方の偏りを見る。"""
import sys, os, json, math, collections, datetime as dt
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import q292_old_years as M, fd_common as F                                                      # q292 = 暦・米国株の向き・本番の脚(引数の並びは同じ)
L = M.L; D = dt.date; DAY = dt.timedelta(days=1); OLD, FD7, O2 = sys.argv[1:4]; NEW, COUNT, WALK = '--new' in sys.argv, '--count' in sys.argv, M.WALK
O0, O1, N0, N1, N9 = D(2003, 1, 2), D(2011, 12, 30), D(2012, 1, 2), D(2026, 12, 21), D(2026, 8, 28); Y3 = D(2023, 12, 22); WID = D(2015, 2, 16)
SY = {'EURGBP': ('EURUSD', 'GBPUSD', -1), 'CHFJPY': ('USDJPY', 'USDCHF', -1), 'CADJPY': ('USDJPY', 'USDCAD', -1), 'NZDJPY': ('NZDUSD', 'USDJPY', 1)}; K = lambda p: 1000. if p.endswith('JPY') else 100000.
G3 = ('USDJPY', 'EURJPY', 'GBPJPY'); P7 = G3 + ('AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); B85, B90, B95, DER = 1 / 1.85, 1 / 1.9, 1 / 1.95, .55
class Tab:
    """値は「中値(古い側は買値)× 2 × 桁」の整数。1 pip = 20、0.1 pip = 2"""
    def __init__(s, new, walk=None): s.new, s.walk, s.B = new, walk, {}; s.files = [FD7, O2] if new else OLD.split(','); s.has = {f: set(np.load(f).files) for f in s.files}; s.t0 = int(np.load(s.files[0])['t0'])
    def bar(s, p):
        if p not in s.B:
            f = [f for f in s.files if p + '_o' in s.has[f]]; b = s.B[p] = F.Bars(f[0], p, None if s.walk is None else np.random.default_rng([s.walk, *p.encode()])) if f else None
            if b is not None: b.v = b.v.astype(np.int32); b.b = b.b.astype(np.int32); b.has = None
        return s.B[p]
    def v(s, p, i, k='at'):
        b = s.bar(p) if p in P7 + ('NZDUSD', 'GBPUSD', 'USDCHF', 'USDCAD') and not (p == 'NZDJPY' and not s.new) else None
        if b is None:
            a, c, g = SY[p]; x, y = s.v(a, i, k), s.v(c, i, k)
            if x is None or y is None: return None
            x, y = x / 2 / K(a), y / 2 / K(c); return 2 * round((x * y if g > 0 else x / y) * K(p))
        q = getattr(b, k)(i); return None if q < 0 else q * (1 if s.new else 2)
    def wide(s, p, *ii): b = s.bar(p); return s.new and any(bool(b.wide[i]) for i in ii)
    def jst(s, d, h, m=0): return (d.toordinal() - 719163) * 1440 + h * 60 + m - 540 - s.t0
    def loc(s, d, h, m, tz): return int(dt.datetime(d.year, d.month, d.day, h, m, tzinfo=tz).timestamp()) // 60 - s.t0
def mv(a, b): return 1 if b - a >= 2 else -1 if b - a <= -2 else 0
def days(a, b):
    while a <= b:
        if a.weekday() < 5: yield a
        a += DAY
XM = lambda q: (q.month, q.day) in ((12, 24), (12, 25), (12, 31), (1, 1)); ny = lambda d: bool(dt.datetime(d.year, d.month, d.day, 12, tzinfo=F.NYC).dst())
US = ((2003, 1, 1, 1.25), (2003, 6, 25, 1.), (2004, 6, 30, 1.25), (2004, 8, 10, 1.5), (2004, 9, 21, 1.75), (2004, 11, 10, 2.), (2004, 12, 14, 2.25), (2005, 2, 2, 2.5), (2005, 3, 22, 2.75), (2005, 5, 3, 3.), (2005, 6, 30, 3.25), (2005, 8, 9, 3.5), (2005, 9, 20, 3.75), (2005, 11, 1, 4.), (2005, 12, 13, 4.25), (2006, 1, 31, 4.5), (2006, 3, 28, 4.75), (2006, 5, 10, 5.), (2006, 6, 29, 5.25), (2007, 9, 18, 4.75), (2007, 10, 31, 4.5), (2007, 12, 11, 4.25), (2008, 1, 22, 3.5), (2008, 1, 30, 3.), (2008, 3, 18, 2.25), (2008, 4, 30, 2.), (2008, 10, 8, 1.5), (2008, 10, 29, 1.), (2008, 12, 16, .25))   # FRED の DFEDTAR・DFEDTARU
EU = ((2003, 1, 1, 2.75), (2003, 3, 7, 2.5), (2003, 6, 6, 2.), (2005, 12, 6, 2.25), (2006, 3, 8, 2.5), (2006, 6, 15, 2.75), (2006, 8, 9, 3.), (2006, 10, 11, 3.25), (2006, 12, 13, 3.5), (2007, 3, 14, 3.75), (2007, 6, 13, 4.), (2008, 7, 9, 4.25), (2008, 10, 8, 3.75), (2008, 11, 12, 3.25), (2008, 12, 10, 2.5), (2009, 1, 21, 2.), (2009, 3, 11, 1.5), (2009, 4, 8, 1.25), (2009, 5, 13, 1.), (2011, 4, 13, 1.25), (2011, 7, 13, 1.5), (2011, 11, 9, 1.25), (2011, 12, 14, 1.))   # FRED の ECBDFR と ECBMLFR の真ん中 = 主要オペの金利(2008 年まで、短期の金利はここに沿っていた)
GB = ((2003, 1, 1, 4.), (2003, 2, 1, 3.75), (2003, 7, 1, 3.5), (2003, 11, 1, 3.75), (2004, 2, 1, 4.), (2004, 5, 1, 4.25), (2004, 6, 1, 4.5), (2004, 8, 1, 4.75), (2005, 8, 1, 4.5), (2006, 8, 1, 4.75), (2006, 11, 1, 5.), (2007, 1, 1, 5.25), (2007, 5, 1, 5.5), (2007, 7, 1, 5.75), (2007, 12, 1, 5.5), (2008, 2, 1, 5.25), (2008, 4, 1, 5.), (2008, 10, 1, 4.5), (2008, 11, 1, 3.), (2008, 12, 1, 2.), (2009, 1, 1, 1.5), (2009, 2, 1, 1.), (2009, 3, 1, .5))   # FRED の BOERUKM(月ごと)
JP = ((2003, 1, 1, 0.), (2006, 7, 14, .25), (2007, 2, 21, .5), (2008, 10, 31, .3), (2008, 12, 19, .1))                                                            # 日銀の誘導目標(動いた月は FRED の INTDSRJPM193N と一致)
AU = ((2003, 1, 1, 3.),)                                                                         # 2003〜2011 年は 3.0% より下がらない(FRED の IR3TIB01AUM156N の最低は 3.1%)ので、いつも 2pt 以上
RATE = {'USD': US, 'EUR': EU, 'GBP': GB, 'JPY': JP, 'AUD': AU}; PR = json.load(open(os.path.join(HERE, 'calendars', 'policy_rates.json')))
def pol(c, d, new):
    r = None
    for x in (PR[c] if new else RATE[c]):
        if (D.fromisoformat(x[0]) if new else D(*x[:3])) <= d: r = x[1] if new else x[3]
    return r
def wideg(c, d, new):
    r, j = pol(c, d, new), pol('JPY', d, new); return r is not None and j is not None and r - j >= 1.9999
def london(T, d0, d1, h, m, hold):
    """ロンドン h:m に、15:45 からの動きの逆。大きさ = |対数の差| ÷ 同じ通貨の直前 250 回の中央値(100 回以上)。返す = [(日, 通貨, 結果, 分岐, 買う向き, 大きさの倍率, 月末か)]"""
    R = []
    for p in P7:
        H = []
        for d in days(d0, d1):
            t = T.loc(d, h, m, F.LDN); q = dt.datetime.fromtimestamp((t + T.t0) * 60, F.JST).date()
            if XM(q): continue
            a, b = T.v(p, t - 15 - m), T.v(p, t)
            if a is None or b is None or not a: continue
            z = abs(math.log(b / a)); k = None if len(H) < 100 else z / max(float(np.median(H[-250:])), 1e-12); H.append(z); g = mv(a, b); x = T.v(p, t + hold)
            if g and x is not None and k is not None and not T.wide(p, t, t + hold): R.append((d, p, -g * mv(b, x), 1 / 1.95 if hold == 1 and p == 'USDJPY' else B90, -g, k, d == L.london_last_bizday(d.year, d.month)))
    return R
def cells(T, d0, d1):
    """形の番号 → [(日, 通貨, 結果 1/0/−1, 分岐, 買う向き)]。「並」= 並べるだけ、「比 NN」= NN 番の形を、わけの無い別の時刻・曜日で数えたもの"""
    C = collections.defaultdict(list); v = T.v
    def add(c, d, p, sel, a, b, be): C[c].append((d, p, sel * mv(a, b), be, sel))                # sel: 1 = 上(HIGH)、−1 = 下(LOW)
    for d in days(d0, d1):
        t = T.jst(d, 9, 55); up = M.spx_up(d); wd = d.weekday()
        if L.is_gotobi(d):
            for p in G3 + ('AUDJPY',):
                a, b = v(p, t - 25), v(p, t); q = None if a is None or b is None or up is None else (b - a >= 1) + up
                for nm, h, e in (('01 仲値の直後・下・1 分', 1, B95 if p == 'USDJPY' else B90), ('02 仲値の直後・下・3 分', 3, B90), ('03 仲値の直後・下・5 分', 5, B90), ('19 Deriv 仲値・下・16 分', 16, DER)):
                    x = v(p, t + h)
                    if q is None or x is None: continue
                    if q: add(nm if p in G3 else '並 AUDJPY ' + nm[3:], d, p, -1, b, x, e)
                    if p in G3: add('並 条件なしの全部のゴトー日 ' + nm[3:], d, p, -1, b, x, e)
                if p == 'AUDJPY':
                    x = v(p, t + 10)
                    if b is not None and x is not None:
                        add('06 仲値・AUDJPY の下・10 分', d, p, -1, b, x, B85)
                        if q: add('並 06 を本番と同じ条件の日だけ', d, p, -1, b, x, B85)
                else:
                    a, b, c, e = v(p, t - 6), v(p, t - 1), v(p, t - 15), v(p, t)
                    if a is not None and b is not None: add('04 仲値の直前・上・5 分(9:49)', d, p, 1, a, b, B90)
                    if c is not None and e is not None: add('05 仲値の直前・上・15 分(9:40)', d, p, 1, c, e, B85)
        elif not XM(d):
            for nm, hh in (('07 ゴトー日でない日・9:40 から上げ・下・5 分', (9,)), ('比 07', (10, 11, 13, 14))):
                for h in hh:
                    t1 = T.jst(d, h, 55)
                    for p in G3 + ('AUDJPY',):
                        a, b, x = v(p, t1 - 15), v(p, t1), v(p, t1 + 5)
                        if None not in (a, b, x) and mv(a, b) > 0 and not T.wide(p, t1, t1 + 5): add(nm, d, p, -1, b, x, B90)
        u = T.jst(d, 9)                                                                           # d = UTC の日付の 0:00
        if wd < 4:
            for nm, p, h in (('11 NZDJPY 2:00・上', 'NZDJPY', 17), ('12 USDCHF 5:00・上', 'USDCHF', 20)):
                a, b, x = v(p, u + h * 60 - 240), v(p, u + h * 60), v(p, u + 1260, 'before')
                if None not in (a, b, x) and mv(a, b) < 0: add(nm, d, p, 1, b, x, B95)
        if wd == 0:
            if not L.is_jp_holiday(d):
                for p in G3:
                    b, x = v(p, u + 420), v(p, u + 1260, 'before')
                    if None not in (b, x): add('13 月曜 16:00・EURJPY の上' if p == 'EURJPY' else '並 月曜 16:00・%s の上' % p, d, p, 1, b, x, B95)
            b, x = v('AUDUSD', u + 60), v('AUDUSD', u + 120)
            if None not in (b, x): add('14 月曜 10:00・AUDUSD の上・1 時間', d, 'AUDUSD', 1, b, x, B90)
        if wd in (0, 1, 2, 4) and d.month in (1, 4, 5, 7, 8, 9, 10, 11):
            b, x = v('EURGBP', u + 840), v('EURGBP', u + 1260, 'before')
            if None not in (b, x): add('15 EURGBP 23:00・下', d, 'EURGBP', -1, b, x, B95)
        if ny(d - DAY):                                                                           # d = 日本の日付。前の晩がニューヨークの夏時間
            if wd in (1, 2, 3, 4):
                for nm, hh in (('16 夏の 8:00・AUDUSD の戻り・15 分', (8,)), ('比 16', (10, 11, 13, 14))):
                    for h in hh:
                        t8 = T.jst(d, h); a, b, x = v('AUDUSD', t8 - 5), v('AUDUSD', t8), v('AUDUSD', t8 + 15)
                        if None not in (a, b, x) and mv(a, b) < 0 and not T.wide('AUDUSD', t8 - 5, t8, t8 + 15): add(nm, d, 'AUDUSD', 1, b, x, B85)
            if wd == 2:
                t7 = T.jst(d, 7)
                for p in G3 + ('AUDJPY', 'CHFJPY', 'CADJPY'):
                    a, b, x = v(p, t7 - 60, 'before'), v(p, t7), v(p, t7 + 1380, 'before')
                    if None not in (a, b, x): add('17 夏の水曜 7:00・下げた日の円クロスの上' if mv(a, b) < 0 else '並 夏の水曜 7:00・下げていない日', d, p, 1, b, x, B95)
        if wd in (1, 2, 3, 4) and d.month in (11, 12, 1, 2, 3):                                     # d = 日本の日付。金利差は前の日(ニューヨークの日付)
            t8 = T.jst(d, 8)
            for p, c in (('USDJPY', 'USD'), ('GBPJPY', 'GBP'), ('EURJPY', 'EUR')):
                if not wideg(c, d - DAY, T.new): continue
                b, x = v(p, t8), v(p, t8 + 15)
                if None not in (b, x) and not T.wide(p, t8, t8 + 15): add('18 冬の木曜 8:00・下・15 分(金利差 2pt 以上)' if wd == 3 else '比 18', d, p, -1, b, x, B85)
        if wd in (0, 1, 2, 3):                                                                     # d = ニューヨークの日付
            e0, e1 = T.loc(d, 15, 50, F.NYC), T.loc(d, 19, 50, F.NYC)
            for p, c in (('USDJPY', 'USD'), ('GBPJPY', 'GBP'), ('EURJPY', 'EUR'), ('AUDJPY', 'AUD')):
                if not wideg(c, d, T.new): continue
                b, x = v(p, e0), v(p, e1)
                if None not in (b, x): add('20 水曜の日替わり・下・4 時間(金利差 2pt 以上)' if wd == 2 else '比 20', d, p, -1, b, x, .56)
    def lon(h, m, hold, a=d0, b=d1): return london(T, a, b, h, m, hold)
    for h in (5, 1):
        S = [r for r in lon(16, 0, h) if not T.new or r[0] < WID] + ([r for r in lon(16, 2, h) if r[0] >= WID] if T.new else [])
        for tag, R in (('', S), ('比 ', [r for hh in (10, 11, 12, 14) for r in lon(hh, 0, h)])):
            for r in R:
                d, k, me = r[0], r[5], r[6]; r = r[:5]
                if h == 5 and k >= 1: C[tag + '08' + ('' if tag else ' ロンドンの戻り・大きい半分・5 分')].append(r)
                if h == 5 and k >= 1 and me: C[tag + '09' + ('' if tag else ' ロンドンの戻り・月末・大きい半分・5 分')].append(r)
                if h == 1 and k >= 3 and not me: C[tag + '10' + ('' if tag else ' ロンドンの戻り・3 倍以上・月末でない・1 分')].append(r)
                if h == 1 and k >= 1 and me and not tag: C['並 ロンドンの戻り・月末・大きい半分・1 分'].append(r)
                if h == 1 and k >= 1 and not me and not tag: C['並 ロンドンの戻り・大きい半分・月末でない・1 分'].append(r)
    if not T.new:
        for r in lon(16, 1, 5):
            if r[5] >= 1: C['並 ロンドン 16:01 に買う・大きい半分・5 分'].append(r[:5])
    return C
def stat(S, tie):
    """本数・勝ち・日数・勝率・余り(勝ち − 分岐の平均、pt)・日でまとめた誤差・z"""
    n = len(S)
    if not n: return dict(n=0, w=0, d=0, p=float('nan'), m=float('nan'), se=float('nan'), z=float('nan'))
    w = [1. if r[2] > 0 else tie if r[2] == 0 else 0. for r in S]; x = [a - r[3] for a, r in zip(w, S)]; m = sum(x) / n; y = collections.defaultdict(float)
    for a, r in zip(x, S): y[r[0]] += a - m
    se = sum(e * e for e in y.values()) ** .5 / n; return dict(n=n, w=sum(w), d=len(y), p=100 * sum(w) / n, m=100 * m, se=100 * se, z=m / se if se else float('nan'))
f1 = lambda a: '%.1f%%(%g/%d、%d 日)余り %+.1fpt z %.2f' % (a['p'], a['w'], a['n'], a['d'], a['m'], a['z']) if a['n'] else '-'
def live(new, walk=None):
    P = M.Prices(new, walk); R = M.legs(P, N0 if new else O0, N9 if new else O1, '元' if new else '直前'); x = collections.defaultdict(float); tie = 0. if new else .5
    for r in R:
        if r[0] in M.LIVE: v = 1. if r[3] > 0 else tie if r[3] == 0 else 0.; x[r[1]] += r[4] * (v * (1 / M.be(r[0]) - 1) - (1 - v))
    return x
def extra(S, tie, w):
    """1 日に w 本ぶんの額を、その日の本数で等分して置いた時の日の損益"""
    y = collections.defaultdict(list); [y[r[0]].append((1. if r[2] > 0 else tie if r[2] == 0 else 0., r[3])) for r in S]; return {d: w * sum(v * (1 / b - 1) - (1 - v) for v, b in q) / len(q) for d, q in y.items()}
def path(x, d0, d1, half=163200 / 11744):
    c = pk = real = top = low = 0.; h = False; n = 0; d = d0
    while d <= d1: v = x.get(d, 0.); real += v * (.5 if h else 1.); top = max(top, real); low = max(low, top - real); n += 1; c += v; pk = max(pk, c); h = True if pk - c > half else False if pk - c <= half / 2 else h; d += DAY
    return real / (n / 365.25), low
def verdict(a, mo, c, q):
    """a = 古い側(動きなし 0.5)、mo = 古い側の動いた回だけ、c = 新しい側の直近 3 年、q = 古い側の「比」(無ければ None)"""
    far = lambda x: q is None or x['p'] - q['p'] >= 3; ok = lambda x: x['m'] >= 3 and x['z'] >= 2.5 and far(x)
    if ok(a) and c['m'] >= 0: return '合格(仮)'
    if ok(mo) and c['m'] >= 0: return '値が粗くて決められない'
    return '惜しい' if a['m'] >= 1.5 and a['z'] >= 1.5 else '不合格'
def main():
    if WALK: C = cells(Tab(False, int(WALK)), O0, O1); print('種 %s | ' % WALK + ' | '.join('%s %.2f %.2f %.2f' % (k, a['p'], a['se'], (a['p'] - 50) / a['se']) for k in sorted(C) for a in [stat(C[k], .5)])); return
    if '--base' in sys.argv:
        for nm, new, a, b in (('古い側', False, O0, O1), ('新しい側', True, N0, N9)): print(nm, '1 年 %.1f・最大の落ち込み %.1f' % path(live(new), a, b))
        return
    if COUNT:
        C = cells(Tab(False), O0, O1)
        for k in sorted(C): S = C[k]; print('  %s: %d 本・%d 日 | 年 %s | 動きなし %.1f%%' % (k, len(S), len({r[0] for r in S}), ' '.join('%02d:%d' % (y % 100, sum(r[0].year == y for r in S)) for y in range(2003, 2012)), 100 * sum(r[2] == 0 for r in S) / len(S)))
        return
    N = cells(Tab(True), N0, N1)
    if NEW:
        for k in sorted(N): S = N[k]; print('  %s: 2012〜2026-12-21 %s | 〜2019 %s | 2020〜 %s | 直近 3 年 %s' % (k, f1(stat(S, 0.)), *(f1(stat([r for r in S if f(r[0])], 0.)) for f in (lambda d: d.year < 2020, lambda d: d.year >= 2020, lambda d: d >= Y3))))
        for k in sorted(N):
            if k[:2] in ('08', '09', '10') or k[0] == '並' and 'ロンドン' in k: print('  照らし合わせ %s: 2015-02-16〜 %s' % (k, f1(stat([r for r in N[k] if r[0] >= WID], 0.))))
        return
    C = cells(Tab(False), O0, O1); print('形 | 古い側 2003〜2011(動きなし = 0.5) | 古い側・動いた回だけ | 古い側の「比」 | 新しい側 2012〜2026(動きなし = 負け) | 新しい側の直近 3 年 | 判定')
    for k in sorted(C):
        a, mo, b, c = stat(C[k], .5), stat([r for r in C[k] if r[2]], 0.), stat(N[k], 0.), stat([r for r in N[k] if r[0] >= Y3], 0.); q = stat(C['比 ' + k[:2]], .5) if k[0].isdigit() and '比 ' + k[:2] in C else None
        print('  %s | %s | %.1f%% 余り %+.1f z %.2f | %s | %s | %s | %s' % (k, f1(a), mo['p'], mo['m'], mo['z'], '%.1f%%' % q['p'] if q else '-', f1(b), f1(c), verdict(a, mo, c, q) if k[0].isdigit() else '-'))
    print('--- 並べるだけ(古い側。動きなし = 0.5)')
    for k in sorted(C):
        S = C[k]; g = lambda T: '%.1f(%d)' % (stat(T, .5)['p'], len(T)); print('  %s: 期 %s | 買う向き %s | 通貨 %s | 年 %s' % (k, ' '.join('%d〜%d %s' % (y0, y1, g(T)) for y0, y1 in ((2003, 2006), (2007, 2009), (2010, 2011)) for T in [[r for r in S if y0 <= r[0].year <= y1]] if T), ' '.join('%s %s' % (n, g(T)) for n, e in (('上', 1), ('下', -1)) for T in [[r for r in S if r[4] == e]] if T), ' '.join('%s %s' % (p, g(T)) for p in sorted({r[1] for r in S}) for T in [[r for r in S if r[1] == p]]), ' '.join('%02d:%.0f' % (y % 100, stat(T, .5)['p']) for y in range(2003, 2012) for T in [[r for r in S if r[0].year == y]] if T)))
    lo, ln = live(False), live(True); bo, bn = path(lo, O0, O1), path(ln, N0, N9)
    print('--- 本番の全部に足した時(1 日に、仲値の 1 本の半分の額。両建ての回は除いていない。いまの大きさ、半分にする決まり込み。単位 = 仲値の 1 本の額)。いまのまま: 古い側 1 年 %.0f・落ち込み %.0f(比 %.2f)、新しい側 %.0f・%.0f(比 %.2f)' % (*bo, bo[0] / bo[1], *bn, bn[0] / bn[1]))
    for k in sorted(C):
        if k[0] == '比': continue
        o = []
        for x, S, tie, a, b, q in ((lo, C[k], .5, O0, O1, bo), (ln, [r for r in N[k] if r[0] <= N9], 0., N0, N9, bn)):
            y = dict(x); e = extra(S, tie, .5)
            for d, w in e.items(): y[d] = y.get(d, 0.) + w
            r = path(y, a, b); o.append('1 年 %+.1f・落ち込み %+.1f・落ち込みあたり ×%.2f' % (r[0] - q[0], r[1] - q[1], (r[0] / r[1]) / (q[0] / q[1])))
        print('  %s: 古い側 %s | 新しい側 %s' % (k, *o))
if __name__ == '__main__': main()

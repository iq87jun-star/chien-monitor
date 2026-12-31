#!/usr/bin/env python3
"""Q286: 月末のロンドン 15:00 → 16:00 に、ポンド円・フラン円を、S&P500 と日経平均の月のはじめからの向きがそろった月だけ、その向きに買う(1 時間の商品、1.90 倍)。登録 = ideas.csv の Q286。計算は 1 回。

使い方: python3 -I -B q286_month_end_yen.py <7 通貨の npz> <USDCHF・GBPUSD のある npz> <CADJPY のある npz> <2003〜2011 年の npz> <FRED の NIKKEI225 の csv> <French の日次ファクターの zip> [--count] [--walk 種]
  --count = 日数だけ(勝ち負けは数えない)。--walk = 値の向きをでたらめに置き換えた試し運転
古い日足(置き場所はリポジトリの外): 日経平均 = https://fred.stlouisfed.org/graph/fredgraph.csv?id=NIKKEI225&cosd=2002-11-01&coed=2012-02-28 。米国株 = Ken French の日次ファクター(F-F_Research_Data_Factors_daily_CSV.zip)の Mkt-RF + RF を掛け合わせた市場全体の値
"""
import sys, os, json, csv, io, bisect, zipfile, collections, datetime as dt
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fd_common import *
A = [x for x in sys.argv[1:] if not x.startswith('--')]; COUNT = '--count' in sys.argv; WALK = np.random.default_rng(int(sys.argv[sys.argv.index('--walk') + 1])) if '--walk' in sys.argv else None
if WALK is not None: A.remove(sys.argv[sys.argv.index('--walk') + 1])
F7, F9, F10, HD, NK, FF = A; BE = 1 / 1.90; CAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'calendars', '')
g = json.load(open(CAL + 'gspc_daily.json'))['chart']['result'][0]; SPX = {dt.datetime.fromtimestamp(t, NYC).date(): c for t, c in zip(g['timestamp'], g['indicators']['quote'][0]['close']) if c is not None}
NKY = {D.fromisoformat(a): c for a, _, c in json.load(open(CAL + 'n225_daily.json')) if c is not None}
for r in csv.reader(open(NK)):
    if r[0][:2] == '20' and r[1]: NKY.setdefault(D.fromisoformat(r[0]), float(r[1]))
z = zipfile.ZipFile(FF); MKT = {}; x = 100.0
for l in io.TextIOWrapper(z.open(z.namelist()[0]), 'latin1'):
    p = [a.strip() for a in l.split(',')]
    if len(p) == 5 and len(p[0]) == 8 and p[0].isdigit() and p[0] >= '20020101': x *= 1 + (float(p[1]) + float(p[4])) / 100; MKT[D(int(p[0][:4]), int(p[0][4:6]), int(p[0][6:]))] = x
def mtd(S, day, same=False):
    """月のはじめからの騰落 = day より前(same なら day を含む)の、同じ月の最後の引け ÷ 前の月の最後の引け − 1"""
    ks = KEY[id(S)]; i = (bisect.bisect_right if same else bisect.bisect_left)(ks, day) - 1; j = bisect.bisect_left(ks, day.replace(day=1)) - 1; return S[ks[i]] / S[ks[j]] - 1 if i > j >= 0 and (day - ks[i]).days <= 7 else None
KEY = {id(S): sorted(S) for S in (SPX, NKY, MKT)}; us = lambda d, same=False: mtd(SPX if d >= D(2010, 2, 1) else MKT, d, same)
def lastday(y, m):
    d = D(y + m // 12, m % 12 + 1, 1) - DAY
    while d.weekday() > 4: d -= DAY
    return d
ME = [lastday(y, m) for y in range(2003, 2027) for m in range(1, 12)]; ME = [d for d in ME if d not in (D(2013, 3, 29), D(2018, 3, 30), D(2024, 3, 29))]
class Cross:
    """CHFJPY = USDJPY ÷ USDCHF(足の値どうし)"""
    def __init__(s, a, b): s.a, s.b_, s.tick, s.t0, s.n = a, b, a.tick, a.t0, a.n; s.wide = a.wide | b.wide; s.ix = a.ix
    def at(s, i): x, y = s.a.at(i), s.b_.at(i); return x / y * s.b_K if x > 0 and y > 0 else -1
NEW, OLD = {}, {}
for p in ('GBPJPY', 'USDJPY', 'EURJPY', 'AUDJPY'): NEW[p] = Bars(F7, p, WALK)
for p in ('USDCHF', 'GBPUSD'): NEW[p] = Bars(F9, p, WALK)
NEW['CADJPY'] = Bars(F10, 'CADJPY', WALK)
for p in ('GBPJPY', 'USDJPY', 'USDCHF'): OLD[p] = Bars(HD, p, WALK)
for T in (NEW, OLD): c = Cross(T['USDJPY'], T['USDCHF']); c.b_K = 200000 if T is NEW else 100000; T['CHFJPY'] = c      # 円の整数(1 pip = 20 か 10)にそろえる
def go(p, d, sg, late=0, h0=15, h1=16, narrow=False):
    """d のロンドン h0:00 + late 分に sg の向きへ買い、h1:00 に判定。1 / 0 / None(値が無い)。narrow = 値幅が毎正時の中央値の 3 倍を超える分を外す(並べるだけ)"""
    T = NEW if d >= D(2012, 1, 1) else OLD
    if p not in T: return None
    b = T[p]; i, j = b.ix(d, h0, 0, LDN) + late, b.ix(d, h1, 0, LDN); x, y = b.at(i), b.at(j)
    return None if x <= 0 or y <= 0 or (narrow and (b.wide[i] or b.wide[j])) else int(sg * (y - x) >= b.tick - 1e-9)
def clash(d, sg):
    """冬の夜 0:00(日本)に、夜の GBPJPY の上の脚(火〜金、直前 4 時間に下げた時)と逆向きになるか"""
    t = dt.datetime(d.year, d.month, d.day, 15, tzinfo=LDN).astimezone(JST)
    if sg > 0 or t.hour != 0 or not 1 <= t.weekday() <= 4: return False
    b = (NEW if d >= D(2012, 1, 1) else OLD)['GBPJPY']; i = b.ix(d, 15, 0, LDN); x, y = b.at(i - 240), b.at(i); return x > 0 and y > 0 and y < x
def sign(d, same=False): a, b = us(d), mtd(NKY, d, same); return None if a is None or b is None else (1 if a > 0 and b > 0 else -1 if a < 0 and b < 0 else 0)
def leg(ds, late=0, pairs=('GBPJPY', 'CHFJPY'), sg=None, solo=True, narrow=False):
    """[(日, 勝ち)]。sg = 日 → 向き(省けば登録の向き)"""
    o = []
    for d in ds:
        s = (sg or sign)(d)
        if not s: continue
        for p in pairs:
            if p == 'GBPJPY' and solo and clash(d, s): continue
            w = go(p, d, s, late, narrow=narrow)
            if w is not None: o.append((d, w))
    return o
f = lambda S: '%d 日・%d 回' % (len({x[0] for x in S}), len(S)) if COUNT else '%.1f%%(%d/%d、%d 日、誤差 %.1f、z %.2f)' % tuple(daily(S, BE)[k] for k in ('p', 'w', 'n', 'd', 'se', 'z'))
M = leg(ME); none = [d for d in ME if sign(d) is None]; print('月末の日', len(ME), '| 向きが読めない日', none, '| 上', sum(sign(d) == 1 for d in ME), '下', sum(sign(d) == -1 for d in ME), '見送り', sum(sign(d) == 0 for d in ME), '| 夜の脚と逆で GBPJPY を外す日', sum(clash(d, sign(d) or 1) for d in ME))
P = {'全部': lambda d: True, '2003〜2011': lambda d: d.year < 2012, '2012-01〜2016-11': lambda d: D(2012, 1, 1) <= d < D(2016, 12, 1), '2016-12〜2020': lambda d: D(2016, 12, 1) <= d < D(2021, 1, 1), '2021〜': lambda d: d >= D(2021, 1, 1), '下の月': lambda d: sign(d) == -1, '上の月': lambda d: sign(d) == 1}
for k, q in P.items(): print('  %-18s' % k, f([x for x in M if q(x[0])]))
if not COUNT:
    R = {k: daily([x for x in M if q(x[0])], BE) for k, q in P.items()}; L = 100 * BE; c = [('(a) z 2.5 以上', R['全部']['z'] >= 2.5), ('(b) 2012-01〜2016-11 が 55.63% 以上', R['2012-01〜2016-11']['p'] >= L + 3), ('(c) 2003〜2011 が 55.63% 以上', R['2003〜2011']['p'] >= L + 3), ('(d) 2021〜 が分岐以上', R['2021〜']['p'] >= L), ('(e) 下の月が 55.63% 以上', R['下の月']['p'] >= L + 3)]
    bad = [k for k, v in c if not v]; print('判定:', '合格(仮)' if not bad else '惜しい' if R['全部']['z'] >= 2 and len(bad) == 1 else '不合格', '| 落ちた条件', bad)
print('--- 並べるだけ')
for p in ('GBPJPY', 'CHFJPY', 'USDJPY', 'EURJPY', 'AUDJPY', 'CADJPY', 'GBPUSD', 'USDCHF'): print('  通貨 %-7s' % p, f(leg(ME, pairs=(p,), sg=(lambda d: -(sign(d) or 0)) if p == 'USDCHF' else None)), '| 上の月', f([x for x in leg(ME, pairs=(p,), sg=(lambda d: -(sign(d) or 0)) if p == 'USDCHF' else None) if sign(x[0]) == 1]), '| 下の月', f([x for x in leg(ME, pairs=(p,), sg=(lambda d: -(sign(d) or 0)) if p == 'USDCHF' else None) if sign(x[0]) == -1]))
sg1 = lambda v: 0 if not v else 1 if v > 0 else -1
print('  日経は当日の引けまで', f(leg(ME, sg=lambda d: sign(d, True)))); print('  米国株だけ', f(leg(ME, sg=lambda d: sg1(us(d))))); print('  日経だけ', f(leg(ME, sg=lambda d: sg1(mtd(NKY, d)))))
print('  向きが食い違う月(米国株の向き)', f(leg(ME, sg=lambda d: sg1(us(d)) if sign(d) == 0 else 0))); print('  日経の動き 3.5% 以上', f(leg(ME, sg=lambda d: sign(d) if abs(mtd(NKY, d) or 0) >= .035 else 0)), '| 3.5% 未満', f(leg(ME, sg=lambda d: sign(d) if abs(mtd(NKY, d) or 0) < .035 else 0)))
print('  値幅の広い分(指標の発表など)を外した時', f(leg(ME, narrow=True)))
for n in (1, 2, 5, 10): print('  %d 分遅れて買う' % n, f(leg(ME, n)))
for k in (1, 2, 3, 4):
    S = []
    for d in ME:
        e = d
        for _ in range(k):
            e -= DAY
            while e.weekday() > 4: e -= DAY
        S.append(e)
    print('  にせの日: %d 営業日前' % k, f(leg(S)))
ORD = [d for d in weekdays(D(2003, 1, 2), D(2026, 11, 30)) if d.month < 12 and d not in ME and d.day <= 22 and d.day >= 5]; print('  月末でない日(5〜22 日)', f(leg(ORD)))
print('  年ごと', ' '.join('%d:%s' % (y, (lambda S: '%d 日' % len({x[0] for x in S}) if COUNT else '%.0f(%d)' % (daily(S, BE)['p'], daily(S, BE)['d']))([x for x in M if x[0].year == y])) for y in range(2003, 2027)))

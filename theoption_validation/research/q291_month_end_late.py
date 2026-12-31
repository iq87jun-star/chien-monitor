#!/usr/bin/env python3
"""Q291: 本番の月末の「直前」の脚(ロンドン 15:00 に買い、16:00 に判定)を、同じ 1 時間の商品・同じ向き・同じ判定のまま、15:50 に買うと勝率が上がるか。登録 = ideas.csv の Q291。計算は 1 回。

使い方: python3 -I -B q291_month_end_late.py <EURUSD・AUDUSD のある npz> <GBPUSD・USDCHF のある npz> <2003〜2011 年の 4 通貨の npz(q247_hist_table.py)> <French の日次ファクターの zip> [--count] [--walk 種]
  --count = 日数と本数だけ(勝ち負けは数えない)。--walk = 値の向きをでたらめに置き換えた試し運転
米国株の向き: 2010-02 から S&P500、2010-01 までは Ken French の日次の市場全体(Mkt-RF + RF)。Q286 と同じ
"""
import sys, os, json, io, bisect, zipfile, datetime as dt
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fd_common import *
A = [x for x in sys.argv[1:] if not x.startswith('--')]; COUNT = '--count' in sys.argv; WALK = np.random.default_rng(int(sys.argv[sys.argv.index('--walk') + 1])) if '--walk' in sys.argv else None
if WALK is not None: A.remove(sys.argv[sys.argv.index('--walk') + 1])
F7, F9, HD, FF = A; BE = 1 / 1.90; L = 100 * BE; CAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'calendars', '')
g = json.load(open(CAL + 'gspc_daily.json'))['chart']['result'][0]; SPX = {dt.datetime.fromtimestamp(t, NYC).date(): c for t, c in zip(g['timestamp'], g['indicators']['quote'][0]['close']) if c is not None}
z = zipfile.ZipFile(FF); MKT = {}; x = 100.0
for l in io.TextIOWrapper(z.open(z.namelist()[0]), 'latin1'):
    p = [a.strip() for a in l.split(',')]
    if len(p) == 5 and len(p[0]) == 8 and p[0].isdigit() and p[0] >= '20020101': x *= 1 + (float(p[1]) + float(p[4])) / 100; MKT[D(int(p[0][:4]), int(p[0][4:6]), int(p[0][6:]))] = x
KEY = {id(S): sorted(S) for S in (SPX, MKT)}
def us(day):
    """月のはじめからの騰落 = day より前の、同じ月の最後の引け ÷ 前の月の最後の引け − 1(本番の spx_mtd_state と同じ)"""
    S = SPX if day >= D(2010, 2, 1) else MKT; ks = KEY[id(S)]; i, j = bisect.bisect_left(ks, day) - 1, bisect.bisect_left(ks, day.replace(day=1)) - 1; return S[ks[i]] / S[ks[j]] - 1 if i > j >= 0 and (day - ks[i]).days <= 7 else None
def lastday(y, m):
    d = D(y + m // 12, m % 12 + 1, 1) - DAY
    while d.weekday() > 4: d -= DAY
    return d
ME = [lastday(y, m) for y in range(2003, 2027) for m in range(1, 12)]; ME = [d for d in ME if d not in (D(2013, 3, 29), D(2018, 3, 30), D(2024, 3, 29))]
P4 = ('EURUSD', 'GBPUSD', 'AUDUSD', 'USDCHF'); W = {'USDCHF': 1.5}                      # W = 本番の基準の額の比(ほかの 3 通貨は 1)
NEW = {p: Bars(F7 if p in ('EURUSD', 'AUDUSD') else F9, p, WALK) for p in P4}; OLD = {p: Bars(HD, p, WALK) for p in P4}
def legs(d):
    """その日に買う (通貨, 向き)。米国株が上の月は 3 通貨の上と USDCHF の下、それ以外は USDCHF の上だけ"""
    s = us(d); return None if s is None else [('EURUSD', 1), ('GBPUSD', 1), ('AUDUSD', 1), ('USDCHF', -1)] if s > 0 else [('USDCHF', 1)]
def move(p, sg, d, a, b):
    """ロンドン 15:00 から a 分 → b 分の、買った向きの動き(0.1 pip の整数)。値が無ければ None"""
    T = (NEW if d >= D(2012, 1, 1) else OLD)[p]; i = T.ix(d, 15, 0, LDN); x, y = T.at(i + a), T.at(i + b); return None if x <= 0 or y <= 0 else sg * (y - x) / T.tick
def win(x, d):
    """0.1 pip 以上動いたら 1。動きが無い時は 0(同値は負け)。ただし 2003〜2011 年の値は 1 pip きざみで、短い持ち時間ほど同値が増えて不公平になるので、動きが無い時は 0.5 と数える"""
    return 1.0 if x >= 1 - 1e-9 else .5 if d.year < 2012 and abs(x) < 1 - 1e-9 else 0.0
def rows(ds, late=50, base=0, end=60):
    """[(日, 通貨, 向き, 15:00 の勝ち, 遅い買いの勝ち)]。両方の値がそろう注文だけ"""
    o = []
    for d in ds:
        for p, sg in legs(d) or []:
            u, v = move(p, sg, d, base, end), move(p, sg, d, late, end)
            if u is not None and v is not None: o.append((d, p, sg, win(u, d), win(v, d)))
    return o
def diff(R):
    """日ごとの差(遅い買いの勝ちの平均 − 15:00 の勝ちの平均)の平均(pt)・誤差・z・日数"""
    y = {}
    for d, _, _, a, b in R: y.setdefault(d, []).append(b - a)
    v = np.array([np.mean(k) for k in y.values()]); n = len(v); se = v.std(ddof=1) / n ** .5 if n > 1 else float('nan'); return 100 * v.mean() if n else float('nan'), 100 * se, v.mean() / se if n > 1 and se else float('nan'), n
lv = lambda R, k: daily([(r[0], r[k]) for r in R], BE)
def f(R):
    if COUNT: return '%d 日・%d 本 | 動きが無い注文 15:00 %d・15:50 %d' % (len({r[0] for r in R}), len(R), *(sum(abs(move(r[1], r[2], r[0], t, 60)) < 1 - 1e-9 for r in R) for t in (0, 50)))
    a, b, q = lv(R, 3), lv(R, 4), diff(R); return '15:00 %.1f%%(%g/%d)| 遅い買い %.1f%%(%g/%d、z %.2f)| 差 %+.1fpt(誤差 %.1f、z %.2f、%d 日)' % (a['p'], a['w'], a['n'], b['p'], b['w'], b['n'], b['z'], *q)
M = rows(ME); up = {d: us(d) for d in ME}; print('月末の日', len(ME), '| 向きが読めない日', [str(d) for d in ME if up[d] is None], '| 上の月', sum((v or 0) > 0 for v in up.values()), 'それ以外', sum(v is not None and v <= 0 for v in up.values()), '| 値がそろわない注文', sum(len(legs(d) or []) for d in ME) - len(M))
P = {'全部': lambda d: True, '2003〜2011': lambda d: d.year < 2012, '2012〜2020': lambda d: 2012 <= d.year < 2021, '2021〜': lambda d: d.year >= 2021, '2012〜': lambda d: d.year >= 2012, '上の月': lambda d: up[d] > 0, 'それ以外の月': lambda d: up[d] <= 0}
for k, q in P.items(): print('  %-10s' % k, f([r for r in M if q(r[0])]))
if not COUNT:
    sub = lambda k: [r for r in M if P[k](r[0])]; a, se, zz, n = diff(M); lead = {t: diff(rows(ME, t))[0] for t in (45, 51)}
    c = [('(a) 差が +2.0pt 以上で z 1.5 以上', a >= 2 and zz >= 1.5), ('(b) 差が 2003〜2011・2012〜2020・2021〜 のどれでも 0 以上', all(diff(sub(k))[0] >= 0 for k in ('2003〜2011', '2012〜2020', '2021〜'))), ('(c) 15:50 の勝率が、全部で z 2.5 以上、2021〜 で 55.63% 以上', lv(M, 4)['z'] >= 2.5 and lv(sub('2021〜'), 4)['p'] >= L + 3), ('(d) 15:45 と 15:51 に買っても差が 0 以上', min(lead.values()) >= 0)]
    bad = [k for k, v in c if not v]; print('判定:', '合格(仮)' if not bad else '惜しい' if a > 0 and zz >= 1 and len(bad) == 1 else '不合格', '| 落ちた条件', bad, '| 15:45・15:51 の差 %+.1f・%+.1f' % (lead[45], lead[51]))
    print('--- 並べるだけ'); print('  注文ごとの勝率(1 本ずつ同じ重み) 15:00 %.1f → 15:50 %.1f%% | 勝ち負けが入れ替わった注文: 負け → 勝ち %d、勝ち → 負け %d、同じ %d' % (100 * np.mean([r[3] for r in M]), 100 * np.mean([r[4] for r in M]), sum(r[4] > r[3] for r in M), sum(r[4] < r[3] for r in M), sum(r[4] == r[3] for r in M)))
    for t in (-30, -15, 1, 5, 10, 15, 20, 30, 40, 45, 50, 51, 52, 55, 57, 58): S = rows(ME, t); s1 = [r for r in S if r[0].year >= 2021]; s0 = [r for r in S if r[0].year < 2012]; print('  買う時刻 %d:%02d' % ((15 * 60 + t) // 60, t % 60), '勝率 %.1f%% 差 %+.1f(z %.2f)| 2003〜2011 差 %+.1f | 2012〜2020 %+.1f | 2021〜 %+.1f' % (lv(S, 4)['p'], diff(S)[0], diff(S)[2], diff(s0)[0], diff([r for r in S if 2012 <= r[0].year < 2021])[0], diff(s1)[0]))
    for p in P4:
        for nm, q in (('', lambda r: True), ('2012〜 ', lambda r: r[0].year >= 2012)): print('  通貨 %s%s' % (nm, p), f([r for r in M if r[1] == p and q(r)]))
    print('  USDCHF の下(上の月)', f([r for r in M if r[1] == 'USDCHF' and r[2] < 0])); print('  USDCHF の上(それ以外)', f([r for r in M if r[1] == 'USDCHF' and r[2] > 0]))
    print('  米国株の動きが 2.5%% 超の月 %s\n  0〜2.5%% の月 %s' % (f([r for r in M if up[r[0]] > .025]), f([r for r in M if 0 < up[r[0]] <= .025])))
    for nm, q in P.items():                                                              # どこで動くか(pip、1 日の平均を 1 日の値に)
        t = []
        for a_, b_ in ((0, 50), (50, 55), (55, 60), (50, 60), (0, 60)):
            y = {}
            for d, p, sg, _, _ in M:
                if q(d): y.setdefault(d, []).append(move(p, sg, d, a_, b_) / 10)
            v = np.array([np.mean(k) for k in y.values()]); t.append('%d→%d 分 %+.1f(ぶれ %.0f、t %.1f)' % (a_, b_, v.mean(), v.std(ddof=1), v.mean() / v.std(ddof=1) * len(v) ** .5))
        print('  動き(pip)%-8s' % nm, ' | '.join(t))
    for nm, q in P.items():                                                              # 本番の額の比で、賭け金の何本分か
        ys = {'15:00': [], '15:50': [], '半分ずつ': []}
        for d in ME:
            r = [k for k in M if k[0] == d]
            if r and q(d): a_ = sum(W.get(k[1], 1) * (1.9 * k[3] - 1) for k in r); b_ = sum(W.get(k[1], 1) * (1.9 * k[4] - 1) for k in r); ys['15:00'].append(a_); ys['15:50'].append(b_); ys['半分ずつ'].append((a_ + b_) / 2)
        o = []
        for k, v in ys.items(): v = np.array(v); s = np.cumsum(v); o.append('%s 1 晩 %+.2f(ぶれ %.2f)最大の落ち込み %.1f' % (k, v.mean(), v.std(ddof=1), (np.maximum.accumulate(np.r_[0, s]) - np.r_[0, s]).max()))
        print('  損益(3 通貨 1・USDCHF 1.5)%-8s' % nm, ' | '.join(o))
    for k in (1, 2, 3, 4):
        S = []
        for d in ME:
            e = d
            for _ in range(k):
                e -= DAY
                while e.weekday() > 4: e -= DAY
            S.append(e)
        print('  %d 営業日前' % k, f(rows(S)))
    ORD = [d for d in weekdays(D(2003, 1, 2), D(2026, 11, 30)) if d.month < 12 and 5 <= d.day <= 22]; print('  月末でない日(5〜22 日)', f(rows(ORD)))
    print('  年ごと(15:00 → 15:50)', ' '.join('%d:%.0f→%.0f(%d)' % (y, lv(S, 3)['p'], lv(S, 4)['p'], len({r[0] for r in S})) for y in range(2003, 2027) for S in [[r for r in M if r[0].year == y]]))

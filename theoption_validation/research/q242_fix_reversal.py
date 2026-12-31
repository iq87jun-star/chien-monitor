#!/usr/bin/env python3
"""Q242・Q243・Q244: 値決めの直後の戻りを、ザオプションの「買った時から 5 分」の商品で数える。登録文面(ideas.csv の Q242〜Q244)どおり、計算は 1 回。
Q242 = ロンドン 16:00(直前 15 分の逆)、Q243 = ゴトー日以外の 9:55 JST(9:40 から上げた通貨の下)、Q244 = NY 15:00(直前 5 分の逆)。
使い方: python3 -I -B q242_fix_reversal.py <7 通貨の npz> <18 通貨の npz,…> <gspc_daily.json> <to_live.py のある場所>"""
import sys, json, bisect, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, sys.argv[4]); import to_live as L
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); E0 = dt.datetime(2012, 1, 1, tzinfo=U); A0, A1 = D(2012, 1, 2), D(2026, 12, 21); CUT = D(2020, 1, 1); W36, W24, W12 = D(2023, 12, 22), D(2024, 12, 22), D(2025, 12, 22); JST = ZoneInfo('Asia/Tokyo'); BE = 1 / 1.9
P7 = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); P4 = P7[:4]; X = {}
def load(f, only=None):
    Z = np.load(f)
    for p in sorted({k[:6] for k in Z.files if k.endswith('_o')}):
        if only and p not in only: continue
        o, c, w, s = Z[p + '_o'], Z[p + '_c'], Z[p + '_w'], Z[p + '_s']; has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; med = float(np.median(w[(idx % 60 == 0) & (s == 1)])); X[p] = (v, w > 3 * med)
load(sys.argv[1]); [load(f) for f in sys.argv[2].split(',')]; P18 = tuple(sorted(p for p in X if p not in P7)); assert len(P18) == 18, P18
j = json.load(open(sys.argv[3]))['chart']['result'][0]; spx = {dt.datetime.fromtimestamp(t, U).date(): c for t, c in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if c}; sd = sorted(spx)
def spx_up(d): i = bisect.bisect_left(sd, d); return None if i < 2 or (d - sd[i - 1]).days > 10 else spx[sd[i - 1]] > spx[sd[i - 2]]
def days(tz, h, m):
    Z = ZoneInfo(tz); d = A0 - DAY; r = []
    while d <= A1 + DAY:
        if d.weekday() < 5:
            u = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=Z).astimezone(U); q = u.astimezone(JST).date()
            if A0 <= u.date() <= A1 and (q.month, q.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)): r.append((d, int((u - E0).total_seconds()) // 60, bool(dt.datetime(d.year, d.month, d.day, 12, tzinfo=Z).dst())))
        d += DAY
    return r
def trades(p, DS, back, hold, delay=0):
    """(日付, 分, 直前の動きの符号, 大きい半分か, 建て→判定の動き(整数)、夏か)。動きの大きさの中央値は、読めた直前 250 回(100 回以上)"""
    v, wide = X[p]; H = []; r = []
    for d, t, su in DS:
        a, b = v[t - back], v[t]
        if a < 0 or b < 0: continue
        mv = abs(float(np.log(b / a))); big = None if len(H) < 100 else mv >= float(np.median(H[-250:])); H.append(mv); g = 1 if b - a >= 2 else -1 if b - a <= -2 else 0; e, x = v[t + delay], v[t + delay + hold]
        if g and e >= 0 and x >= 0 and not wide[t + delay] and not wide[t + delay + hold]: r.append((d, t, g, big, int(x - e), su))
    return r
def st(S, be=BE):
    if not S: return dict(n=0, w=0, p=float('nan'), z=float('nan'))
    n = len(S); w = sum(x[1] for x in S); by = collections.defaultdict(float)
    for d, k in S: by[d] += k - be
    q = sum(v * v for v in by.values()) ** .5; return dict(n=n, w=w, p=100 * w / n, z=sum(by.values()) / q if q else float('nan'))
SEG = (('全', lambda d: True), ('〜2019', lambda d: d < CUT), ('2020〜', lambda d: d >= CUT), ('3 年', lambda d: d >= W36), ('24 か月', lambda d: d >= W24), ('12 か月', lambda d: d >= W12))
def show(nm, S, be=BE, full=True):
    r = {k: st([x for x in S if f(x[0])], be) for k, f in SEG}; y = collections.defaultdict(lambda: [0, 0])
    for d, k in S: y[d.year][0] += k; y[d.year][1] += 1
    ok = sum(a / b >= be for a, b in y.values()); print('  %-30s ' % nm + ' | '.join('%s %.1f%%(%d/%d)' % (k, r[k]['p'], r[k]['w'], r[k]['n']) for k in r) + ' | z %.2f(後半 %.2f) 年 %d/%d' % (r['全']['z'], r['2020〜']['z'], ok, len(y))); return r, ok, y
def judge(nm, S, V=None, extra=None):
    r, ok, y = show(nm, S); print('      年ごと ' + ' '.join('%d:%.0f' % (k, 100 * a / b) for k, (a, b) in sorted(y.items()))); a = all(r[k]['p'] >= 55.63 for k in ('全', '〜2019', '2020〜')); b = r['全']['z'] >= 3; c = ok >= 11; d = r['3 年']['p'] >= 53.63 and r['24 か月']['p'] >= 100 * BE and r['12 か月']['p'] >= 100 * BE; e = f = True
    if V is not None: q, _, _ = show(nm + ' 18 通貨(z は 50% に対して)', V, .5); e = q['全']['p'] >= 53 and q['2020〜']['p'] >= 53 and q['全']['z'] >= 4 and q['2020〜']['z'] >= 2.5
    if extra is not None: f = all(st(q)['p'] >= 53.63 for q in extra)
    near = all(r[k]['p'] >= 54.6 for k in ('全', '〜2019', '2020〜')) and r['全']['z'] >= 2.5 and e; print('      (a) %s (b) %s (c) %s (d) %s%s%s → %s' % (a, b, c, d, '' if V is None else ' (e) %s' % e, '' if extra is None else ' (f) %s' % f, '合格(仮)' if a and b and c and d and e and f else '惜しい' if near else '不合格'))
fade = lambda t: (t[0], int(-t[2] * t[4] >= 2))
def family(tag, DS, back, clock_note, other_back, summer):
    print('== %s' % tag); T = {p: trades(p, DS, back, 5) for p in X}; al = lambda ps, f=lambda t: True: [fade(t) for p in ps for t in T[p] if f(t)]; bg = lambda t: t[3] is True
    ex = lambda f: [al(P7, lambda t: f(t) and t[5]), al(P7, lambda t: f(t) and not t[5])]
    judge('M1 7 通貨 全部', al(P7), al(P18), ex(lambda t: True) if summer else None); judge('M2 7 通貨 大きい半分', al(P7, bg), al(P18, bg), ex(bg) if summer else None); print('  -- 並べるだけ')
    show('小さい半分', al(P7, lambda t: t[3] is False)); [show('夏' if q else '冬', al(P7, lambda t: t[5] == q)) for q in (True, False)]; [show('大きい半分 ' + ('夏' if q else '冬'), al(P7, lambda t: bg(t) and t[5] == q)) for q in (True, False)]
    for h in (3, 1): show('%d 分' % h, [fade(t) for p in P7 for t in trades(p, DS, back, h)], BE); show('%d 分 大きい半分' % h, [fade(t) for p in P7 for t in trades(p, DS, back, h) if bg(t)], BE)
    for q in (1, 2, 3, 5): show('%d 分遅れて建てる' % q, [fade(t) for p in P7 for t in trades(p, DS, back, 5, q)]); show('%d 分遅れ 大きい半分' % q, [fade(t) for p in P7 for t in trades(p, DS, back, 5, q) if bg(t)])
    show('直前 %d 分で決める' % other_back, [fade(t) for p in P7 for t in trades(p, DS, other_back, 5)])
    ds = [d for d, _, _ in DS]; me = {a for a, b in zip(ds, ds[1:]) if a.month != b.month}; show('月の最後の営業日', al(P7, lambda t: t[0] in me)); show('月の最後の営業日 大きい半分', al(P7, lambda t: t[0] in me and bg(t))); show('それ以外', al(P7, lambda t: t[0] not in me)); [show('曜日 ' + '月火水木金'[k], al(P7, lambda t: t[0].weekday() == k)) for k in range(5)]
    for p in P7:
        for g, gn in ((1, '上げ → 下'), (-1, '下げ → 上')): show('%s %s' % (p, gn), al((p,), lambda t: t[2] == g)); show('%s %s 大きい半分' % (p, gn), al((p,), lambda t: t[2] == g and bg(t)))
    print('  -- 18 通貨の 1 つずつ(全 / 後半)', ' '.join('%s %.1f/%.1f' % (p, st(al((p,)))['p'], st([x for x in al((p,)) if x[0] >= CUT])['p']) for p in P18)); return T
TL = family('Q242 ロンドン 16:00 → 5 分、直前 15 分の逆', days('Europe/London', 16, 0), 15, '', 5, False)
TN = family('Q244 NY 15:00 → 5 分、直前 5 分の逆', days('America/New_York', 15, 0), 5, '', 15, True)
print('== Q243 9:55 JST、9:40 から上げた通貨の下、ゴトー日以外'); DJ = days('Asia/Tokyo', 9, 55); G = {d: bool(L.is_gotobi(d)) for d, _, _ in DJ}; low = lambda t: (t[0], int(t[4] <= -2)); T5 = {p: trades(p, DJ, 15, 5) for p in X}; up = lambda t: t[2] == 1
sel = lambda ps, f, T=T5: [low(t) for p in ps for t in T[p] if up(t) and f(t)]; ng = lambda t: not G[t[0]]; judge('主 4 通貨 5 分', sel(P4, ng)); print('  -- 並べるだけ'); show('ゴトー日 同じ条件', sel(P4, lambda t: G[t[0]]))
for h in (3, 1): T_ = {p: trades(p, DJ, 15, h) for p in P7}; show('%d 分 ゴトー日以外' % h, sel(P4, ng, T_)); show('%d 分 ゴトー日' % h, sel(P4, lambda t: G[t[0]], T_))
T_ = {p: trades(p, DJ, 15, 10) for p in P4}; show('10 分(比べ、分岐は 54.05%) 以外', sel(P4, ng, T_), 1 / 1.85)
for p in P7[:5] + ('CADJPY',): show(p + ' ゴトー日以外', sel((p,), ng))
for q, n in ((True, '前日の株高'), (False, '前日の株安')): show(n + ' ゴトー日以外', sel(P4, lambda t: ng(t) and spx_up(t[0]) == q))
show('大きい半分 ゴトー日以外', sel(P4, lambda t: ng(t) and t[3] is True)); show('大きい半分 ゴトー日', sel(P4, lambda t: G[t[0]] and t[3] is True)); show('小さい半分 ゴトー日以外', sel(P4, lambda t: ng(t) and t[3] is False))
show('9:40 から下げた日の下 以外', [low(t) for p in P4 for t in T5[p] if t[2] == -1 and ng(t)]); show('9:40 から下げた日の上 以外', [(t[0], int(t[4] >= 2)) for p in P4 for t in T5[p] if t[2] == -1 and ng(t)])
for n, f in (('ゴトー日以外', ng), ('ゴトー日', lambda t: G[t[0]])): show('EURUSD 下げた日の上 ' + n, [(t[0], int(t[4] >= 2)) for t in T5['EURUSD'] if t[2] == -1 and f(t)])
va, vb = X['USDJPY'][0], X['USDCHF'][0]; S = []
for d, t, _ in DJ:
    q = [va[t + k] / vb[t + k] if va[t + k] > 0 and vb[t + k] > 0 else None for k in (-15, 0, 5)]
    if None not in q and not G[d]:
        a, b, c = (round(x * 1e5) for x in q)
        if b - a >= 1: S.append((d, int(b - c >= 1)))
show('CHFJPY(合成)ゴトー日以外', S)

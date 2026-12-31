#!/usr/bin/env python3
"""Q280: 日本の 9:00:00 ちょうど(UTC の 0:00)の円買い。8:59:50 に下を 15 秒(判定 9:00:05)。登録 = ideas.csv の Q280。

使い方: python3 -I -B q280_nine_oclock.py <HistData のティックの窓の置き場(q264_fetch_ticks.py が作る)> [--deriv <Deriv のティックの置き場>]
  --deriv は、(a)〜(d) を満たした時だけ使う((e) の確かめ)。中身は 1 ファイル = 1 通貨の {"start","end","times","prices"} の行。
"""
import sys, os, json, math, glob, datetime as dt
import numpy as np
W = sys.argv[1].rstrip('/') + '/'
J = dt.timezone(dt.timedelta(hours=9))
BE = {15: dict(USDJPY=2.05), 30: dict(USDJPY=2.00), 60: dict(USDJPY=1.95)}; OTHER = {15: 2.00, 30: 1.95, 60: 1.90}
def be(p, L): return 1 / BE[L].get(p, OTHER[L])
MAIN = ('USDJPY', 'EURJPY', 'GBPJPY')
SKIP = {(12, 24), (12, 25), (12, 31), (1, 1)}
def base(d): return int(dt.datetime(d.year, d.month, d.day, 9, 0, tzinfo=J).timestamp()) * 1000

def load(p, y0, y1):
    """日 -> (t, 中値の整数)。8:57〜9:03 だけ。時計を合わせられなかった日の値は捨てる(Q268・Q278・Q279 と同じ)"""
    T, Q, out = [], [], {}
    for f in sorted(glob.glob(W + p + '_*.npz')):
        if not y0 <= int(f[-10:-6]) <= y1: continue
        z = np.load(f); t = z['t']; q = z['b'].astype(np.int64) + z['a']; ok = np.ones(len(t), bool)
        for g, e in zip(z['days'], z['err']):
            if e > 1e8: s = int(g) * 86400000; ok &= ~((t >= s + 240 * 60000) & (t < s + 86400000 + 300 * 60000))
        T.append(t[ok]); Q.append(q[ok])
    if not T: return out
    t, q = np.concatenate(T), np.concatenate(Q); k = np.argsort(t, kind='stable'); t, q = t[k], q[k]
    d = dt.date(y0, 1, 1)
    while d <= dt.date(y1, 12, 31):
        if d.weekday() < 5 and (d.month, d.day) not in SKIP:
            i, j = np.searchsorted(t, [base(d) - 180000, base(d) + 180000])
            if j > i: out[d] = (t[i:j], q[i:j])
        d += dt.timedelta(1)
    return out

def val(x, q):
    t, v = x; i = int(np.searchsorted(t, q, 'right')) - 1
    return None if i < 0 or q - t[i] > 30000 else int(v[i])

def trade(x, d, s, L, worse=0.0):
    """9:00:00 から s 秒の時に下を買い、L 秒後に判定。勝ち 1 / 負け 0 / 値が無い None"""
    a, b = val(x, base(d) + s * 1000), val(x, base(d) + (s + L) * 1000)
    return None if a is None or b is None else int(a - b >= 2 + 20 * worse)

def table(D, days, pairs, s, L, worse=0.0, drop=lambda p, d: False):
    """(本数, 勝ち, 日の値の列, 日の列, 通貨ごと)"""
    n = w = 0; dv = []; dd = []; per = {p: [0, 0] for p in pairs}
    for d in days:
        g = []
        for p in pairs:
            if d not in D[p] or drop(p, d): continue
            r = trade(D[p][d], d, s, L, worse)
            if r is None: continue
            n += 1; w += r; per[p][0] += r; per[p][1] += 1; g.append(r - be(p, L))
        if g: dv.append(100 * float(np.mean(g))); dd.append(d)
    return n, w, np.array(dv), dd, per

def line(r):
    n, w, v, dd, per = r
    if n == 0 or len(v) < 2: return f'{w}/{n}'
    return f'{w}/{n} = {100*w/n:.1f}%({len(v)} 日、日の値の平均 {v.mean():+.1f}pt、z {v.mean()/(v.std(ddof=1)/math.sqrt(len(v))):.2f})'

def first_sunday(y, m):
    d = dt.date(y, m, 1)
    while d.weekday() != 6: d += dt.timedelta(1)
    return d

if __name__ == '__main__':
    Y = int(sys.argv[sys.argv.index('--try-year') + 1]) if '--try-year' in sys.argv else 2026      # 試し運転は、もう見た年で
    A, B = dt.date(Y, 1, 2), dt.date(Y, 11, 13)
    D = {p: load(p, Y - 1, Y) for p in MAIN}
    days = sorted({d for p in MAIN for d in D[p] if A <= d <= B})
    print('平日', len(days), '日。通貨ごとの日数', {p: sum(d in D[p] for d in days) for p in MAIN}, '最初', days[0], '最後', days[-1])
    m = table(D, days, MAIN, -10, 15); mean = m[2].mean(); z = mean / (m[2].std(ddof=1) / math.sqrt(len(m[2])))
    print('主: 8:59:50 に下 15 秒', line(m))
    a = mean >= 3 and z >= 2.0
    nb = {s: table(D, days, MAIN, s, 15) for s in (-12, -8, -6)}
    for s, r in nb.items(): print(f'  買う時刻 8:59:{60+s}', line(r))
    b = all(r[2].mean() >= 0 for r in nb.values())
    pp = {p: table(D, days, (p,), -10, 15) for p in MAIN}
    for p, r in pp.items(): print('  ', p, line(r))
    c = all(r[2].mean() >= 0 for r in pp.values())
    h1 = table(D, [d for d in days if d.month <= 6], MAIN, -10, 15); h2 = table(D, [d for d in days if d.month >= 7], MAIN, -10, 15)
    hl = table(D, [d for d in days if d >= dt.date(Y, 5, 14)], MAIN, -10, 15)
    print('  1〜6 月', line(h1)); print('  7〜11 月', line(h2)); print('  最後の半年(05-14〜)', line(hl))
    dd = h1[2].mean() >= 0 and h2[2].mean() >= 0 and hl[2].mean() >= 1
    print('(a)', a, '(b)', b, '(c)', c, '(d)', dd, '→', 'ここまで満たした((e) へ)' if a and b and c and dd else ('惜しい' if mean >= 2 and z >= 1.5 and c else '不合格'))
    if '--deriv' in sys.argv:
        assert a and b and c and dd, '(a)〜(d) を満たしていないので (e) は数えない'
        F = sys.argv[sys.argv.index('--deriv') + 1].rstrip('/') + '/'; X = {}
        for p in MAIN:
            X[p] = {}
            for l in open(F + f'frx{p}.jsonl', encoding='utf-8'):
                r = json.loads(l)
                if not r.get('times'): continue
                t = np.array([int(float(x) * 1000) for x in r['times']]); v = np.array([int(round(float(x) * 1000)) * 2 for x in r['prices']])
                d = dt.datetime.fromtimestamp(t[0] / 1000 + 60, J).date(); X[p][d] = (t, v)
        dy = sorted({d for p in MAIN for d in X[p] if dt.date(2026, 1, 2) <= d <= dt.date(2026, 12, 30) and d.weekday() < 5 and (d.month, d.day) not in SKIP})
        e = table(X, dy, MAIN, -10, 15); print('(e) Deriv のティック', line(e)); same = tot = 0
        for d in dy:
            for p in MAIN:
                if d in X[p] and d in D[p]:
                    u, w = trade(X[p][d], d, -10, 15), trade(D[p][d], d, -10, 15)
                    if u is not None and w is not None: tot += 1; same += u == w
        print(f'    同じ回の勝ち負けの一致 {same}/{tot} = {100*same/max(tot,1):.1f}%', '(e)', bool(e[2].mean() >= 3 and same / max(tot, 1) >= .85))
        sys.exit()
    print('\n並べるだけ'); 
    for L in (15, 30, 60): print(f'  {L} 秒、買う秒ごとの勝率:', ' '.join(f'{s:+d}:{100*r[1]/max(r[0],1):.1f}' for s in (-30, -25, -20, -15, -12, -10, -8, -6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 5, 10) for r in [table(D, days, MAIN, s, L)]))
    print('  月ごと', ' '.join(f'{k}月:{r[1]}/{r[0]}={100*r[1]/max(r[0],1):.0f}' for k in range(1, 12) for r in [table(D, [d for d in days if d.month == k], MAIN, -10, 15)]))
    print('  曜日ごと', ' '.join(f'{"月火水木金"[k]}:{r[1]}/{r[0]}={100*r[1]/max(r[0],1):.0f}' for k in range(5) for r in [table(D, [d for d in days if d.weekday() == k], MAIN, -10, 15)]))
    H = set()
    cal = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'calendars', 'n225_daily.json')
    N = {x[0][:10] for x in json.load(open(cal))} if os.path.exists(cal) else set()
    if N: print('  東証が休みの日', line(table(D, [d for d in days if d.isoformat() not in N], MAIN, -10, 15)), '| 開いている日', line(table(D, [d for d in days if d.isoformat() in N], MAIN, -10, 15)))
    su = [d for d in days if first_sunday(d.year, 4) <= d < first_sunday(d.year, 10)]
    print('  4〜9 月', line(table(D, su, MAIN, -10, 15)), '| ほか', line(table(D, [d for d in days if d not in set(su)], MAIN, -10, 15)))
    for k in (.1, .2, .3): print(f'  買値が {k} pip 悪い', line(table(D, days, MAIN, -10, 15, worse=k)))
    print('  月曜の EURJPY を外す', line(table(D, days, MAIN, -10, 15, drop=lambda p, d: p == 'EURJPY' and d.weekday() == 0)))
    k = n = 0
    for d in days:
        for p in MAIN:
            if d not in D[p]: continue
            t, v = D[p][d]; i, j = np.searchsorted(t, [base(d) - 15000, base(d) - 10000], 'right'); q = v[max(i - 1, 0):j]
            if len(q): n += 1; k += int(q.max() - q.min()) >= 10
    print(f'  買う前 5 秒の値幅が 0.5 pip 以上: {k}/{n} = {100*k/max(n,1):.0f}%')
    mv = {p: np.array([(val(D[p][d], base(d) + 5000) - val(D[p][d], base(d) - 10000)) / 20 for d in days if d in D[p] and val(D[p][d], base(d) + 5000) is not None and val(D[p][d], base(d) - 10000) is not None]) for p in MAIN}
    print('  8:59:50 → 9:00:05 の平均の動き(pip)', {p: round(float(x.mean()), 2) for p, x in mv.items()})
    for p in ('NZDJPY', 'AUDJPY', 'EURUSD', 'AUDUSD'):
        X = {p: load(p, 2021, max(Y, 2025))}
        for u, w in ((2021, 2022), (2023, 2025)) + (((2026, 2026),) if Y == 2026 else ()):
            dy = sorted(d for d in X[p] if u <= d.year <= w)
            if dy: print(f'  {p} {u}〜{w}', line(table(X, dy, (p,), -10, 15)))
    X = {p: load(p, 2023, 2025) for p in MAIN}; dy = sorted({d for p in MAIN for d in X[p] if d.year >= 2023})
    print('  2023〜2025 年を同じ数え方で', line(table(X, dy, MAIN, -10, 15)))
    for y in (2023, 2024, 2025): print(f'    {y}', line(table(X, [d for d in dy if d.year == y], MAIN, -10, 15)))

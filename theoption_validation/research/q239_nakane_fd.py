#!/usr/bin/env python3
"""Q239・Q240: 仲値(ゴトー日 9:55 JST)の直後の下と、直前 5 分の上を、ザオプションの「買った時から 1・3・5 分」の商品で数える。登録文面(ideas.csv の Q239・Q240)どおり、計算は 1 回。
使い方: python3 -I -B q239_nakane_fd.py <q239_build_table.py の npz> <gspc_daily.json> <to_live.py のある場所>"""
import sys, json, datetime as dt, collections
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, sys.argv[3]); import to_live as L
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); Z = np.load(sys.argv[1]); T0 = int(Z['t0']); A, B, CUT = D(2012, 1, 2), D(2026, 12, 21), D(2020, 1, 1); W12, W24 = D(2025, 12, 22), D(2024, 12, 22)
P3 = ('USDJPY', 'EURJPY', 'GBPJPY'); PX = P3 + ('AUDJPY', 'NZDJPY'); V = {}
for p in PX:
    o, c = Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64); has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; V[p] = v
j = json.load(open(sys.argv[2]))['chart']['result'][0]; spx = {dt.datetime.fromtimestamp(t, U).date(): c for t, c in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if c}; sd = sorted(spx)
import bisect
def spx_up(d): i = bisect.bisect_left(sd, d); return None if i < 2 or (d - sd[i - 1]).days > 10 else spx[sd[i - 1]] > spx[sd[i - 2]]
def ix(d, h, m): return int(dt.datetime(d.year, d.month, d.day, h, m, tzinfo=U).timestamp()) // 60 - T0
BE = lambda p, n: 1 / PAY(p, n)
def PAY(p, n): return 1.85 if n == 10 else 1.95 if n == 1 and p == 'USDJPY' else 1.90
R = []; Q = []; d = A; nogs = 0
while d <= B:
    if d.weekday() < 5:
        g = L.is_gotobi(d); s = spx_up(d); nogs += s is None
        for p in PX:
            v = V[p]; q, e = v[ix(d, 0, 30)], v[ix(d, 0, 55)]
            if q >= 0 and e >= 0 and s is not None:
                x = {n: v[ix(d, 0, 55) + n] for n in (1, 3, 5, 10)}
                if min(x.values()) >= 0: R.append((d, p, g, int(e - q >= 2), int(s), {n: bool(e - y >= 2) for n, y in x.items()}, {n: int(e - y) for n, y in x.items()}))
            f = v[ix(d, 0, 54)]; a = {5: v[ix(d, 0, 49)], 3: v[ix(d, 0, 51)], 1: v[ix(d, 0, 53)]}
            if f >= 0 and min(a.values()) >= 0: Q.append((d, p, g, int(a[5] - q >= 2) if q >= 0 else None, None if s is None else int(s), {n: bool(f - y >= 2) for n, y in a.items()}, int(f - a[5])))
    d += DAY
def stat(S, k):
    """S = [(日, 勝ち, 分岐)]"""
    n = len(S)
    if not n: return '-'
    w = sum(x[1] for x in S); ex = sum(x[1] - x[2] for x in S) / n; by = collections.defaultdict(float)
    for x in S: by[x[0]] += x[1] - x[2]
    z = sum(by.values()) / sum(v * v for v in by.values()) ** .5; return dict(n=n, w=w, p=100 * w / n, ex=100 * ex, z=z, days=len(by))
def show(nm, S):
    r = [stat(x, 0) for x in (S, [x for x in S if x[0] < CUT], [x for x in S if x[0] >= CUT], [x for x in S if x[0] >= W24], [x for x in S if x[0] >= W12])]; y = collections.defaultdict(lambda: [0.0, 0])
    for x in S: y[x[0].year][0] += x[1] - x[2]; y[x[0].year][1] += 1
    ok = sum(v[0] >= 0 for v in y.values()); f = lambda q: '-' if q == '-' else '%.1f%%(%d/%d)%+.1f' % (q['p'], q['w'], q['n'], q['ex'])
    print('  %-30s 全 %s z %.2f 日 %d | 〜2019 %s | 2020〜 %s | 24 か月 %s | 12 か月 %s | 年 %d/%d' % (nm, f(r[0]), r[0]['z'] if r[0] != '-' else 0, r[0]['days'] if r[0] != '-' else 0, f(r[1]), f(r[2]), f(r[3]), f(r[4]), ok, len(y))); return r, ok, len(y)
print('S&P500 の読めない日', nogs, '| ゴトー日の数', len({r[0] for r in R if r[2]}))
print('== Q239 仲値の直後の下(主 = 3 通貨・条件 1 つ以上)。+ の数字は 分岐との差(pt)'); M = [r for r in R if r[2] and r[1] in P3 and r[3] + r[4]]; ANS = {}
for n in (1, 3, 5, 10): ANS[n] = show('%s' % ({1: '1 分(1.90、USDJPY 1.95)', 3: '3 分(1.90)', 5: '5 分(1.90)', 10: '今の脚 10:05(1.85)'}[n]), [(r[0], r[5][n], BE(r[1], n)) for r in M])
for n in (1, 3, 5):
    r, ok, ny = ANS[n]; a = all(r[i]['ex'] >= 3 for i in (0, 1, 2)); b = r[0]['z'] >= 3; c = ok >= 11; dd = r[3]['ex'] >= 0 and r[4]['ex'] >= 0; print('   %d 分: (a) %s (b) %s (c) %s (d) %s → %s' % (n, a, b, c, dd, '合格(仮)' if a and b and c and dd else '惜しい' if all(r[i]['ex'] >= 2 for i in (0, 1, 2)) and r[0]['z'] >= 2.5 else '不合格'))
print('== 1 日の損益(賭け金 1 あたり、総額は同じ)。平均 ÷ ぶれ 〜2019 / 2020〜 / 全部、最大の落ち込み、利益 ÷ 落ち込み')
def mix(S, wt):
    by = collections.defaultdict(float)
    for r in S:
        for n, w in wt.items(): by[r[0]] += w * ((PAY(r[1], n) - 1) if r[5][n] else -1)
    ds = sorted(by); x = np.array([by[k] for k in ds]); h = np.array([k < CUT for k in ds]); sh = lambda a: a.mean() / a.std(); c = np.cumsum(x); dd = float((np.maximum.accumulate(np.r_[0, c])[1:] - c).max()); return sh(x[h]), sh(x[~h]), sh(x), dd, c[-1] / dd, c[-1]
base = mix(M, {10: 1.0}); fm = lambda m: '%.3f / %.3f / %.3f | 落ち込み %.1f | 利益÷落ち込み %.1f | 利益 %.0f' % m
print('  今の形(10:05 だけ)      ', fm(base))
for n in (1, 3, 5):
    for nm, wt in (('半々', {10: .5, n: .5}), ('全部移す', {n: 1.0})): m = mix(M, wt); print('  %d 分 %-6s              ' % (n, nm), fm(m), '| 平均÷ぶれの比 〜2019 %.2f 2020〜 %.2f' % (m[0] / base[0], m[1] / base[1]))
m = mix(M, {10: .25, 1: .25, 3: .25, 5: .25}); print('  4 つに等分                ', fm(m), '| 比 %.2f %.2f' % (m[0] / base[0], m[1] / base[1]))
print('== 並べるだけ(Q239)')
for n in (1, 3, 5, 10):
    for p in PX: show('%d 分 %s' % (n, p), [(r[0], r[5][n], BE(p, n)) for r in R if r[2] and r[1] == p and r[3] + r[4]])
    for k in (0, 1, 2): show('%d 分 条件 %d つ' % (n, k), [(r[0], r[5][n], BE(r[1], n)) for r in R if r[2] and r[1] in P3 and r[3] + r[4] == k])
    show('%d 分 ゴトー日の全部' % n, [(r[0], r[5][n], BE(r[1], n)) for r in R if r[2] and r[1] in P3]); show('%d 分 ゴトー日以外' % n, [(r[0], r[5][n], BE(r[1], n)) for r in R if not r[2] and r[1] in P3]); show('%d 分 ゴトー日以外・条件 2 つ' % n, [(r[0], r[5][n], BE(r[1], n)) for r in R if not r[2] and r[1] in P3 and r[3] + r[4] == 2])
print('   下げの平均(ポイント = 0.001 円)と同値の割合:', ' | '.join('%d 分 %.1f・同値 %.1f%%' % (n, np.mean([r[6][n] for r in M]) / 2, 100 * np.mean([abs(r[6][n]) < 2 for r in M])) for n in (1, 3, 5, 10)))
c = np.corrcoef(np.array([[r[5][n] for n in (1, 3, 5, 10)] for r in M], float).T); print('   勝ち負けの相関(1・3・5・10 分):', np.round(c, 2).tolist())
print('== Q240 仲値の直前の上(主 = 5 分 9:49→9:54、3 通貨、条件なし)'); G = [q for q in Q if q[2] and q[1] in P3]; r, ok, ny = show('主 5 分', [(q[0], q[5][5], 1 / 1.9) for q in G]); ng = stat([(q[0], q[5][5], 1 / 1.9) for q in Q if not q[2] and q[1] in P3], 0)
a = all(r[i]['ex'] >= 3 for i in (0, 1, 2)); b = r[0]['z'] >= 2.5; cc = ok >= 11; dd = r[3]['ex'] >= 0 and r[4]['ex'] >= 0; e = r[0]['p'] - ng['p'] >= 3; print('   (a) %s (b) %s (c) %s (d) %s (e) %s(ゴトー日以外 %.1f%%)→ %s' % (a, b, cc, dd, e, ng['p'], '合格(仮)' if a and b and cc and dd and e else '惜しい' if all(r[i]['p'] >= 54.6 for i in (0, 1, 2)) and r[0]['z'] >= 2 else '不合格'))
print('== 並べるだけ(Q240)')
for n in (3, 1): show('%d 分' % n, [(q[0], q[5][n], 1 / (1.95 if n == 1 and q[1] == 'USDJPY' else 1.9)) for q in G])
for p in PX: show('5 分 ' + p, [(q[0], q[5][5], 1 / 1.9) for q in Q if q[2] and q[1] == p])
for nm, f in (('前日の株高', lambda q: q[4] == 1), ('前日の株安', lambda q: q[4] == 0), ('9:30 から上げ', lambda q: q[3] == 1), ('9:30 から上げでない', lambda q: q[3] == 0)): show('5 分 ' + nm, [(q[0], q[5][5], 1 / 1.9) for q in G if f(q)])
show('5 分 ゴトー日以外', [(q[0], q[5][5], 1 / 1.9) for q in Q if not q[2] and q[1] in P3])
print('   年ごと Q239(1・3・5・10 分)/ Q240'); 
for y in range(2012, 2027): print('    %d ' % y + ' '.join('%.0f' % (100 * np.mean([r[5][n] for r in M if r[0].year == y])) for n in (1, 3, 5, 10)) + ' (%d 本) / %.0f (%d 本)' % (len([1 for r in M if r[0].year == y]), 100 * np.mean([q[5][5] for q in G if q[0].year == y]), len([1 for q in G if q[0].year == y])))

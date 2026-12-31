#!/usr/bin/env python3
"""Q267: 仲値(9:55 JST)の「直前だけ」(−12〜−4 秒)に、短期の商品の下を買う形を、まだ見ていない通貨と年で数える。登録文面(ideas.csv の Q267)どおり、計算は 1 回。
使い方: python3 -I -B q267_before_fixing.py <ティックの窓の置き場(q264_fetch_ticks.py の出力)> <q239_build_table.py の npz> <gspc_daily.json> <to_live.py のある場所> [--flip 種]
値 = その時刻か直前の最後のティックの(買値 + 売値)の整数。30 秒より古ければ数えない。0.1 pip(2)以上下がった時だけ勝ち。時計を FXCM の表と比べられなかった日は数えない
--flip = 値の並びを日ごとに乱数で上下ひっくり返した作り物で同じ手順を通す(動作の確かめ)"""
import sys, os, glob, json, bisect, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
A = sys.argv[1:]; FLIP = np.random.default_rng(int(A[A.index('--flip') + 1])) if '--flip' in A else None
sys.path.insert(0, A[3]); import to_live as L
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); JST = ZoneInfo('Asia/Tokyo'); Z = np.load(A[1]); T0 = int(Z['t0']); PAIRS = ('USDJPY', 'EURJPY', 'GBPJPY'); CROSS = PAIRS[1:]; LEN = (15, 30, 60, 180, 300); OFF = (-12, -10, -8, -6, -4); LAST = D(2026, 11, 30)
PAY = lambda p, n: {15: 2.05, 30: 2.00, 60: 1.95}.get(n, 1.90) if p == 'USDJPY' else {15: 2.00, 30: 1.95}.get(n, 1.90)
V, TK = {}, {}
for p in PAIRS:
    o, c = Z[p + '_o'], Z[p + '_c']; has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; V[p] = v
    T, Q, lost = [], [], 0
    for f in sorted(glob.glob(os.path.join(A[0], p + '_*.npz'))):
        z = np.load(f); t = z['t']; q = z['b'].astype(np.int64) + z['a']; ok = np.ones(len(t), bool)
        for g, off, e in zip(z['days'], z['off'], z['err']):
            if e > 1e8: lost += 1; s = int(g) * 86400000; ok &= ~((t >= s + 240 * 60000) & (t < s + 86400000 + 300 * 60000))   # 時計を合わせられなかった日
        T.append(t[ok]); Q.append(q[ok])
    if T: t, q = np.concatenate(T), np.concatenate(Q); k = np.argsort(t, kind='stable'); TK[p] = (t[k], q[k]); print(p, 'ティックの月', len(T), '本数', len(t), '時計を合わせられず外したファイルの日', lost)
ix = lambda u: int(u.timestamp()) // 60 - T0; ms = lambda u: int(u.timestamp()) * 1000; SG = {}
def at(p, x):
    t, q = TK[p]; i = int(np.searchsorted(t, x, 'right')) - 1; return int(q[i]) if i >= 0 and x - t[i] <= 30000 else None
def down(p, z, k, n):
    e, f = at(p, z + k * 1000), at(p, z + (k + n) * 1000)
    if e is None or f is None: return None
    if FLIP is not None: return int(SG.setdefault(z, FLIP.choice((-1, 1))) * (e - f) >= 2)
    return int(e - f >= 2)
j = json.load(open(A[2]))['chart']['result'][0]; spx = {dt.datetime.fromtimestamp(t, U).date(): c for t, c in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if c}; sd = sorted(spx)
def spx_up(d): i = bisect.bisect_left(sd, d); return None if i < 2 or (d - sd[i - 1]).days > 10 else spx[sd[i - 1]] > spx[sd[i - 2]]
def check(p):
    """年ごと: 9:50〜10:05 の毎分の値の差と、9:55 → 9:56 の下の勝ち負けの一致(平日の全部)。Q264 と同じ"""
    G, M = collections.defaultdict(list), collections.defaultdict(list); d = D(2012, 1, 1)
    while d <= LAST:
        if d.weekday() < 5:
            u = dt.datetime(d.year, d.month, d.day, 9, 50, tzinfo=JST).astimezone(U); x = [at(p, ms(u) + k * 60000) for k in range(16)]; y = [int(V[p][ix(u) + k]) for k in range(16)]; G[d.year] += [abs(a - b) / 20 for a, b in zip(x, y) if a is not None and b >= 0]
            if None not in (x[5], x[6]) and min(y[5], y[6]) >= 0: M[d.year].append((x[5] - x[6] >= 2) == (y[5] - y[6] >= 2))
        d += DAY
    print('  %s 値の確かめ: ' % p + ' / '.join('%d %.2f・%.0f%%' % (y, np.median(G[y]), 100 * np.mean(M[y])) for y in sorted(G) if M[y])); return {y for y in G if M[y] and (np.median(G[y]) > .5 or np.mean(M[y]) < .85)}
BAD = {p: check(p) for p in TK}; print('  外す年:', {p: sorted(b) for p, b in BAD.items()})
S = collections.defaultdict(list); d = D(2012, 1, 1)   # S[(日の種類, 条件あり)] = [(日, 通貨, 9:55:00)]
while d <= LAST:
    if d.weekday() < 5:
        u = dt.datetime(d.year, d.month, d.day, 9, 55, tzinfo=JST).astimezone(U); kind = '甲' if L.is_gotobi(d) else '乙' if L.is_bizday(d) else '休'
        for p in TK:
            a, b, s = int(V[p][ix(u) - 25]), int(V[p][ix(u) - 1]), spx_up(d)
            if a >= 0 and b >= 0 and s is not None and d.year not in BAD[p]: S[(kind, b - a >= 2 or s)].append((d, p, ms(u)))
    d += DAY
def rows(X, n, offs): return [(d, p, k, w, w - 1 / PAY(p, n)) for d, p, z in X for k in offs for w in (down(p, z, k, n),) if w is not None]
def stat(R):
    if not R: return 0, 0, 0, float('nan'), float('nan')
    g = collections.defaultdict(list); [g[d].append(e) for d, _, _, _, e in R]; v = np.array([np.mean(x) for x in g.values()]); return sum(r[3] for r in R), len(R), len(v), 100 * v.mean(), v.mean() / (v.std(ddof=1) / len(v) ** .5) if len(v) > 2 else float('nan')
txt = lambda a: '%d/%d = %.1f%%(%d 日、日の平均 %+.1fpt、z %.2f)' % (a[0], a[1], 100 * a[0] / max(a[1], 1), a[2], a[3], a[4])
def show(nm, X, n, offs=OFF, judge=None):
    R = rows(X, n, offs)
    if not R: print(nm, '値なし'); return
    ln = '%d 秒' % n if n < 60 else '%d 分' % (n // 60); al = stat(R); ev = np.mean([r[3] * PAY(r[1], n) - 1 for r in R]); yr = {y: stat([r for r in R if r[0].year == y]) for y in sorted({r[0].year for r in R})}; print('\n%s・%s: %s | 1 本の期待値 %+.3f' % (nm, ln, txt(al), ev))
    each = [stat([r for r in R if r[2] == k]) for k in offs]; m = [100 * np.mean([r[4] for r in R if r[2] == k]) for k in offs]; print('   買う時刻: ' + ' '.join('%+d秒 %.1f%%' % (k, 100 * e[0] / max(e[1], 1)) for k, e in zip(offs, each))); print('   年(日の平均、pt): ' + ' '.join('%d %+.1f' % (y, a[3]) for y, a in yr.items()) + ' | 通貨: ' + ' '.join('%s %d/%d %.1f%%' % (p, a[0], a[1], 100 * a[0] / a[1]) for p in TK for a in (stat([r for r in R if r[1] == p]),) if a[1]))
    if judge:
        h = [stat([r for r in R if r[0].year <= 2022]), stat([r for r in R if r[0].year >= 2023])]; q = (all(a[3] >= 3 for a in (al, *h)), al[4] >= 3, all(x >= 0 for x in m), yr.get(judge, (0,) * 3 + (-9,))[3] >= 0, sum(a[3] >= 0 for a in yr.values()) >= .7 * len(yr)); near = all(a[3] >= 2 for a in (al, *h)) and al[4] >= 2.5
        print('   前半 %s\n   後半 %s\n   (a) %s (b) %s (c) %s (d) %s (e) %s → %s' % (txt(h[0]), txt(h[1]), *q, '合格(仮)' if all(q) else '惜しい' if near else '不合格'))
pick = lambda kind, cond, ps, y0, y1: [x for x in S[(kind, cond)] if x[1] in ps and y0 <= x[0].year <= y1]; new = lambda kind, cond: pick(kind, cond, CROSS, 2020, 2025) + pick(kind, cond, PAIRS, 2026, 2026)
print('\n===== 判定するセル')
for n in LEN: show('(甲) ゴトー日(EURJPY・GBPJPY 2020〜2025)', pick('甲', True, CROSS, 2020, 2025), n, judge=2025)
show('(乙) ゴトー日でない営業日(EURJPY・GBPJPY 2020〜2025 と 3 通貨の 2026)', new('乙', True), 15, judge=2026)
print('\n===== 並べるだけ')
for n in (30, 60): show('(乙)', new('乙', True), n)
for n in (15, 30): show('(乙) 条件の無い日', new('乙', False), n); show('日本の祝日・銀行の休み(条件あり)', new('休', True), n); show('日本の祝日・銀行の休み(条件なし)', new('休', False), n)
for n in LEN: show('(甲) 条件の無い日', pick('甲', False, CROSS, 2020, 2025), n)
for w in range(5): show('(乙) ' + '月火水木金'[w], [x for x in new('乙', True) if x[0].weekday() == w], 15)
for n in LEN: show('(甲) 2026 年の 3 通貨', pick('甲', True, PAIRS, 2026, 2026), n)
show('(乙) 2026 年の 3 通貨', pick('乙', True, PAIRS, 2026, 2026), 15)
for n in LEN: show('USDJPY 2012〜2025(見た値)(甲)', pick('甲', True, ('USDJPY',), 2012, 2025), n)
show('USDJPY 2012〜2025(見た値)(乙)', pick('乙', True, ('USDJPY',), 2012, 2025), 15)
print('\n1 秒ごと(−20〜0 秒の勝率): ')
for nm, X, ls in (('(甲) EURJPY・GBPJPY', pick('甲', True, CROSS, 2020, 2025), LEN), ('(乙)', new('乙', True), (15, 30))):
    for n in ls: R = rows(X, n, range(-20, 1)); print('  %s %d 秒: ' % (nm, n) + ' '.join('%d:%.1f' % (k, 100 * np.mean([r[3] for r in R if r[2] == k])) for k in range(-20, 1)))

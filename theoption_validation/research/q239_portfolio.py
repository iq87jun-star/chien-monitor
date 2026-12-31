#!/usr/bin/env python3
"""あとから足した比べ(登録の合否には使わない): 短期の脚を、いまのザオプションの全部の脚に足した時、同じ落ち込みで年の利益が何倍になるか。過去の勝率のまま / 2 年ごとの勝率を直近 3 年の勝率に合わせて減らした(増やした)場合。比だけを出す。
物差し = 通しの最大の落ち込み・13 週の塊を並べ替えた 1,000 本の中央値と 95%・大きいほうから 5 つの落ち込みの平均・1 年ごとの最大の落ち込みの平均・13 週ごとのぶれ・1 日のぶれ。通しの最大は 17 日間の 1 つの出来事なので、並べ替えの中央値とほぼ同じ値になる(別の証拠ではない)。
使い方: python3 -I -B q239_portfolio.py <全部の脚の 1 本ずつの csv(非公開。layer・group・day_index・stake_yen・win・payout_minus_1)> <q242_conflict.py の json> <q239_export_legs.py の json>"""
import sys, csv, json, collections, datetime as dt
import numpy as np
D = dt.date; A = D(2012, 1, 2); N = 5353; Y = N / 365.25; base = np.zeros(N); UNIT = None; W36 = (D(2023, 12, 22) - A).days
for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig')):
    if r['layer'] != '1': continue
    s = float(r['stake_yen']); base[int(r['day_index'])] += s * float(r['payout_minus_1']) if r['win'] == '1' else -s
    if r['group'].startswith('AUDJPY02'): UNIT = s
base /= UNIT; rng = np.random.default_rng(20261231)
def dd(x): c = np.cumsum(x, axis=-1); return (np.maximum(np.maximum.accumulate(c, axis=-1), 0) - c).max(axis=-1)
W = N // 7; nb = W // 13; st = rng.integers(0, W - 13 + 1, size=(1000, nb)); IX = (st[:, :, None] * 7 + np.arange(91)[None, None, :]).reshape(1000, -1)
def boot(x): q = dd(x[IX]); return np.median(q), np.percentile(q, 95)
b0 = (dd(base), *boot(base)); e0 = base.sum() / Y; L = {k: v for f in sys.argv[2:] for k, v in json.load(open(f)).items()}
def arr(S):
    a = np.zeros(N)
    for d, w, b in S:
        i = (D.fromisoformat(d) - A).days
        if 0 <= i < N: a[i] += b if w else -1
    return a
def shrink(S, target):
    """1 本ごとに勝ち負けを入れ替えて、2 年ごとの勝率を target に合わせる(同じ日の重なりはおおむね残る)。"""
    by = collections.defaultdict(list); [by[int(x[0][:4]) // 2].append(x) for x in S]; o = []
    for g in by.values():
        p = sum(x[1] for x in g) / len(g); u = rng.random(len(g))
        for x, r in zip(g, u): w = x[1]; w = (0 if r > target / p else 1) if (w and p > target) else (1 if r < (target - p) / (1 - p) else 0) if (not w and p < target) else w; o.append([x[0], w, x[2]])
    return o
print('いまの全部の脚: 最大の落ち込み %.1f、並べ替え 中央値 %.1f・95%% %.1f(単位 = 夜の AUDJPY 1 本の賭け金)' % b0)
def last3(S): z = [x for x in S if (D.fromisoformat(x[0]) - A).days >= W36]; return sum(x[1] for x in z) / len(z), len(z)
R = {k: last3(v)[0] for k, v in L.items()}; F1, F3, F5, U = (next(k for k in L if t in k) for t in ('直後の下 1分', '直後の下 3分', '直後の下 5分', '直前の上')); L1 = next(k for k in L if '16:02 1分' in k)
R = {k: last3(v)[0] for k, v in L.items()}
def tops(x, k=5):
    c = np.cumsum(x); u = np.maximum(np.maximum.accumulate(c), 0) - c; z = np.r_[np.flatnonzero(u == 0), len(x)]; return sorted((float(u[a:b].max()) for a, b in zip(z[:-1], z[1:]) if b - a > 1), reverse=True)[:k]
def meas(x): y = [x[int(k * 365.25):int((k + 1) * 365.25)] for k in range(14)]; q = x[:N // 91 * 91].reshape(-1, 91).sum(1); return np.array([dd(x), *boot(x), np.mean(tops(x)), np.mean([dd(v) for v in y]), q.std(), x.std()])
m0 = meas(base)
def comp(C, shr): a = sum(k * arr(shrink(L[c], R[c]) if shr else L[c]) for c, k in C); return np.r_[100 * a.sum() / Y / e0, (1 + a.sum() / Y / e0) * m0 / meas(base + a)]
def show(C):
    h = comp(C, False); q = np.median([comp(C, True) for _ in range(9)], axis=0); f = lambda v: '%+5.1f%% ' % v[0] + ' '.join('%.2f' % t for t in v[1:])
    print('%-74s 過去のまま %s | 直近 3 年の勝率 %s' % (' + '.join('%s ×%g' % x for x in C), f(h), f(q)))
print('列 = 足した利益 | 同じ落ち込み(ぶれ)での利益の比: 通しの最大・並べ替えの中央値・95%・上位 5 つの平均・1 年ごとの最大の平均・13 週のぶれ・1 日のぶれ')
for nm, S in L.items():
    print('%s: 全部 %.1f%%(%d)、直近 3 年 %.1f%%(%d)' % (nm, 100 * sum(x[1] for x in S) / len(S), len(S), 100 * R[nm], last3(S)[1]))
    for k in (.5, 1.0): show([(nm, k)])
U, F1, F3, L1 = (next(k for k in L if t in k) for t in ('直前の上', '直後の下 1分', '直後の下 3分', '16:02 1分')); print('== 組み合わせ')
for C in ([(U, .5), (F1, .5)], [(F1, .5), (F3, .5)], [(U, .5), (F1, .5), (F3, .5)], [(U, 1), (F1, 1)], [(L1, .5), (U, .5), (F1, .5)]): show(C)

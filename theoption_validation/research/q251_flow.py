#!/usr/bin/env python3
"""Q251: 急に大きく動いた直後の戻り(Q250、BTC・ETH)が、動いた時の出来高・売り買いの偏り・動き方・もう片方の銘柄・曜日で強まるか。登録文面(ideas.csv の Q251)どおり、計算は 1 回。
使い方: python3 -I -B q251_flow.py table <fetch_crypto.py の zip 置き場> <表 npz>   |   python3 -I -B q251_flow.py run <表 npz> <出力フォルダー>"""
import csv, datetime as dt, glob, io, json, os, sys, zipfile
import numpy as np
U = dt.timezone.utc; D = dt.date; T0 = int(dt.datetime(2017, 8, 1, tzinfo=U).timestamp()) // 60; T1 = int(dt.datetime(2026, 12, 1, tzinfo=U).timestamp()) // 60; N = T1 - T0; CO = ('BTC', 'ETH'); BE = 1 / 1.90
WIN = (5, 15); SZ = (90, 97, 99); LEN = (3, 5); D0 = D(2017, 8, 1); ND = 3420; SP = [((a - D0).days, (b - D0).days) for a, b in ((D(2018, 1, 1), D(2022, 1, 1)), (D(2022, 1, 1), D(2026, 12, 1)), (D(2023, 12, 1), D(2026, 12, 1)))]
KIND = {'出来高': ('少ない(下から 50% まで)', '中(50〜90%)', '多い(上位 10%)'), '売り買いの偏り': ('動きと逆', '動きと同じ・弱い', '動きと同じ・強い(上位 25%)'), '動き方': ('まっすぐ(0.8 以上)', 'ぎざぎざ(0.8 未満)'), '最後の 1 分': ('もう戻り始め', '半分未満', '半分以上'), 'もう片方': ('一緒に動いた', '片方だけ'), '曜日': ('平日', '土日')}
def table(src, out):
    R = {}
    for s in CO:
        o = np.full(N, -1, np.int64); c = o.copy(); q = np.zeros(N); b = np.zeros(N)
        for f in sorted(glob.glob(os.path.join(src, s + 'USDT-1m-*.zip'))):
            z = zipfile.ZipFile(f)
            for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), 'ascii')):
                if not r[0].isdigit() or int(r[8]) == 0: continue
                t = int(r[0]); t = t // 1000 if t > 10**14 else t; i = t // 60000 - T0; o[i], c[i], q[i], b[i] = round(float(r[1]) * 100), round(float(r[4]) * 100), float(r[7]), float(r[10])
        R.update({s + '_o': o, s + '_c': c, s + '_q': q, s + '_b': b}); print(s, '足', int((o >= 0).sum()), '売買代金の無い足', int(((o >= 0) & (q <= 0)).sum()), flush=True)
    np.savez(out, **R)
def value(o, c):
    has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; return v
def roll(x, W): s = np.r_[0.0, np.cumsum(x)]; r = np.zeros(len(x)); r[W:] = s[W:len(x)] - s[:len(x) - W]; return r   # t の直前 W 分(t−W〜t−1 に始まる足)の合計
def points(x, ok, day, pct):
    """区切りの日ごとに、直前の 20 日分(300 分以上ある日)の x の点。そろわない日は inf"""
    T = np.flatnonzero(ok); d = day[T]; a = x[T]; cut = np.flatnonzero(np.r_[True, d[1:] != d[:-1], True]); days = d[cut[:-1]]; q = np.flatnonzero(np.diff(cut) >= 300); P = np.full((len(pct), ND), np.inf)
    for i, y in enumerate(days):
        j = np.searchsorted(q, i)
        if j >= 20: P[:, y] = np.percentile(np.concatenate([a[cut[k]:cut[k + 1]] for k in q[j - 20:j]]), pct)
    return P
def greedy(t, L):
    k = []; nx = -1
    for i, x in enumerate(t.tolist()):
        if x >= nx: k.append(i); nx = x + L
    return np.array(k, np.int64)
def features(Z):
    n = len(Z['BTC_o']); t = np.arange(n); m = t % 1440; ses = (m >= 1380) | (m <= 1190); day = (t + 60) // 1440; F = {}
    for W in WIN:
        for p in CO:
            v = value(Z[p + '_o'], Z[p + '_c']); b = np.r_[np.full(W, -1), v[:-W]]; ok = ses & (v >= 0) & (b >= 0); r = np.zeros(n); r[ok] = np.log(v[ok] / b[ok]); q, tb = roll(Z[p + '_q'], W), roll(Z[p + '_b'], W); g = ok & (q > 0); im = np.zeros(n); im[g] = 2 * tb[g] / q[g] - 1; v1 = np.r_[-1, v[:-1]]; st = np.where((v >= 0) & (v1 >= 0), np.abs(v - v1), 0).astype(float); path = np.r_[np.zeros(W), (np.cumsum(st)[W:] - np.cumsum(st)[:-W])]
            pr = points(np.abs(r), ok, day, SZ); pq = points(q, g, day, (50, 90)); pi = points(np.abs(im), g, day, (75,)); F[(p, W)] = dict(v=v, ok=ok, g=g, r=r, q=q, im=im, path=path, mv=np.where(ok, v - b, 0), last=np.where(ok & (v1 >= 0), v - v1, 0), pr=pr[:, day], pq=pq[:, day], pi=pi[0][day])
    return F, day
def groups(F, p, W, k, day):
    """大きい動きの分と、向き、分け方ごとの組の番号(−1 = 決められない)"""
    f, h = F[(p, W)], F[(CO[1 - CO.index(p)], W)]; T = np.flatnonzero(f['ok'] & (np.abs(f['r']) >= f['pr'][k]) & (f['mv'] != 0)); s = np.sign(f['mv'][T]).astype(int); q, im = f['q'][T], f['im'][T] * s; g = f['g'][T] & np.isfinite(f['pq'][0][T]); G = {}
    G['出来高'] = np.where(~g, -1, np.where(q < f['pq'][0][T], 0, np.where(q < f['pq'][1][T], 1, 2))); G['売り買いの偏り'] = np.where(~g | ~np.isfinite(f['pi'][T]), -1, np.where(im < 0, 0, np.where(im < f['pi'][T], 1, 2)))
    e = np.abs(f['mv'][T]) / np.maximum(f['path'][T], 1); G['動き方'] = np.where(e >= .8, 0, 1); u = s * f['last'][T] / np.abs(f['mv'][T]); G['最後の 1 分'] = np.where(u < 0, 0, np.where(u < .5, 1, 2)); G['もう片方'] = np.where(~h['ok'][T] | ~np.isfinite(h['pr'][0][T]), -1, np.where((np.sign(h['mv'][T]) == s) & (np.abs(h['r'][T]) >= h['pr'][0][T]), 0, 1)); wd = (day[T] + D0.weekday()) % 7; G['曜日'] = np.where(wd < 5, 0, 1); return T, s, G
def count(v, day, T, s, L):
    """その組だけを順に買った時の、日ごとの (回数, 戻る側の勝ち, 1 分遅れの回数, 同 勝ち)"""
    vv = np.r_[v, np.full(20, -1)]; h = vv[T + L] >= 0; T, s = T[h], s[h]; k = greedy(T, L); T, s = T[k], s[k]; x = -s * (vv[T + L] - vv[T]) >= 1; a, b = vv[T + 1], vv[T + 1 + L]; g = (a >= 0) & (b >= 0); y = g & (-s * (b - a) >= 1); d = day[T]; return np.stack([np.bincount(d, w, minlength=ND)[:ND] for w in (np.ones(len(T)), x, g, y)])
def stat(A, B=None):
    o = []
    for a, b in SP:
        n, w, n1, w1 = A[:, a:b]; Nn, Ww = n.sum(), w.sum(); p = Ww / Nn if Nn else np.nan; e = w - .5 * n; r = [int(Nn), int(Ww), float(e.sum() / (e * e).sum() ** .5) if Nn else np.nan, float(w1.sum() / n1.sum()) if n1.sum() else np.nan]
        if B is not None:
            m, x = B[:2, a:b]; M = m.sum(); pr = x.sum() / M if M else np.nan; i = (w - p * n) / max(Nn, 1) - (x - pr * m) / max(M, 1); r += [float(p - pr), float((p - pr) / (i * i).sum() ** .5) if Nn and M else np.nan]
        o.append(r)
    return o
def run(f, out):
    Z = np.load(f); F, day = features(Z); C = {}; BASE = {}; DY = {}; NAME = ('BTC', 'ETH', '2 つ')
    for W in WIN:
        for k, sz in enumerate(SZ):
            E = {p: groups(F, p, W, k, day) for p in CO}
            for L in LEN:
                b = {p: count(F[(p, W)]['v'], day, E[p][0], E[p][1], L) for p in CO}; b['2 つ'] = b['BTC'] + b['ETH']
                for p in NAME: BASE[(p, W, sz, L)] = stat(b[p])
                for kd, gs in KIND.items():
                    for gi in range(len(gs)):
                        A = {}; B = {}
                        for p in CO: T, s, G = E[p]; v = F[(p, W)]['v']; i = G[kd] == gi; j = (G[kd] >= 0) & ~i; A[p] = count(v, day, T[i], s[i], L); B[p] = count(v, day, T[j], s[j], L)
                        A['2 つ'] = A['BTC'] + A['ETH']; B['2 つ'] = B['BTC'] + B['ETH']
                        for p in NAME: C[(p, W, sz, L, kd, gi)] = stat(A[p], B[p])
    P_ = []; pr = P_.append; pc = lambda r: '%.1f%%(%d)' % (100 * r[1] / r[0] if r[0] else float('nan'), r[0])
    def ok(k):
        a, b, c = C[k]; q = lambda x: x[1] / x[0] if x[0] else 0
        s1 = a[0] >= 1000 and q(a) >= BE + .03 and a[4] >= .015 and a[5] >= 3; s2 = s1 and b[0] >= 1000 and q(b) >= BE + .03 and b[4] >= .01 and b[5] >= 2 and q(c) >= BE + .02; both = all(C[(p,) + k[1:]][i][4] > 0 for p in CO for i in (0, 1)); return s1, s2, s2 and both, s2 and both and a[3] >= BE + .015 and b[3] >= BE + .015
    line = lambda k: '%s 窓%d 上位%d%% %d分 %s: %s | %s | 残りとの差 %s | 1 分遅れ %s' % (k[0], k[1], 100 - k[2], k[3], k[4], KIND[k[4]][k[5]], ' → '.join(pc(r) for r in C[k]), ' → '.join('%+.1f(z %.1f)' % (100 * r[4], r[5]) for r in C[k]), '/'.join('%.1f' % (100 * r[3]) for r in C[k]))
    R = {k: ok(k) for k in C if k[0] == '2 つ'}; pr('2 つまとめのセル %d、見つける期間 %d → 答え合わせ %d → BTC・ETH の両方で差がプラス %d → 1 分遅れ %d' % (len(R), *(sum(r[i] for r in R.values()) for i in range(4)))); pr('== 土台(条件なし)'); [pr('  %s 窓%d 上位%d%% %d分 | %s | 1 分遅れ %s' % (k[0], k[1], 100 - k[2], k[3], ' → '.join(pc(r) for r in b), '/'.join('%.1f' % (100 * r[3]) for r in b))) for k, b in BASE.items()]
    for i, t in ((3, '== 全部通過'), (1, '== 答え合わせまで通過(上を除く)'), (0, '== 見つける期間だけ通過')): pr(t); [pr('  ' + line(k)) for k in R if R[k][i] and not (i < 3 and R[k][3]) and not (i == 0 and R[k][1])]
    pr('== 全部のセル(2 つまとめ、上位 3%)'); [pr('  ' + line(k)) for k in R if k[2] == 97]
    pr('== 合わせ技(見つける期間だけで選んだ 2 種類)')
    for W, L in ((5, 3), (15, 5)):
        c = sorted(((C[('2 つ', W, 97, L, kd, gi)][0][5], kd, gi) for kd, gs in KIND.items() for gi in range(len(gs)) if C[('2 つ', W, 97, L, kd, gi)][0][0] >= 1000), reverse=True); a = c[0]; b = next(x for x in c if x[1] != a[1]); M = 0
        for p in CO: T, s, G = groups(F, p, W, 1, day); i = (G[a[1]] == a[2]) & (G[b[1]] == b[2]); M = M + count(F[(p, W)]['v'], day, T[i], s[i], L)
        r = stat(M); g = r[1][0] >= 500 and r[1][1] / r[1][0] >= BE + .05 and r[1][2] >= 4; pr('  窓%d 上位3%% %d分: %s=%s × %s=%s | %s | z %s | 1 分遅れ %s | %s' % (W, L, a[1], KIND[a[1]][a[2]], b[1], KIND[b[1]][b[2]], ' → '.join(pc(x) for x in r), '/'.join('%.1f' % x[2] for x in r), '/'.join('%.1f' % (100 * x[3]) for x in r), '合格' if g else '不合格'))
    t = '\n'.join(P_); print(t); os.makedirs(out, exist_ok=True); open(os.path.join(out, 'q251_out.txt'), 'w', encoding='utf-8').write(t + '\n'); json.dump({'|'.join(map(str, k)): v for k, v in C.items()}, open(os.path.join(out, 'q251_cells.json'), 'w'), ensure_ascii=False)
if __name__ == '__main__': (table if sys.argv[1] == 'table' else run)(*sys.argv[2:4])

#!/usr/bin/env python3
"""Q286・Q288 が通った後の手順(登録の「その後」): いまのザオプションの本番の脚との相関と、全体に入れた時の比べ。登録の合否には使わない。金額は画面にだけ出し、README には比だけを書く。

使い方: python3 -I -B q286_add_to_live.py <全部の脚の 1 本ずつの csv(非公開。Q231 と同じ表)> <Q286 の引数 6 つ> <Q288 の引数 2 つ(毎秒の窓、to_live.py のある場所)> [経路の本数。既定 40000]
土台の決まり(半分にする線、大きさ 1.000 と 1.664、仲値は据え置き、13 週のかたまり 4 つで 1 年)は q258_add_to_live.py と同じ。
"""
import sys, os, io, csv, contextlib, datetime as dt
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); A = sys.argv[1:]; sys.path.insert(0, H)
import numpy as np
def load(name, argv, cut):
    """登録の計算のプログラムを、cut の行の手前まで読み込む(形と日の決まりを二重に書かないため)"""
    src = open(os.path.join(H, name), encoding='utf-8').read(); g = {'__name__': 'x', '__file__': os.path.join(H, name)}; keep = sys.argv; sys.argv = [name] + argv
    with contextlib.redirect_stdout(io.StringIO()): exec(compile(src[:src.index(cut)], name, 'exec'), g)
    sys.argv = keep; return g
D = dt.date; A0 = D(2012, 1, 2); N = 5353; YR = N / 365.25; H0, R0 = 163200., 81600.; NP = int(A[9]) if len(A) > 9 else 40000
B = [r for r in csv.DictReader(open(A[0], encoding='utf-8-sig')) if r['layer'] == '1']
day = np.array([int(r['day_index']) for r in B]); st = np.array([float(r['stake_yen']) for r in B]); win = np.array([int(r['win']) for r in B]); pay = np.array([float(r['payout_minus_1']) for r in B]); grp = np.array([r['group'] for r in B]); nk = grp == '仲値'
UNIT = float(np.median(st[nk])); pre = np.isin(grp, ('月末 USDCHF', '月末の直前 3')); post = grp == '月末の直後'; ONE = float(np.median(st[grp == '月末の直前 3']))
HOLES = [(D(2023, 7, 3), D(2023, 7, 7)), (D(2024, 8, 26), D(2024, 8, 30)), (D(2024, 12, 16), D(2025, 1, 10)), (D(2025, 6, 23), D(2025, 6, 27)), (D(2025, 7, 14), D(2025, 7, 25)), (D(2026, 5, 4), D(2026, 8, 7))]   # 土台に値が無い期間(追補406)は、足す脚も数えない
ok = lambda d: 0 <= (d - A0).days < N and not any(a <= d <= b for a, b in HOLES)
G6 = load('q286_month_end_yen.py', A[1:7], "f = lambda S:"); G8 = load('q288_fix_crowd.py', [A[1], A[7], A[8]], "f = lambda R:")
YEN = [((d - A0).days, p, w) for p in ('GBPJPY', 'CHFJPY') for d, w in G6['leg']([x for x in G6['ME'] if ok(x)], pairs=(p,))]
FIX = [((d - A0).days, p, w) for d, p, w in G8['S'] if G8['grp'](d) == '15・20・25' and ok(d)]
ar = lambda R: (np.array([r[0] for r in R]), np.array([bool(r[2]) for r in R])); yi, yw = ar(YEN); fi, fw = ar(FIX)
bc = lambda i, v: np.bincount(i, weights=v, minlength=N)
pnl = lambda m, s=None, w=None: bc(day[m], np.where((win == 1 if w is None else w)[m], (st if s is None else s)[m] * pay[m], -(st if s is None else s)[m]))
print('土台 %d 本。月末の円: %d 夜・%d 本、勝ち %d(%.1f%%)。仲値の前の上(15・20・25 日): %d 日・%d 本、勝ち %d(%.1f%%)' % (len(B), len(set(yi)), len(yi), yw.sum(), 100 * yw.mean(), len(set(fi)), len(fi), fw.sum(), 100 * fw.mean()))
print('\n== (1) 相関')
c = lambda a, b: np.corrcoef(a, b)[0, 1]; ny = bc(yi, np.where(yw, .9, -1.)); mo = lambda x: np.array([x[[(D(y, m, 1) - A0).days if (y, m) != (2012, 1) else 0][0]:(D(y + m // 12, m % 12 + 1, 1) - A0).days].sum() for y in range(2012, 2027) for m in range(1, 13) if (D(y + m // 12, m % 12 + 1, 1) - A0).days <= N])
base = {'直前の 4 本': pnl(pre), '直後の 5 本': pnl(post), '直前 + 直後': pnl(pre | post), '全部の脚': pnl(np.ones(len(B), bool)), '月末のほかの脚': pnl(~(pre | post))}; nz = np.unique(yi)
for k, x in base.items(): print('  月末の円 × %-10s 月ごと %+.2f(%d か月)| 買った夜だけ %+.2f(%d 夜)' % (k, c(mo(ny), mo(x)), len(mo(x)), c(ny[nz], x[nz]), len(nz)))
q = base['直前の 4 本'][nz]; a = ny[nz]; print('  同じ夜: 直前 4 本が勝ち越し %d 夜のうち 円も勝ち越し %d、直前 4 本が負け越し %d 夜のうち 円が勝ち越し %d、直前の脚が無い夜 %d' % ((q > 0).sum(), ((q > 0) & (a > 0)).sum(), (q < 0).sum(), ((q < 0) & (a > 0)).sum(), (q == 0).sum()))
nf = bc(fi, np.where(fw, .9, -1.)); fz = np.unique(fi); x = pnl(nk); s_ = x[fz] != 0; print('  仲値の前の上 × 同じ日の仲値の下: 日ごと %+.2f(%d 日)、全部の脚と月ごと %+.2f' % (c(nf[fz][s_], x[fz][s_]), s_.sum(), c(mo(nf), mo(base['全部の脚']))))
u = nf[fz][s_]; v = x[fz][s_]; print('  前の上が勝ち越した日の、仲値の下の勝ち越し %.0f%%(%d 日)、負け越した日の %.0f%%(%d 日)' % (100 * (v[u > 0] > 0).mean(), (u > 0).sum(), 100 * (v[u < 0] > 0).mean(), (u < 0).sum()))
print('\n== (2) 全体に入れた比べ(万円。かっこは土台との比)')
cnt = np.bincount(yi, minlength=N); tot = bc(day[pre], st[pre]); num = np.bincount(day[pre], minlength=N); share = np.where(cnt > 0, tot / np.maximum(num + cnt, 1), 0)      # 分ける形 = その夜の直前の脚の合計額を、円の 2 本も入れた本数で等分する(直前の脚の無い夜は買わない)
split = np.where(pre & (cnt[day] > 0), share[day], st)
CASES = [('土台', 0, 0, 0), ('月末の円を分ける', 1, 0, 0), ('月末の円を足す', 0, 1, 0), ('仲値の前の上 ×0.5', 0, 0, .5), ('仲値の前の上 ×1', 0, 0, 1.)]
def total(case, b, w, y, f):
    """1 日ごとの損益。w・y・f = 土台・月末の円・仲値の前の上の勝ち負け"""
    _, sp, ad, k = case; s = split if sp else st; x = pnl(~nk, s, w) * b + pnl(nk, s, w)
    if sp: x = x + bc(yi, np.where(y, .9, -1.) * share[yi]) * b
    if ad: x = x + bc(yi, np.where(y, .9, -1.) * ONE) * b
    return x + bc(fi, np.where(f, .9, -1.) * UNIT * k) if k else x
def rule(X, m):
    cum = np.zeros(X.shape[0]); pk = cum.copy(); half = np.zeros(X.shape[0], bool); c = cum.copy(); p2 = cum.copy(); dd = cum.copy()
    for t in range(X.shape[1]):
        x = X[:, t]; c += np.where(half, .5 * x, x); p2 = np.maximum(p2, c); dd = np.maximum(dd, p2 - c); cum += x; pk = np.maximum(pk, cum); g = pk - cum; half = np.where(g > H0 * m, True, np.where(g <= R0 * m, False, half))
    return c, dd
for b in (1., 1.664):
    for k in CASES:
        c_, d_ = (float(v[0]) for v in rule(total(k, b, win == 1, yw, fw)[None], b)); z = (c_, d_) if k[0] == '土台' else z; print('  過去の並び 大きさ %.3f %-10s 年 %.1f(%.3f)、最大の落ち込み %.1f(%.3f)' % (b, k[0], c_ / YR / 1e4, c_ / z[0], d_ / 1e4, d_ / z[1]))
def sim(low, ylow, flow, b, seed=286):
    """1 年の経路。low・ylow・flow = 勝率を下げる幅(土台・月末の円・仲値の前の上、割合)"""
    r = np.random.default_rng(seed); W = N // 7; G = 400; out = {k[0]: ([], []) for k in CASES}; only = [[], []]
    for _ in range(G):
        ix = (r.integers(0, W - 12, size=(NP // G, 4))[:, :, None] * 7 + np.arange(91)[None, None, :]).reshape(NP // G, -1); w = (win == 1) & ~(r.random(len(win)) < low / win.mean()); y = yw & ~(r.random(len(yw)) < ylow / yw.mean()); f = fw & ~(r.random(len(fw)) < flow / fw.mean())
        for k in CASES: c, d = rule(total(k, b, w, y, f)[ix], b); out[k[0]][0].append(c); out[k[0]][1].append(d)
        only[0].append(bc(yi, np.where(y, .9, -1.))[ix].sum(1)); only[1].append(bc(fi, np.where(f, .9, -1.))[ix].sum(1))
    return {k: [np.concatenate(v) / 1e4 for v in o] for k, o in out.items()}, [np.concatenate(v) for v in only]
YP, FP = yw.mean(), fw.mean(); W = [('過去のまま', 0, 0, 0), ('土台 −3pt・月末の円 60%・仲値の前の上 57%', .03, YP - .60, FP - .57), ('土台 −3pt・月末の円 57%・仲値の前の上 55%', .03, YP - .57, FP - .55)]
for nm, lo, yl, fl in W:
    for b in (1., 1.664):
        o, only = sim(lo, yl, fl, b); m0, q0 = np.median(o['土台'][0]), np.percentile(o['土台'][1], 95); print('  -- 1 年の経路(%s)大きさ %.3f' % (nm, b))
        for k, (c, d) in o.items(): m, q = np.median(c), np.percentile(d, 95); print('    %-10s 利益の真ん中 %.1f(%.3f)、10%% 点 %.1f | 落ち込みの 95%% 点 %.1f(%.3f) | 同じ落ち込みでの利益の比 %.3f' % (k, m, m / m0, np.percentile(c, 10), q, q / q0, m / m0 * q0 / q))
    for n, v in zip(('月末の円', '仲値の前の上'), only): print('    %sだけ(賭け金の何本ぶん。1 年): 10%% %+.1f・真ん中 %+.1f・90%% %+.1f、負ける年 %.0f%%' % (n, *np.percentile(v, (10, 50, 90)), 100 * (v < 0).mean()))

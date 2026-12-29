"""Q230: ザオプションと Deriv に割合をつけ、全体の最大の落ち込みを TARGET 円にそろえた時の比べ(診断。登録文 = ideas.csv の Q230)。引数は q229 と同じ(now = ザオプションを今の配分)。金額は画面と出力 json にだけ出す。"""
import os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "q229_all_planned_portfolio.py"), encoding="utf-8").read()
exec(src[:src.index('\nR = {"bets"')])
TARGET = 500000.0; T1 = L == 1; DS = {"7 本": L == 2, "3 種": (L > 1) & (L < 5)}
def ser(win, sel): v = np.where(win, ST * PY, -ST); return np.bincount(I[sel], v[sel], N)
def dds(X): c = np.cumsum(X, axis=1); c = np.concatenate([np.zeros((len(X), 1)), c], axis=1); return (np.maximum.accumulate(c, 1) - c).max(1)
def rules(X):      # 行ごとに決まりを当てる
    n = len(X); c = np.zeros(n); pk = np.zeros(n); h = np.zeros(n, bool); O = np.empty_like(X)
    for i in range(X.shape[1]): v = X[:, i]; O[:, i] = np.where(h, .5 * v, v); c += v; pk = np.maximum(pk, c); q = pk - c; h = np.where(q > HALF, True, np.where(q <= REST, False, h))
    return O
W = N // 7; wk = 13; rng = np.random.default_rng(230); IDX = np.stack([np.concatenate([np.arange(a * 7, (a + wk) * 7) for a in r]) for r in rng.integers(0, W - wk + 1, size=(1000, W // wk))])
def cutwin(pt, g):
    p = np.zeros(len(WN))
    for s in np.unique(L): m = L == s; p[m] = pt / WN[m].mean()
    return WN & (g.random(len(WN)) >= p)
UT = ser(WN, T1); UTr = rule(UT); UD = {k: ser(WN, m) for k, m in DS.items()}
B_T = rules(UT[IDX]); B_D = {k: v[IDX] for k, v in UD.items()}
SIM = {}
for pt in (2, 3):
    g = np.random.default_rng(100 + pt); ws = [cutwin(pt / 100, g) for _ in range(100)]
    SIM[pt] = (rules(np.stack([ser(w, T1) for w in ws])), {k: np.stack([ser(w, m) for w in ws]) for k, m in DS.items()}, np.stack([ser(w, T1) for w in ws]))
ONE = np.random.default_rng(7).integers(0, W - wk + 1, size=(4000, 4)); WHO = np.arange(4000) % 100; IY = np.stack([np.concatenate([np.arange(a * 7, (a + wk) * 7) for a in r]) for r in ONE])
def split(kind, share):
    d1, d2 = dd(UTr), dd(UD[kind]); a, b = (1 - share) / d1, share / d2; k = TARGET / dd(a * UTr + b * UD[kind]); return a * k, b * k
OUTR = []
print("ザオプション =", "今の配分(1.34 の何倍か)" if NOW else "年始の配分(2.23 と仲値 1.34 の何倍か)", "/ 金額は万円")
for kind in DS:
    for sh in (0, .1, .2, .3, .4, .5, .6, 1.0):
        if sh == 0 and kind == "3 種": continue
        a, b = split(kind, sh); x = a * UTr + b * UD[kind]; yT, yD = a * UTr.sum() / YR, b * UD[kind].sum() / YR
        bt = dds(a * B_T + b * B_D[kind]); f = lambda q: np.percentile(q, 95)
        r = dict(kind=kind, share=sh, a=a, usd=28 * b, year=x.sum() / YR, yT=yT, yD=yD, dd95=f(bt), T95=f(dds(a * B_T)), D95=f(dds(b * B_D[kind])))
        for pt in (2, 3):
            X = a * SIM[pt][0] + b * SIM[pt][1][kind]; r["y%d" % pt] = np.median(X.sum(1)) / YR; r["dd%d" % pt] = np.median(dds(X)); r["yT%d" % pt] = np.median(a * SIM[pt][0].sum(1)) / YR; r["yD%d" % pt] = np.median(b * SIM[pt][1][kind].sum(1)) / YR
        Z = (a * np.take_along_axis(SIM[3][0][WHO], IY, 1) + b * np.take_along_axis(SIM[3][1][kind][WHO], IY, 1)).sum(1); r["one"] = [float(v) for v in np.percentile(Z, [10, 50, 90])]; r["neg"] = float((Z < 0).mean())
        mo = collections.defaultdict(float)
        for d_, v in zip(days, x): mo[(d_.year, d_.month)] += v
        r["wm"] = min(mo.values()); r["wd"] = x.min(); r["p23"] = x[SI[2023]:].sum() / ((N - SI[2023]) / 365.25)
        sb = np.bincount(I[T1], ST[T1], N) * a; sd = np.bincount(I[DS[kind]], ST[DS[kind]], N) * b; r["mxT"], r["mxD"] = np.percentile(sb[sb > 0], 99) if a else 0, np.percentile(sd[sd > 0], 99) if b else 0
        OUTR.append({k: (float(v) if isinstance(v, (float, np.floating)) else v) for k, v in r.items()}); m = 1e4
        print("%s Deriv %3.0f%% | 倍 %.2f・%4.1f USD | 年 %.0f(ザ %.0f デ %.0f、2023〜 %.0f)| −2pt 年 %.0f DD %.0f | −3pt 年 %.0f(ザ %.0f デ %.0f)DD %.0f | DD95 %.0f(ザ %.0f デ %.0f)| 1 年 −3pt %.0f/%.0f/%.0f 負け %.0f%% | 最悪 日 %.0f 月 %.0f | 1 日の賭け ザ %.0f デ %.0f" % (kind, 100 * sh, a, 28 * b, r["year"] / m, yT / m, yD / m, r["p23"] / m, r["y2"] / m, r["dd2"] / m, r["y3"] / m, r["yT3"] / m, r["yD3"] / m, r["dd3"] / m, r["dd95"] / m, r["T95"] / m, r["D95"] / m, *[v / m for v in r["one"]], 100 * r["neg"], r["wd"] / m, r["wm"] / m, r["mxT"] / m, r["mxD"] / m))
json.dump(OUTR, open(OUT, "w"), ensure_ascii=False, indent=1)

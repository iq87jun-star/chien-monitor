"""Q229 の続き(並べるだけ): 採用予定のものを 1 つずつ単独で、過去の最大の落ち込みが 30 万円になる大きさにした比べ。引数は q229 と同じ(最後の now で、ザオプションを今の配分に)。金額は画面にだけ出す。"""
import os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "q229_all_planned_portfolio.py"), encoding="utf-8").read()
exec(src[:src.index('\nR = {"bets"')])
def ser(win, sel): v = np.where(win, ST * PY, -ST); return np.bincount(I[sel], v[sel], N)
def form(win, sel, ru): x = ser(win, sel); return rule(x) if ru else x
def bt(x, ru, n=1000, wk=13):
    rng = np.random.default_rng(229); W = N // 7; o = []
    for r in rng.integers(0, W - wk + 1, size=(n, W // wk)): k = np.concatenate([np.arange(a * 7, (a + wk) * 7) for a in r]); y = x[k]; o.append(dd(rule(y) if ru else y))
    return np.percentile(o, 95)
night = np.isin(GR, ["USDJPY", "AUDJPY02 下げた日", "EU00", "EU02", "EU05", "GB00", "GB02", "GB05"]); me = np.array(["月末" in g for g in GR])
F = [("ザオプション全体", L == 1, True), ("Deriv 7 本", L == 2, False), ("ロール 7 通貨", L == 3, False), ("仲値 Deriv 16 分", L == 4, False), ("月曜 AUDUSD", L == 5, False), ("Deriv 全部(7 本+ロール+16 分)", (L > 1) & (L < 5), False)]
if not NOW: F += [("[内訳] ザ・夜の脚", (L == 1) & night, False), ("[内訳] ザ・仲値", (L == 1) & (GR == "仲値"), False), ("[内訳] ザ・月末", (L == 1) & me, False), ("[内訳] ザ・EURAUD", GR == "EURAUD", False)]
K = {}
for nm, sel, ru in F:
    x = form(WN, sel, ru); D = dd(x); k = 3e5 / D; y = x.sum() / YR; K[nm] = k * x; r = []
    for pt in (.02, .03, .05):
        rng = np.random.default_rng(int(pt * 1000)); a = []
        for _ in range(100): z = form(WN & (rng.random(len(WN)) >= pt / WN[sel].mean()), sel, ru); a.append(z.sum() / YR * 3e5 / dd(z))
        r.append(np.median(a))
    n = int(sel.sum()); ys = collections.defaultdict(float)
    for d_, v in zip(days, k * x): ys[d_.year] += v
    b = bt(ser(WN, sel), ru); be = 1 / (1 + np.average(PY[sel], weights=ST[sel])); s23 = SI[2023]
    print("%-22s 本/年 %4.0f 勝率 %.1f%%(分岐 %.1f%%)予定の額の落ち込み %.1f 倍率 %.2f 最頻の 1 本 %.0f 円 | 年 %.0f(2023〜 %.0f)| −2/−3/−5pt %.0f/%.0f/%.0f | 95%%点でそろえた年 %.0f | 負けの年 %d/15 最悪の日 %.1f" % (nm, n / YR, 100 * WN[sel].mean(), 100 * be, M(D) if 'M' in globals() else D / 1e4, k, k * np.median(ST[sel]), k * y / 1e4, k * x[s23:].sum() / ((N - s23) / 365.25) / 1e4, r[0] / 1e4, r[1] / 1e4, r[2] / 1e4, y * 3e5 / b / 1e4, sum(v < 0 for v in ys.values()), k * x.min() / 1e4))
a = K["ザオプション全体"]; b = K["Deriv 7 本"]; c = a + b; print("ザオプション 30 万 + Deriv 7 本 30 万 を同時: 年 %.0f 落ち込み %.1f 日の相関 %.2f" % (c.sum() / YR / 1e4, dd(c) / 1e4, np.corrcoef(a, b)[0, 1]))
c = sum(K[f[0]] for f in F[:5]); print("5 つを全部それぞれ 30 万で同時: 年 %.0f 落ち込み %.1f" % (c.sum() / YR / 1e4, dd(c) / 1e4))

"""D4: 手法の抽出 → ケリーで配分 → 国内 / 海外口座の倍率(事前登録 = D4_portfolio_kelly.md §0)。
使い方: python3 -I portfolio_kelly.py <data_dukascopy> <data_ext>   (先に mon4_domestic_backtest.py を実行して results/mon4_domestic_shots.csv を作る)
"""
import sys, os, json, math, collections, datetime as dt
import numpy as np, pandas as pd
from scipy.optimize import minimize

HERE = os.path.dirname(os.path.abspath(__file__)); D, X = sys.argv[1], sys.argv[2]
P0, P1, HALF = pd.Timestamp("2016-11-01"), pd.Timestamp("2026-08-31"), pd.Timestamp("2021-08-01")
PIP = 0.01
COST = {"国内": dict(USDJPY=0.4, EURJPY=0.6, GBPJPY=1.1, AUDJPY=0.8, AUDJPY_N=1.2, USDJPY_N=0.4, IDX=3e-4),
        "海外": dict(USDJPY=1.3, EURJPY=1.6, GBPJPY=2.2, AUDJPY=2.0, AUDJPY_N=2.5, USDJPY_N=1.3, IDX=4e-4)}
W4 = {"GBPJPY": 0.260, "EURJPY": 0.266, "AUDJPY": 0.215, "USDJPY": 0.258}
rng = np.random.default_rng(4)

def hourly(sym):
    b = pd.read_csv(f"{D}/{sym}_hour.csv.gz", parse_dates=["timestamp"]).set_index("timestamp"); b = b[b.volume > 0]
    fa = f"{D}/{sym}_hour_ask.csv.gz"
    if os.path.exists(fa):
        a = pd.read_csv(fa, parse_dates=["timestamp"]).set_index("timestamp").reindex(b.index)
        for c in ("open", "high", "low", "close"): b[c] = ((b[c] + a[c]) / 2).fillna(b[c])
    return b
DAYCLOSE = {s: pd.read_csv(f"{D}/{s}_day.csv", parse_dates=["timestamp"]).set_index("timestamp").close for s in ("USDJPY", "EURJPY", "GBPJPY")}

# ---- 各手法の取引(date = 損益を付ける日、ret = 建玉 1 倍あたりのリターン、worst = 保有中の最悪の含み)----
def m4(acc):
    S = pd.read_csv(f"{HERE}/results/mon4_domestic_shots.csv", parse_dates=["monday"])
    c = S.sym.map({k: COST[acc][k] for k in W4}) * PIP / S.entry
    w = S.sym.map(W4) / 4 * S.f
    g = pd.DataFrame({"date": S.monday, "ret": (S.ret - c) * w, "worst": (S.worst - c) * w}).groupby("date").sum()
    return g
def nk(acc):
    rows = json.load(open(f"{HERE}/data/nakane_margin_10y.json")); out = collections.defaultdict(float)
    for leg, d, *_r, m in rows:
        p = leg.split("_")[0]
        if p not in ("USDJPY", "EURJPY", "GBPJPY") or m is None: continue
        t = pd.Timestamp(d); px = DAYCLOSE[p][DAYCLOSE[p].index < t]
        if not len(px): continue
        out[t] += (m - COST[acc][p]) * PIP / px.iloc[-1] / 3
    g = pd.DataFrame({"ret": pd.Series(out)}); g["worst"] = g.ret.clip(upper=0); g.index.name = "date"; return g
def night_rebound(sym, key, acc):
    m = hourly(sym); out = {}
    for day in pd.date_range(P0, P1):
        if day.weekday() > 3: continue
        t0, tb, t1 = day + pd.Timedelta(hours=17), day + pd.Timedelta(hours=13), day + pd.Timedelta(hours=20)
        if t0 not in m.index or tb not in m.index or t1 not in m.index: continue
        e = m.at[t0, "open"]
        if not e < m.at[tb, "open"]: continue
        x = m.at[t1, "close"]; lo = m.loc[t0:t1, "low"].min()
        c = COST[acc][key] * PIP / e
        out[day] = ((x - e) / e - c, (lo - e) / e - c)
    g = pd.DataFrame(out, index=["ret", "worst"]).T; g.index.name = "date"; return g
def ni(acc):
    V = pd.read_csv(f"{X}/VIX_History.csv"); V["d"] = pd.to_datetime(V.DATE, format="%m/%d/%Y"); v = V.set_index("d").CLOSE.astype(float)
    IDX = {s: hourly(s) for s in ("US500", "NAS100", "US30", "UK100", "JP225")}; out = {}
    for mon in pd.date_range(P0, P1, freq="W-MON"):
        pv = v[v.index < mon]
        if not len(pv) or (mon - pv.index[-1]).days > 4: continue
        vix = pv.iloc[-1]
        if vix <= 25: continue
        mult = 2.0 if vix > 30 else 1.0; t0, t1 = mon + pd.Timedelta(hours=20), mon + pd.Timedelta(hours=37)
        rr, ww = [], []
        for s, m in IDX.items():
            if t0 in m.index and t1 in m.index:
                e = m.at[t0, "open"]; rr.append((m.at[t1, "open"] - e) / e - COST[acc]["IDX"]); ww.append((m.loc[t0:t1, "low"].min() - e) / e - COST[acc]["IDX"])
        if rr: out[mon] = (mult * np.mean(rr), mult * np.mean(ww))
    g = pd.DataFrame(out, index=["ret", "worst"]).T; g.index.name = "date"; return g

def screen(name, g):
    r = g.ret[(g.index >= P0) & (g.index <= P1)]
    a, b = r[r.index < HALF], r[r.index >= HALF]
    yr = r.groupby(r.index.year).sum(); full = [y for y in yr.index if 2017 <= y <= 2025] + [2026]
    pos = sum(yr.get(y, 0) > 0 for y in full); need = math.ceil(0.7 * len(full))
    last = r[r.index >= P1 - pd.Timedelta(days=365)].sum()
    t = r.mean() / r.std() * math.sqrt(len(r))
    ok = dict(a=r.mean() > 0 and a.mean() > 0 and b.mean() > 0, b=pos >= need, c=t >= 2.5, d=last >= 0)
    print(f"{name}: 回数 {len(r)} 平均 {r.mean()*1e4:+.2f} bps(前半 {a.mean()*1e4:+.2f} / 後半 {b.mean()*1e4:+.2f})t {t:.2f} プラスの年 {pos}/{len(full)} 直近 12 か月 {last*1e4:+.0f} bps → {'合格' if all(ok.values()) else '不合格 ' + str([k for k,v in ok.items() if not v])}")
    print("     年別(bps): " + " ".join(f"{str(y)[2:]}:{yr.get(y,0)*1e4:+.0f}" for y in sorted(yr.index)))
    return all(ok.values())

STRATS = {"M4 月曜の円クロス": m4, "NK 仲値の売り": nk, "NI 荒れた週の夜の指数": ni,
          "AJ AUDJPY 深夜の戻り": lambda acc: night_rebound("AUDJPY", "AUDJPY_N", acc), "UJ USDJPY 深夜の戻り": lambda acc: night_rebound("USDJPY", "USDJPY_N", acc)}
FX = {"M4 月曜の円クロス": True, "NK 仲値の売り": True, "NI 荒れた週の夜の指数": False, "AJ AUDJPY 深夜の戻り": True, "UJ USDJPY 深夜の戻り": True}
PEAK = {"NI 荒れた週の夜の指数": 2.0}   # 同時の建玉(建玉 1 倍あたり)。VIX > 30 の週は 2 倍

def matrix(acc, names):
    G = {n: STRATS[n](acc) for n in names}
    idx = sorted(set().union(*[g.index for g in G.values()])); idx = [d for d in idx if P0 <= d <= P1]
    R = pd.DataFrame({n: G[n].ret.reindex(idx).fillna(0.0) for n in names}, index=pd.DatetimeIndex(idx))
    Wst = pd.DataFrame({n: G[n].worst.reindex(idx).fillna(0.0) for n in names}, index=pd.DatetimeIndex(idx))
    return R, Wst
def kelly(R):
    A = R.values; n = A.shape[1]
    f = lambda w: -np.mean(np.log1p(np.clip(A @ w, -0.999999, None)))
    best = None
    for s in (1.0, 5.0, 20.0, 60.0):
        r = minimize(f, np.full(n, s), bounds=[(0, 500)] * n, method="L-BFGS-B")
        if best is None or r.fun < best.fun: best = r
    return best.x
def dom_effective(R, Wst, names, w):
    """国内の同時の建玉の制約を日ごとに当てた損益。
    - M4(月曜 13 時〜火曜 19 時 JST)と NK(ゴトー日 09:55〜10:05)が重なるのは火曜のゴトー日だけ → その日は NK を min(w_NK, 20 − w_M4) に削る。
    - NI(火曜 05〜22 時 JST)は M4 と必ず重なる → 証拠金 w_M4 ÷ 25 + 2 × w_NI ÷ 10 ≤ 0.8 を重みの段階で満たす。"""
    i = {n.split()[0]: k for k, n in enumerate(names)}; W = np.tile(w, (len(R), 1))
    if "M4" in i and "NK" in i:
        m4d = set(R.index[R.iloc[:, i["M4"]] != 0]); tue = np.array([(d.weekday() == 1 and (d - pd.Timedelta(days=1)) in m4d) for d in R.index])
        W[tue, i["NK"]] = np.minimum(w[i["NK"]], max(20 - w[i["M4"]], 0))
    d = (R.values * W).sum(axis=1); wo = (Wst.values * W).sum(axis=1)
    return d, wo
def margin_used(names, w):
    i = {n.split()[0]: k for k, n in enumerate(names)}
    return (w[i["M4"]] if "M4" in i else 0) / 25 + (2 * w[i["NI"]] if "NI" in i else 0) / 10
def kelly_domestic(R, Wst, names, maint=1.0):
    """国内の上限(FX 同時 ≤ 20 倍・証拠金 ≤ 80%・10 年の最悪の週中の含み損の後も 証拠金維持率 ≥ maint)の中で対数の伸びを最大にする重み(格子)。"""
    import itertools
    i = {n.split()[0]: k for k, n in enumerate(names)}; best, bw = -1e9, None
    gm = np.arange(0, 20.01, 0.5); gn = np.arange(0, 20.01, 1.0) if "NK" in i else [0.0]; gi = np.arange(0, 4.01, 0.25) if "NI" in i else [0.0]
    for a, b, c in itertools.product(gm, gn, gi):
        w = np.zeros(len(names))
        if "M4" in i: w[i["M4"]] = a
        if "NK" in i: w[i["NK"]] = b
        if "NI" in i: w[i["NI"]] = c
        mu = margin_used(names, w)
        if mu > 0.8: continue
        d, wo = dom_effective(R, Wst, names, w)
        if 1 + min(wo.min(), d.min()) < maint * mu: continue   # 最悪の含み損でも強制ロスカットに掛からない
        v = np.mean(np.log1p(np.clip(d, -0.999999, None)))
        if v > best: best, bw = v, w
    return bw
def practical_max(R, Wst, w, names=None):
    """w の向きのまま倍率 k を上げ、5 年で 50% 以上の落ち込みが 10% 以下になる最大の k(0.05 刻み)。"""
    best = 0.0
    for k in np.arange(0.05, 1.0001, 0.05):
        wk = weekly(R, Wst, w * k, names)
        if boot(wk, 260, 0.0)["p_dd50"] <= 0.10: best = k
        else: break
    return best
def caps_domestic(w, names):
    fx = sum(w[i] * PEAK.get(n, 1.0) for i, n in enumerate(names) if FX[n]); ix = sum(w[i] * PEAK.get(n, 1.0) for i, n in enumerate(names) if not FX[n])
    k = min(1.0, 20.0 / fx if fx > 0 else 1.0, 8.0 / ix if ix > 0 else 1.0); return w * k, fx, ix
def weekly(R, Wst, w, names=None):
    if names is not None: d, wo = dom_effective(R, Wst, names, w); wo = np.minimum(wo, d)
    else: d = R.values @ w; wo = np.minimum(Wst.values @ w, d)
    s = pd.DataFrame({"r": d, "wo": wo}, index=R.index); key = s.index.to_period("W-SUN")
    wk = s.groupby(key).agg(r=("r", lambda x: np.prod(1 + x) - 1), wo=("wo", "min"))
    return wk
def boot(wk, weeks, tax):
    r = np.clip(wk.r.values, -1, None); lo = np.clip(wk.wo.values, -1, None)
    idx = rng.integers(0, len(r), (20000, weeks)); x = r[idx]; l = lo[idx]
    eq = np.cumprod(1 + x, axis=1); prev = np.concatenate([np.ones((20000, 1)), eq[:, :-1]], axis=1)
    ruin = ((prev * (1 + l)) <= 0.0).any(axis=1) | (eq[:, -1] <= 0)
    eq = np.where(ruin[:, None], 0.0, eq)
    peak = np.maximum.accumulate(np.maximum(eq, 1), axis=1); dd = (np.minimum(eq, prev * (1 + l)) / peak - 1).min(axis=1)
    yrs = weeks / 52; end = eq[:, -1]
    # 税: 年ごとの利益に課税(損失の繰り越しは国内 3 年・海外なし → ここでは簡略に年ごと、損の年は 0)
    e2 = eq.reshape(20000, -1, 52)[:, :, -1]; pv = np.concatenate([np.ones((20000, 1)), e2[:, :-1]], axis=1); g = np.where(pv > 0, e2 / np.where(pv > 0, pv, 1) - 1, -1)
    at = np.prod(1 + np.where(g > 0, g * (1 - tax), g), axis=1)
    cagr = np.where(end > 0, end ** (1 / yrs) - 1, -1.0); cagr_t = np.where(at > 0, at ** (1 / yrs) - 1, -1.0)
    q = lambda a, p: float(np.quantile(a, p))
    return dict(med=q(cagr, .5), p05=q(cagr, .05), p95=q(cagr, .95), med_tax=q(cagr_t, .5), ploss=float((end < 1).mean()), dd_med=q(dd, .5), dd_p95=q(dd, .05), p_dd50=float((dd <= -0.5).mean()), ruin=float(ruin.mean()), end_med=q(end, .5), end_t=q(at, .5))

if __name__ == "__main__":
    res = []
    for acc in ("国内", "海外"):
        print(f"\n================ {acc}の費用で抽出 ================")
        passed = [n for n, fn in STRATS.items() if screen(n, fn(acc))]
        print("合格:", passed)
        if not passed: continue
        R, Wst = matrix(acc, passed)
        wf = kelly(R); h1 = R.index < HALF
        w1, w2 = kelly(R[h1]), kelly(R[~h1])
        g = lambda RR, w: float(np.mean(np.log1p(np.clip(RR.values @ w, -0.999999, None)))) * 252
        print("フルケリーの重み(建玉 = 有効証拠金 × 重み):", {n: round(x, 1) for n, x in zip(passed, wf)})
        print(f"  過学習の確認(年あたりの対数の伸び): 前半で決めた重み → 後半 {g(R[~h1], w1):+.2f}(後半で決めた重み → 後半 {g(R[~h1], w2):+.2f})/ 後半で決めた重み → 前半 {g(R[h1], w2):+.2f}(前半で決めた重み → 前半 {g(R[h1], w1):+.2f})")
        print("  前半の重み:", {n: round(x, 1) for n, x in zip(passed, w1)}, " 後半の重み:", {n: round(x, 1) for n, x in zip(passed, w2)})
        plans = [("フルケリー(理論上の最大)", wf), ("ハーフケリー", wf * 0.5)]
        if acc == "国内":
            wc = kelly_domestic(R, Wst, passed); plans.insert(0, ("国内の上限の中でのケリー(FX 同時 ≤ 20 倍・証拠金 ≤ 80%・最悪週でもロスカットなし)", wc))
            k = practical_max(R, Wst, wc, passed); plans.insert(1, (f"国内・実用の上限(5 年で −50% の確率 ≤ 10%: 上の × {k:.2f})", wc * k))
            plans.insert(2, ("国内・上の半分", wc * k * 0.5))
        else:
            k = practical_max(R, Wst, wf); plans.insert(0, (f"海外・実用の上限(5 年で −50% の確率 ≤ 10%: フルケリー × {k:.2f})", wf * k))
            plans.insert(1, ("海外・上の半分", wf * k * 0.5))
        taxes = {"国内": [("個人 20.315%", 0.20315)], "海外": [("雑所得 30%", 0.30), ("雑所得 55%", 0.55)]}[acc]
        for pn, w in plans:
            wk = weekly(R, Wst, w, passed if (acc == "国内" and pn.startswith("国内")) else None)
            for tn, tax in taxes:
                b1 = boot(wk, 52, tax); b5 = boot(wk, 260, tax)
                peakfx = sum(w[i] * PEAK.get(n, 1.0) for i, n in enumerate(passed) if FX[n])
                res.append(dict(account=acc, plan=pn, tax=tn, weights=" / ".join(f"{n.split()[0]} {x:.1f}" for n, x in zip(passed, w)), peak_fx=round(peakfx, 1),
                                y1_med=b1["med"], y1_p05=b1["p05"], y1_p95=b1["p95"], y1_after_tax=b1["med_tax"], y1_ploss=b1["ploss"], y1_dd_med=b1["dd_med"],
                                y5_cagr_med=b5["med"], y5_cagr_p05=b5["p05"], y5_after_tax=b5["med_tax"], y5_dd_p95=b5["dd_p95"], y5_p_dd50=b5["p_dd50"], y5_ruin=b5["ruin"], y5_end_med_yen=b5["end_med"] * 1e6, y5_end_after_tax_yen=b5["end_t"] * 1e6, hist_worst_week=float(wk.r.min()), hist_worst_intraweek=float(wk.wo.min())))
    T = pd.DataFrame(res); T.to_csv(f"{HERE}/results/portfolio_kelly.csv", index=False)
    pd.set_option("display.width", 400); pd.set_option("display.max_columns", 40)
    show = T.copy()
    for c in show.columns:
        if c.startswith(("y1_", "y5_", "hist_")) and not c.endswith("yen"): show[c] = (show[c] * 100).round(1)
    for c in ("y5_end_med_yen", "y5_end_after_tax_yen"): show[c] = (show[c] / 1e4).round(0)
    print(); print(show.drop(columns=["weights"]).to_string(index=False)); print(); print(show[["account", "plan", "weights"]].drop_duplicates().to_string(index=False))

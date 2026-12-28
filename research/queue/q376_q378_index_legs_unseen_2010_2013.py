# -*- coding: utf-8 -*-
"""docs/244 Q376〜Q378(2026-12-28 登録・ユーザー「登録実行」): 月曜と相関の低い 2 本の足を、見ていない 2010〜13 年で確かめる。
Q376 = HistData の指数 5 本の 1 時間足と手元の足の照合(D1 網羅・D2 時刻・D3 同じ決まりの再現)。
Q377 = 荒れた週の月曜の夜の指数(見ていない 2010-11-15〜2012-05-14)。Q378 = GER40 のブレイク(見ていない 2010-11-15〜2013-09-30)。
使い方: cd research && python3 fetch_histdata.py SPXUSD NSXUSD JPXJPY UKXGBP --from 2010 --to 2020 && python3 fetch_histdata.py GRXEUR --from 2010 --to 2014
        PYTHONPATH=queue python3 -W ignore queue/q376_q378_index_legs_unseen_2010_2013.py
出力: results/q376_checks.csv・q377_night_unseen_trades.csv・q377_night_unseen_summary.csv・q378_ger40_breakout_unseen.csv"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, importlib.util
sys.argv = ["x", "none"]
import q_common as qc
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
T = pd.Timestamp; H = pd.Timedelta(hours=1); pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); VIX = q331.VIX; fri = q331.fri
MAP = {"US500": "SPXUSD", "NAS100": "NSXUSD", "JP225": "JPXJPY", "UK100": "UKXGBP", "GER40": "GRXEUR"}; NIGHT = ["US500", "NAS100", "JP225", "UK100"]
def hd(sym):
    h = pd.read_csv(f"data_hist15/{MAP[sym]}_h1_hd.csv.gz", parse_dates=["t"]).set_index("t").sort_index(); h = h[~h.index.duplicated(keep="last")]; return h[h.high > h.low]
def dk(sym):
    df = pd.read_csv(f"data_dukascopy/{sym}_hour.csv.gz"); df["t"] = pd.to_datetime(df["timestamp"]); df = df.set_index("t").sort_index(); df = df[~df.index.duplicated(keep="last")]; return df[(df.high > df.low) | (df.volume > 0)]
def night(df, sym):
    """Q366 (5) と同じ計算。戻り値: 月曜の日付ごとの raw(費用の後・2 倍の前)・r(2 倍を含む)・vix・stop(損切りに届いたか)。"""
    o, lw = df["open"], df["low"]; atr = qc.atr24(df); rows = {}
    for d in sorted(set(df.index[df.index.dayofweek == 0].normalize())):
        v = fri(VIX, d)
        if not (v == v and v > 25): continue
        t = d + pd.Timedelta(hours=20); te = d + pd.Timedelta(hours=37)
        if t not in o.index or te not in o.index or np.isnan(atr.get(t, np.nan)): continue
        e = o[t]; sl = 3.0 * atr[t]; seg = lw[(lw.index >= t) & (lw.index < te)]; hit = bool(len(seg) and seg.min() <= e - sl); x = e - sl if hit else o[te]
        r0 = x / e - 1 - float(qc.cost(sym, np.array([e]))[0]); rows[d] = dict(raw=r0, r=r0 * (2.0 if v > 30 else 1.0), vix=float(v), stop=hit)
    return pd.DataFrame.from_dict(rows, orient="index") if rows else pd.DataFrame(columns=["raw", "r", "vix", "stop"])
def donchian(df, sym, N=120, AN=24, MAXH=240):
    """q52 の donchian(…, 'trail') と同じ計算(N 本の高値を終値で上抜け → 次の足の始値で買い・終値の最高値 − 2 × ATR を終値が下回ったら次の足の始値で決済)。"""
    o = df["open"].values; c = df["close"].values; h = df["high"]; a = (df["high"] - df["low"]).rolling(AN).mean().shift(1).values; idx = df.index; n = len(df)
    hh = h.rolling(N).max().shift(1).values; trig = (c > hh) & ~np.isnan(a); t_in, p_in, p_out = [], [], []; i = 0
    for j in np.flatnonzero(trig):
        if j + 1 >= n or j + 1 < i: continue
        e = j + 1; atr = a[j]; ext = c[e]; x = None
        for k in range(e, min(e + MAXH, n - 1)):
            ext = max(ext, c[k])
            if c[k] < ext - 2 * atr: x = k + 1; break
        if x is None: x = min(e + MAXH, n - 1)
        t_in.append(idx[e]); p_in.append(o[e]); p_out.append(o[x]); i = x
    return qc.trades(sym, pd.DatetimeIndex(t_in), np.array(p_in), np.ones(len(t_in)), np.array(p_out))
HD = {s: hd(s) for s in MAP}; DK = {s: dk(s) for s in list(MAP) + ["US30"]}; CH = []
print("HistData の足:", {s: (str(HD[s].index.min()), str(HD[s].index.max()), len(HD[s])) for s in MAP})
# ---- 照合 (7): 手元の足での計算が Q366 の数字を再現すること ----
g0 = DK["GER40"]; bk0 = donchian(g0[g0.index >= T("2013-01-01")], "GER40"); c4 = round(float(bk0.sum()) * 100, 1)
NDK = {}
for s in ("US500", "NAS100", "US30", "JP225", "UK100"):
    d_ = DK[s]; NDK[s] = night(d_[d_.index >= T("2011-01-01")], s)
NI = pd.DataFrame({s: NDK[s].r for s in NDK}).sort_index(); c5 = round(float(NI.fillna(0.0).sum(axis=1).sum() * 0.2) * 100, 1); c5u = round(float(NI["US500"].dropna().sum()) * 100, 1)
print("照合 (7): GER40 のブレイクの合計", c4, "(Q366 +46.5)・夜の指数の束の合計", c5, "(+60.0)・US500 だけ", c5u, "(+67.3)"); assert c4 == 46.5 and c5 == 60.0 and c5u == 67.3
# ---- Q376 D1: 網羅 ----
BADYEAR = {s: set() for s in MAP}
for s in MAP:
    h = HD[s]; wd = h[h.index.dayofweek <= 4]; cnt = wd.groupby(wd.index.normalize()).size()
    for y in sorted(set(h.index.year)):
        a = max(T(f"{y}-01-01"), h.index.min().normalize()); b = min(T(f"{y}-12-31"), h.index.max().normalize()); days = pd.bdate_range(a, b); sh = float((cnt.reindex(days).fillna(0) >= 12).mean()); ok = sh >= 0.9
        if not ok: BADYEAR[s].add(y)
        CH.append(dict(check="D1 網羅", symbol=s, item=str(y), value=round(sh, 3), detail=f"平日 {len(days)} 日・中央値 {int(cnt.reindex(days).dropna().median()) if cnt.reindex(days).notna().any() else 0} 本", ok=ok))
print("D1 を満たさない年:", {s: sorted(v) for s, v in BADYEAR.items() if v} or "なし")
# ---- Q376 D2: 時刻(ずれ 0 で相関が最大・0.80 以上・夏と冬) ----
OV2 = {"US500": ("2014-01-01", "2014-12-31"), "NAS100": ("2016-01-01", "2016-12-31"), "JP225": ("2018-01-01", "2018-12-31"), "UK100": ("2018-01-01", "2018-12-31"), "GER40": ("2013-10-01", "2014-09-30")}
def ret1(df): o = df["open"]; return pd.Series(np.log(o.reindex(o.index + H).values / o.values), index=o.index).dropna()
D2OK = {}; shift_bad = []
for s in MAP:
    a, b = OV2[s]; rd = ret1(DK[s])[a:b]; rh = ret1(HD[s]); D2OK[s] = True
    for season, months in (("夏(4〜9 月)", (4, 5, 6, 7, 8, 9)), ("冬(11〜2 月)", (11, 12, 1, 2))):
        x = rd[rd.index.month.isin(months)]; cs = {}
        for k in (-2, -1, 0, 1, 2):
            y = rh.copy(); y.index = y.index + k * H; j = x.index.intersection(y.index); cs[k] = round(float(np.corrcoef(x[j], y[j])[0, 1]), 3) if len(j) > 50 else float("nan")
        best = max(cs, key=lambda k: -9.0 if cs[k] != cs[k] else cs[k]); ok = bool(best == 0 and cs[0] >= 0.80); D2OK[s] &= ok
        if best != 0: shift_bad.append((s, season, cs))
        CH.append(dict(check="D2 時刻", symbol=s, item=season, value=cs[0], detail="ずれ −2〜+2 時間の相関: " + " / ".join(f"{k:+d}h {cs[k]}" for k in (-2, -1, 0, 1, 2)), ok=ok))
C = pd.DataFrame(CH); print(C[C.check == "D2 時刻"].to_string(index=False))
if shift_bad:
    C.to_csv("results/q376_checks.csv", index=False); print("D2: ずれ 0 以外で相関が最大の銘柄がある → 登録どおりここで止める:", shift_bad); sys.exit(0)
# ---- Q376 D3: 同じ決まりの再現 ----
OV3 = {"US500": ("2013-05-01", "2020-12-31"), "NAS100": ("2016-01-01", "2020-12-31"), "JP225": ("2018-01-01", "2020-12-31"), "UK100": ("2018-01-01", "2020-12-31")}
NHD = {s: night(HD[s], s) for s in NIGHT}; D3OK = {}
for s in NIGHT:
    a, b = OV3[s]; nd = night(DK[s], s); x = nd[(nd.index >= T(a)) & (nd.index <= T(b))]; y = NHD[s][(NHD[s].index >= T(a)) & (NHD[s].index <= T(b))]; j = x.index.intersection(y.index); n = len(j)
    diff = float((y.raw[j] - x.raw[j]).mean()) * 1e4 if n else float("nan"); cor = float(np.corrcoef(x.raw[j].astype(float), y.raw[j].astype(float))[0, 1]) if n >= 8 else float("nan"); stopdiff = int((x.stop[j] != y.stop[j]).sum()) if n else 0
    ok = bool(n > 0 and abs(diff) <= 10 and (n < 8 or cor >= 0.90)); D3OK[s] = ok
    CH.append(dict(check="D3 夜の指数の再現", symbol=s, item=f"{a}〜{b}", value=round(cor, 3) if cor == cor else float("nan"), detail=f"共通の取引 {n} 回(手元 {len(x)}・HistData {len(y)})・平均の差 {diff:+.1f} bps・損切りの有無が違う回 {stopdiff}", ok=ok))
g0 = DK["GER40"]; hG = HD["GER40"]; start = g0.index.min(); gS = g0.loc[g0.index.intersection(hG.index)]; hS = hG[hG.index >= start]
def monthly(tr, a="2013-10-21", b="2014-12-31 23:59"):
    x = tr[(tr.index >= T(a)) & (tr.index <= T(b))]; m = x.groupby(pd.PeriodIndex(x.index, freq="M")).sum(); return m.reindex(pd.period_range("2013-10", "2014-12", freq="M")).fillna(0.0), len(x)
ma, na = monthly(donchian(gS, "GER40")); mb, nb = monthly(donchian(hS, "GER40")); mall, nall = monthly(donchian(g0, "GER40")); corg = float(np.corrcoef(ma, mb)[0, 1]); difg = float(mb.sum() - ma.sum()) * 100; D3OK["GER40"] = bool(corg >= 0.80 and abs(difg) <= 4)
CH.append(dict(check="D3 GER40 のブレイクの再現", symbol="GER40", item="2013-10-21〜2014-12-31", value=round(corg, 3), detail=f"月ごとの相関(手元の足を取引時間だけに絞った計算 対 HistData)・合計 手元 {ma.sum()*100:+.2f}%({na} 回)/ HistData {mb.sum()*100:+.2f}%({nb} 回)・差 {difg:+.2f} ポイント", ok=D3OK["GER40"]))
CH.append(dict(check="参考: 数え方の違い", symbol="GER40", item="2013-10-21〜2014-12-31", value=round(float(np.corrcoef(mall, ma)[0, 1]), 3), detail=f"手元の足の「全部の足」(24 本/日・合計 {mall.sum()*100:+.2f}%・{nall} 回)と「取引時間だけ」(14 本/日・合計 {ma.sum()*100:+.2f}%・{na} 回)の月ごとの相関", ok=True))
C = pd.DataFrame(CH); C.to_csv("results/q376_checks.csv", index=False); print(C[C.check != "D1 網羅"].to_string(index=False)); print("D1(年ごと・0.9 以上で可):"); print(C[C.check == "D1 網羅"].pivot(index="symbol", columns="item", values="value").to_string())
USE = [s for s in NIGHT if D2OK[s] and D3OK[s]]; print("\nQ376 の結果: 夜の指数で使える銘柄 =", USE, "/ GER40 =", "使える" if (D2OK["GER40"] and D3OK["GER40"]) else "使えない")
# ---- Q377: 夜の指数(見ていない 2010-11-15〜2012-05-14) ----
U0, U1 = T("2010-11-15"), T("2012-05-14"); S7 = []
def clean(s, df): return df[[d.year not in BADYEAR[s] for d in df.index]] if len(df) else df
TR = {s: clean(s, NHD[s]) for s in NIGHT}
if len(USE) >= 2:
    X = pd.DataFrame({s: TR[s].r for s in USE}).sort_index(); X = X[(X.index >= U0) & (X.index <= U1)].astype(float); bundle = X.fillna(0.0).sum(axis=1) * 0.2; n = len(bundle)
    long_ = pd.concat([TR[s][(TR[s].index >= U0) & (TR[s].index <= U1)].assign(symbol=s) for s in USE]); long_.index.name = "monday"; long_.reset_index().to_csv("results/q377_night_unseen_trades.csv", index=False)
    mean = float(bundle.mean()) if n else float("nan"); pos = float((bundle > 0).mean()) if n else float("nan"); tval = mean / (float(bundle.std(ddof=1)) / math.sqrt(n)) if n > 2 else float("nan")
    per = X.mean(); npos = int((per > 0).sum()); need = math.ceil(0.75 * len(USE))
    verdict = "判定できない(12 週に満たない)" if n < 12 else ("不成立" if not mean > 0 else ("成立(同じ向き)" if (pos >= 0.5 and npos >= need) else "弱い(少数の週・銘柄に頼る)"))
    print(f"\n== Q377 夜の指数・見ていない {U0.date()}〜{U1.date()} ==\n週の束(使える {len(USE)} 本 × 0.2): 週 {n}・平均 {mean*1e4:+.1f} bps・プラスの週 {pos*100:.0f}%・合計 {bundle.sum()*100:+.2f}%・t {tval:+.2f}\n銘柄ごとの平均(2 倍を含む・bps): {(per*1e4).round(1).to_dict()}・プラスの銘柄 {npos} / {len(USE)}(必要 {need})\n判定: {verdict}")
    print("週ごと(bps):"); print((X * 1e4).round(0).assign(束=(bundle * 1e4).round(1), VIX=[round(float(fri(VIX, d)), 1) for d in X.index]).to_string())
    S7.append(dict(row="見ていない時期・束", weeks=n, mean_bps=round(mean * 1e4, 1), plus_rate=round(pos, 3), total_pct=round(float(bundle.sum()) * 100, 2), t=round(tval, 2), per_symbol_mean_bps=str((per * 1e4).round(1).to_dict()), verdict=verdict))
    # 併記: 見ていた時期との比(US500 だけ・全銘柄の合算)
    us_seen = NDK["US500"].r.astype(float); us_un = TR["US500"].r[(TR["US500"].index >= U0) & (TR["US500"].index <= U1)].astype(float) if "US500" in USE else pd.Series(dtype=float)
    pool_seen = pd.concat([NDK[s].r for s in NDK]).astype(float); pool_un = pd.concat([X[s].dropna() for s in USE])
    for nm, a_, b_ in (("US500 だけ: 1 回あたりの平均(見ていない / 見ていた)", us_un, us_seen), ("全銘柄の合算: 1 回あたりの平均(見ていない / 見ていた)", pool_un, pool_seen)):
        ra = float(a_.mean()) * 1e4 if len(a_) else float("nan"); rb = float(b_.mean()) * 1e4; print(f"{nm}: {ra:+.1f} bps({len(a_)} 回)/ {rb:+.1f} bps({len(b_)} 回)・比 {ra/rb:.2f}")
        S7.append(dict(row=nm, weeks=len(a_), mean_bps=round(ra, 1), plus_rate=round(float((a_ > 0).mean()), 3) if len(a_) else float("nan"), total_pct=round(float(a_.sum()) * 100, 2), t=float("nan"), per_symbol_mean_bps=f"見ていた時期 {rb:+.1f} bps・{len(b_)} 回・比 {ra/rb:.2f}", verdict=""))
    # 併記: 横の確認(手元に足が無かった銘柄・時期。週そのものは US500 で見ている)
    for s, a_, b_ in (("NAS100", "2012-05-21", "2015-12-31"), ("JP225", "2012-05-21", "2017-12-31"), ("UK100", "2012-05-21", "2017-12-31"), ("US500", "2012-05-21", "2013-04-30")):
        if s not in USE: continue
        z = TR[s].r[(TR[s].index >= T(a_)) & (TR[s].index <= T(b_))].astype(float); dkn = int(((NDK[s].index >= T(a_)) & (NDK[s].index <= T(b_))).sum())
        print(f"併記(横の確認){s} {a_}〜{b_}: {len(z)} 回・平均 {float(z.mean())*1e4 if len(z) else float('nan'):+.1f} bps・プラス {int((z>0).sum())} 回・合計 {float(z.sum())*100:+.2f}%(手元の足での取引 {dkn} 回)")
        S7.append(dict(row=f"併記(横の確認){s} {a_}〜{b_}", weeks=len(z), mean_bps=round(float(z.mean()) * 1e4, 1) if len(z) else float("nan"), plus_rate=round(float((z > 0).mean()), 3) if len(z) else float("nan"), total_pct=round(float(z.sum()) * 100, 2), t=float("nan"), per_symbol_mean_bps=f"手元の足での取引 {dkn} 回", verdict=""))
else:
    print("\n== Q377: 使える銘柄が 2 本に満たない → 判定できない =="); S7.append(dict(row="見ていない時期・束", weeks=0, mean_bps=float("nan"), plus_rate=float("nan"), total_pct=float("nan"), t=float("nan"), per_symbol_mean_bps="", verdict="判定できない(使える銘柄が 2 本に満たない)"))
pd.DataFrame(S7).to_csv("results/q377_night_unseen_summary.csv", index=False)
# ---- Q378: GER40 のブレイク(見ていない 2010-11-15〜2013-09-30) ----
W0, W1 = T("2010-11-15"), T("2013-09-30 23:59"); S8 = []
if D2OK["GER40"] and D3OK["GER40"]:
    years = (W1 - W0).days / 365.25; mons = pd.date_range(W0, W1, freq="W-MON"); seg = hG[(hG.index >= W0) & (hG.index <= W1)]; hold = float(seg["close"].iloc[-1] / seg["open"].iloc[0] - 1) * 100
    for nm, (N, AN, MX) in (("A(主・120 本・ATR 24 本・最長 240 本)", (120, 24, 240)), ("B(副・73 本・ATR 14 本・最長 146 本)", (73, 14, 146))):
        tr = donchian(hG, "GER40", N, AN, MX); x = tr[(tr.index >= W0) & (tr.index <= W1)]; x = x[[t.year not in BADYEAR["GER40"] for t in x.index]]; n = len(x); tot = float(x.sum()) * 100
        yk = np.where(x.index.year == 2010, 2011, x.index.year); yr = (x.groupby(yk).sum() * 100).reindex([2011, 2012, 2013]).fillna(0.0); npos = int((yr > 0).sum())
        wk = x.groupby(x.index.normalize() - pd.to_timedelta(x.index.dayofweek, unit="D")).sum().reindex(mons).fillna(0.0); c = wk.cumsum(); mdd = float((c - c.cummax()).min()) * 100; trough = str((c - c.cummax()).idxmin().date())
        verdict = "判定できない(20 回に満たない)" if n < 20 else ("不成立" if not tot > 0 else ("成立(同じ向き)" if npos >= 2 else "弱い"))
        print(f"\n== Q378 {nm}・見ていない {W0.date()}〜{W1.date()} ==\n取引 {n} 回・勝ち {int((x>0).sum())} 回・合計 {tot:+.2f}%・年あたり {tot/years:+.2f}%(見ていた時期 +3.62%・比 {tot/years/3.62:.2f})・年ごと {yr.round(2).to_dict()}・プラスの年 {npos} / 3\n最大の下げ幅 {mdd:.2f}%(底 {trough}。これまでの最大 −7.8%)・同じ時期に持ち続けた場合 {hold:+.1f}%\n判定: {verdict}" + ("" if nm.startswith("A") else "(B は判定に使わない)"))
        S8.append(dict(rule=nm, trades=n, wins=int((x > 0).sum()), total_pct=round(tot, 2), per_year_pct=round(tot / years, 2), ratio_to_seen=round(tot / years / 3.62, 2), y2011=round(float(yr[2011]), 2), y2012=round(float(yr[2012]), 2), y2013=round(float(yr[2013]), 2), plus_years=npos, max_dd_pct=round(mdd, 2), trough=trough, hold_pct=round(hold, 1), verdict=verdict))
else:
    print("\n== Q378: GER40 が照合を満たさない → 判定できない =="); S8.append(dict(rule="A", trades=0, verdict="判定できない(照合を満たさない)"))
pd.DataFrame(S8).to_csv("results/q378_ger40_breakout_unseen.csv", index=False)

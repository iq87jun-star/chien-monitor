# -*- coding: utf-8 -*-
"""docs/244 Q351(改良系・セル 1・2026-12-23 登録): 効いている曜日だけを建てる「曜日の順張り」(円クロス 5 本 × 月〜金 × 買い・売り = 50 の足)。
足: その曜日の 4・6・8・10 UTC に 4 回建て、損切り 3.0 × ATR24(最小 10 pips)、同じ日の 20 UTC に決済、費用 1 回 3 pips。成績 = 4 回の平均。
建てる決まり: 足ごとに直前 52 回(同じ曜日)の成績の合計 > 0 の週だけ(13 回に満たないうちは建てない)。重み 0.2。
S = 50 の足の合計 / B = 月曜の買い 5 本(同じ決まり)。S は全期間の週次の標準偏差が B と同じになるように一定倍する。
判定(§1 の改良系): 探索(2021-10〜2024-12)と OOS(2025-01〜2026-08)の両方で Sharpe(S) > Sharpe(B) かつ 最悪月(S) ≥ 最悪月(B)。
追加: (c) ③ の S の合計 > 0 (d) S − B が ③ と 2016-11 以降の両方でプラス (e) 費用 4 pips でも判定の Sharpe の条件が成立。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q351_weekday_momentum_yen_crosses.py <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
PAIRS = ("GBPJPY", "EURJPY", "AUDJPY", "USDJPY", "CADJPY"); DOW = ("月", "火", "水", "木", "金"); W = 0.2
T0, T1 = pd.Timestamp("2011-01-03"), pd.Timestamp("2026-08-30"); IS0, IS1, OOS0 = pd.Timestamp("2021-10-01"), pd.Timestamp("2024-12-31"), pd.Timestamp("2025-01-01")
W3 = (pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")); W21 = (pd.Timestamp("2016-11-01"), pd.Timestamp("2026-08-31"))
def raw(sym):
    """日ごと・向きごとの 4 回の約定前の成績(費用を引く前)と回数。"""
    h = q331.spliced(sym); h = h[(h.high > h.low) | (h.volume > 0)]; o, hi, lo, cl = h["open"], h["high"], h["low"], h["close"]
    atr = (hi - lo).rolling(24).mean().shift(1); days = sorted(set(h.index[h.index.dayofweek <= 4].normalize())); rows = []
    for d in days:
        te = d + pd.Timedelta(hours=20); xo = o.get(te, np.nan)
        if xo != xo:
            prev = cl[(cl.index < te) & (cl.index >= d)]
            if len(prev) == 0: continue
            xo = float(prev.iloc[-1])
        L, S, ents = [], [], []
        for hr in (4, 6, 8, 10):
            t = d + pd.Timedelta(hours=hr)
            if t not in o.index: continue
            a = atr.get(t, np.nan)
            if a != a: continue
            e = float(o[t]); sl = max(3.0 * a, 10 * 0.01); segl = lo[(lo.index >= t) & (lo.index < te)]; segh = hi[(hi.index >= t) & (hi.index < te)]
            L.append(((e - sl) if (len(segl) and segl.min() <= e - sl) else xo) / e - 1.0); S.append(1.0 - ((e + sl) if (len(segh) and segh.max() >= e + sl) else xo) / e); ents.append(e)
        if L: rows.append(dict(d=d, dow=d.dayofweek, L=float(np.sum(L)) / 4, S=float(np.sum(S)) / 4, cst=float(np.sum([0.01 / e for e in ents])) / 4))
    return pd.DataFrame(rows).set_index("d")
RAW = {s: raw(s) for s in PAIRS}; print("データ:", {s: (str(RAW[s].index[0].date()), str(RAW[s].index[-1].date()), len(RAW[s])) for s in PAIRS}, flush=True)
def gate(x, n=52, m=13):
    v = x.values; on = np.zeros(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= m: on[i] = v[i - k:i].sum() > 0
    return pd.Series(on, index=x.index)
def build(pips):
    """戻り値: 足ごとの(建てた週だけの)成績の表(index = 日付・列 = 足)と、建てたかどうかの表。"""
    legs = {}; ons = {}
    for s in PAIRS:
        R = RAW[s]
        for dw in range(5):
            x = R[R.dow == dw]
            for side in ("L", "S"):
                r = x[side] - pips * x["cst"]; g = gate(r); legs[(s, dw, side)] = (r * g) * W; ons[(s, dw, side)] = g
    return legs, ons
def weekly(legs, keys):
    z = None
    for k in keys:
        x = legs[k]; wk = x.groupby(x.index - pd.to_timedelta(x.index.dayofweek, unit="D")).sum(); z = wk if z is None else z.add(wk, fill_value=0.0)
    idx = pd.date_range(T0, T1, freq="W-MON"); return z.reindex(idx).fillna(0.0)
def sh(x): return round(float(x.mean() / x.std() * np.sqrt(52)), 2) if x.std() > 0 else 0.0
def wm(x): m = x.groupby(pd.PeriodIndex(x.index, freq="M")).sum(); return round(float(m.min()) * 100, 2)
def seg(x, a, b): return x[(x.index >= a) & (x.index <= b)]
def evaluate(pips):
    legs, ons = build(pips); ALL = list(legs); MONL = [k for k in ALL if k[1] == 0 and k[2] == "L"]
    S = weekly(legs, ALL); B = weekly(legs, MONL); k = float(B.std() / S.std()); Ss = S * k; N = (S - B) * k
    r = dict(pips=pips, scale=round(k, 3))
    for nm, a, b in (("IS", IS0, IS1), ("OOS", OOS0, T1), ("W3", *W3), ("W21", *W21), ("ALL", T0, T1)):
        r[f"sh_S_{nm}"] = sh(seg(Ss, a, b)); r[f"sh_B_{nm}"] = sh(seg(B, a, b)); r[f"wm_S_{nm}"] = wm(seg(Ss, a, b)); r[f"wm_B_{nm}"] = wm(seg(B, a, b)); r[f"tot_S_{nm}"] = round(float(seg(Ss, a, b).sum()) * 100, 2); r[f"tot_B_{nm}"] = round(float(seg(B, a, b).sum()) * 100, 2); r[f"tot_N_{nm}"] = round(float(seg(N, a, b).sum()) * 100, 2)
    r["crit_sharpe"] = bool(r["sh_S_IS"] > r["sh_B_IS"] and r["sh_S_OOS"] > r["sh_B_OOS"]); r["crit_worst"] = bool(r["wm_S_IS"] >= r["wm_B_IS"] and r["wm_S_OOS"] >= r["wm_B_OOS"])
    return r, legs, ons, Ss, B, k
cum = int(_ARGV[1]); r3, legs, ons, Ss, B, k = evaluate(3.0); r4, *_ = evaluate(4.0)
c_c = r3["tot_S_W3"] > 0; c_d = r3["tot_N_W3"] > 0 and r3["tot_N_W21"] > 0; c_e = r4["crit_sharpe"]
ok = bool(r3["crit_sharpe"] and r3["crit_worst"] and c_c and c_d and c_e)
pd.DataFrame([dict(**r3, c_w3_positive=bool(c_c), d_other_legs_positive=bool(c_d), e_cost4_sharpe=bool(c_e), verdict="成立" if ok else "棄却"), dict(**r4)]).to_csv("results/q351_weekday_momentum.csv", index=False)
print("== Q351 判定(費用 3 pips・S は B と同じ週次の標準偏差に合わせた) ==")
for nm in ("IS", "OOS", "W3", "W21", "ALL"): print(f"  {nm}: Sharpe S {r3[f'sh_S_{nm}']} / B {r3[f'sh_B_{nm}']}・最悪月 S {r3[f'wm_S_{nm}']} / B {r3[f'wm_B_{nm}']}・合計 S {r3[f'tot_S_{nm}']} / B {r3[f'tot_B_{nm}']}・月曜の買い以外 {r3[f'tot_N_{nm}']}")
print({"判定 Sharpe": r3["crit_sharpe"], "判定 最悪月": r3["crit_worst"], "(c) 2011〜16 年の合計がプラス": bool(c_c), "(d) 月曜の買い以外が両期間プラス": bool(c_d), "(e) 費用 4 pips でも Sharpe": bool(c_e), "結論": "成立" if ok else "棄却"})
print("費用 4 pips:", {x: r4[x] for x in ("sh_S_IS", "sh_B_IS", "sh_S_OOS", "sh_B_OOS", "tot_S_W3", "tot_S_ALL")})
# 診断: 曜日 × 向きの寄与・建てた足の数・配備中の月曜との相関
rows = []
for dw in range(5):
    for side in ("L", "S"):
        ks = [kk for kk in legs if kk[1] == dw and kk[2] == side]; x = weekly(legs, ks) * k; onr = float(np.mean([ons[kk][(ons[kk].index >= T0)].mean() for kk in ks]))
        rows.append(dict(dow=DOW[dw], side="買い" if side == "L" else "売り", on_rate_pct=round(onr * 100, 1), tot_W3=round(float(seg(x, *W3).sum()) * 100, 2), tot_W21=round(float(seg(x, *W21).sum()) * 100, 2), tot_ALL=round(float(x.sum()) * 100, 2), sharpe_ALL=sh(x)))
G = pd.DataFrame(rows); G.to_csv("results/q351_by_weekday_side.csv", index=False); print(G.to_string(index=False))
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; dep = None
for s_, w_ in WF.items():
    X = q331.shots(s_); x = X.r * X.fac * w_; dep = x if dep is None else dep.add(x, fill_value=0.0)
dep = dep.reindex(Ss.index).fillna(0.0); print("配備中の月曜の円クロス(E1・200 日線つき)との週次の相関: S", round(float(np.corrcoef(Ss, dep)[0, 1]), 2), "/ 月曜の買い以外", round(float(np.corrcoef(Ss - B, dep)[0, 1]), 2))
nact = sum((ons[kk] & (ons[kk].index >= T0)).groupby(ons[kk].index - pd.to_timedelta(ons[kk].index.dayofweek, unit="D")).sum().reindex(Ss.index).fillna(0) for kk in legs); print("週あたりの建てた足の数: 平均", round(float(nact.mean()), 1), "・最大", int(nact.max()), "/ 50")
yr = pd.DataFrame({"S": Ss.groupby(Ss.index.year).sum() * 100, "B": B.groupby(B.index.year).sum() * 100}).round(2); yr.to_csv("results/q351_by_year.csv"); print(yr.T.to_string())
print("セル 1 ・累積", cum, "→", cum + 1)

# -*- coding: utf-8 -*-
"""docs/244 Q337(I-30・セル 2・2026-12-17 登録): Instant の同じ合計の大きさ(3.222)を円クロスに分けて、銘柄ごとに休む(R4)。
型: D2 = GBPJPY + AUDJPY 各 1.611 / D4 = GBPJPY・EURJPY・AUDJPY・USDJPY 各 0.8055。基準 = GBPJPY 3.222 + R4(いまの配備 v1.25)。
模型 = Q336(簡易・週の並びを保つ・104 週・損切り幅の合計 2.4% の上限込み)。上限は全銘柄の開いている本を合わせて数え、同じ時刻は並び順に建てる。
使い方: cd research && python3 -W ignore queue/q337_instant_split_crosses_with_pause.py <累積セル数>   出力: results/q337_instant_split_crosses_with_pause.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
cum = int(sys.argv[1]); sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
VIX, fri = q331.VIX, q331.fri; ORDER = ["GBPJPY", "EURJPY", "AUDJPY", "USDJPY"]; HRS = (4, 6, 8, 10)
def shot_table(sym):
    """月曜ごとに 4 本ぶん: r・risk(損切り幅 ÷ 建値)・建てた時刻と閉じた時刻(月曜 00:00 UTC からの時間)。Q331 の shots と同じ作り。"""
    h = q331.spliced(sym); h = h[(h.high > h.low) | (h.volume > 0)]; o, hi, lo = h["open"], h["high"], h["low"]; atr = (hi - lo).rolling(24).mean().shift(1)
    dc = h["close"].groupby((h.index + pd.Timedelta(hours=2)).floor("D")).last(); dc = dc[dc.index.dayofweek <= 4]; sma = dc.rolling(200).mean()
    mons = sorted(set(h.index[(h.index.dayofweek == 0)].normalize())); out = {}
    for d in mons:
        prev = dc[dc.index < d]
        if len(prev) < 200 or np.isnan(sma[prev.index[-1]]): continue
        fac = 0.5 if prev.iloc[-1] >= sma[prev.index[-1]] else 1.0; hot = fri(VIX, d); hot = bool(hot == hot and hot > 25)
        R = np.zeros(4); K = np.zeros(4); TC = np.zeros(4); have = np.zeros(4, bool)
        for i, hr in enumerate(HRS):
            t = d + pd.Timedelta(hours=hr)
            if t not in o.index or np.isnan(atr.get(t, np.nan)): continue
            e = o[t]; sl = max(3.0 * atr[t], 10 * 0.01); te = d + pd.Timedelta(hours=20) if not hot else t + pd.Timedelta(hours=24)
            if te <= t: te = t + pd.Timedelta(hours=24)
            seg = lo[(lo.index >= t) & (lo.index < te)]; hit = seg[seg <= e - sl]
            if len(hit): x = e - sl; tc = hit.index[0]
            else:
                xx = o.reindex([te]).values[0]
                if xx != xx: xx = h["close"][h.index < te].iloc[-1]
                x = xx; tc = te
            R[i] = x / e - 1 - 3 * 0.01 / e; K[i] = sl / e; TC[i] = (tc - d) / pd.Timedelta(hours=1); have[i] = True
        if have.any(): out[d] = dict(fac=fac, R=R, K=K, TC=TC, have=have)
    return out
TB = {s: shot_table(s) for s in ORDER}; DATES = pd.DatetimeIndex(sorted(set().union(*[set(TB[s]) for s in ORDER])))
UNIT = {s: pd.Series({d: float(TB[s][d]["R"].sum()) / 4 * TB[s][d]["fac"] for d in TB[s]}).sort_index() for s in ORDER}
for s in ORDER:
    chk = q331.shots(s); assert np.allclose(UNIT[s].values, (chk.r * chk.fac).reindex(UNIT[s].index).values, atol=1e-12), s
def flag(paper, n=52):
    v = paper.values; out = np.ones(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= 13: out[i] = v[i - k:i].sum() > 0
    return pd.Series(out, index=paper.index)
FG = {s: flag(UNIT[s]).reindex(DATES).fillna(True).values for s in ORDER}
WK = {s: [TB[s].get(d) for d in DATES] for s in ORDER}
def week_pnl(j, W, s_shrink, cap):
    """W = {銘柄: 重み}。時刻ごと・並び順に建て、開いている本の損切り幅の合計が cap に収まる数量まで減らす。"""
    opened = []; pnl = 0.0; hitcap = False; traded = False
    for i, hr in enumerate(HRS):
        for sym in ORDER:
            w = W.get(sym, 0.0)
            if w <= 0 or not FG[sym][j]: continue
            r = WK[sym][j]
            if r is None or not r["have"][i]: continue
            used = sum(q * k for q, k, tc in opened if tc > hr); room = cap - used; want = w * r["fac"] * s_shrink / 4
            if want * r["K"][i] > room: want = max(room, 0.0) / r["K"][i]; hitcap = True
            opened.append((want, r["K"][i], r["TC"][i])); pnl += want * r["R"][i]; traded = True
    return pnl, hitcap, traded
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def inst(W, a, b, cap=0.024, weeks=104, start=20042.68 / 2e4 - 1, hwm0=20338.37 / 2e4 - 1, mdd=0.06, arm=0.02, tgt=0.10):
    idx = np.where((DATES >= a) & (DATES <= b))[0]; idx = idx[idx + weeks <= len(DATES)]; reach = dead = 0; wk = []; nh = nt = 0
    for i in idx:
        c = start; hwm = max(hwm0, start); res = 0
        for j in range(i, i + weeks):
            floor = min(hwm - mdd, 0.0); s = min(max((c - floor) / mdd, 0.5), 1.0); p, hc, tr = week_pnl(j, W, s, cap); c += p; nh += hc; nt += tr
            if c <= floor + arm: res = 2; break
            hwm = max(hwm, c)
            if c >= tgt: res = 1; wk.append(j - i + 1); break
        reach += res == 1; dead += res == 2
    n = len(idx); return dict(n=n, stop=round(dead / n * 100, 1), reach=round(reach / n * 100, 1), und=round((n - reach - dead) / n * 100, 1), weeks=int(np.median(wk)) if wk else None, capped=round(nh / max(nt, 1) * 100, 1))
FORMS = (("基準 GBPJPY 3.222 + R4(いま)", {"GBPJPY": 3.222}, 0), ("D2 GBPJPY + AUDJPY 各 1.611 + R4", {"GBPJPY": 1.611, "AUDJPY": 1.611}, 1), ("D4 4 銘柄 各 0.8055 + R4", {s: 0.8055 for s in ORDER}, 1))
rows = []
for nm, W, cells in FORMS:
    r = dict(form=nm, cells=cells)
    for k, a, b in WINS:
        o = inst(W, a, b); r.update({f"stop_{k}": o["stop"], f"reach_{k}": o["reach"], f"und_{k}": o["und"], f"weeks_{k}": o["weeks"], f"capped_{k}": o["capped"]})
    rows.append(r); print(r, flush=True)
D = pd.DataFrame(rows); b = D.iloc[0]
assert (b.stop_W3, b.stop_W2, b.stop_W1, b.reach_W3, b.reach_W2, b.reach_W1) == (45.2, 55.3, 3.1, 3.3, 42.7, 96.9), b.to_dict(); print("照合 OK(Q336 の R4 つき × 4 倍の行)")
def verdict(r):
    if r.cells == 0: return "基準"
    ok = all(r[f"stop_{k}"] <= b[f"stop_{k}"] + 2.0 for k in ("W3", "W2", "W1")) and all(r[f"reach_{k}"] >= b[f"reach_{k}"] - 3.0 for k in ("W2", "W1")) and any(r[f"stop_{k}"] <= b[f"stop_{k}"] - 5.0 for k in ("W3", "W2", "W1"))
    return "改善" if ok else "不成立"
D["verdict"] = [verdict(r) for _, r in D.iterrows()]; D["stop_sum"] = D.stop_W3 + D.stop_W2 + D.stop_W1; D.to_csv("results/q337_instant_split_crosses_with_pause.csv", index=False)
print(D[["form", "verdict", "stop_W3", "reach_W3", "und_W3", "stop_W2", "reach_W2", "stop_W1", "reach_W1", "weeks_W1", "capped_W1", "stop_sum"]].to_string(index=False))
imp = D[D.verdict == "改善"]; print("選び方の結論:", imp.sort_values("stop_sum").iloc[0].form if len(imp) else "いまのまま", "・セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))
print("建てた週の割合 %(銘柄ごと・③ / ② / ①):", {s: [round(float(FG[s][(DATES >= a) & (DATES <= b)].mean()) * 100) for k, a, b in WINS] for s in ORDER})

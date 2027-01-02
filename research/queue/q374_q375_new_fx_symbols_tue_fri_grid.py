# -*- coding: utf-8 -*-
"""docs/244 Q374(工学・照合)・Q375(新規・セル 80)(2026-12-28 登録・ユーザー「実行」)。
データ = research/fetch_histdata.py で作った data_hist15/<SYM>_h1_hd.csv.gz(HistData の 1 分足・売値)。
Q374: 銘柄ごとの照合(Yahoo の日足との週次の相関 ≥ 0.98・ユーロ建ては EURUSD × 相手との月曜 24 時間の相関 ≥ 0.98)。
Q375: 10 銘柄 × 火〜金 × 買い・売り。その曜日の 4・6・8・10 UTC の足の始値で建て、24 時間後(無ければその後の最初の足)の始値で決済、4 本の合計 ÷ 4。費用は固定の置き。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q374_q375_new_fx_symbols_tue_fri_grid.py <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd
from math import comb
cum = int(sys.argv[1]); T = pd.Timestamp; pd.set_option("display.width", 260)
COST = {"USDSGD": 2.2, "SGDJPY": 3.6, "USDNOK": 4.0, "USDSEK": 4.0, "EURNOK": 4.0, "EURSEK": 4.0, "USDPLN": 6.0, "EURPLN": 6.0, "USDHUF": 8.0, "USDCZK": 10.0}   # 往復・bps(固定の置き)
NEW = ["USDNOK", "USDSEK", "EURNOK", "EURSEK", "USDPLN", "EURPLN", "USDHUF", "USDCZK"]; EUR = {"EURNOK": "USDNOK", "EURSEK": "USDSEK", "EURPLN": "USDPLN"}
def hd(sym): return pd.read_csv(os.path.join(ROOT, "data_hist15", f"{sym}_h1_hd.csv.gz"), parse_dates=["t"]).set_index("t")
H = {s: hd(s) for s in COST}
for s in COST: print(s, H[s].index.min(), "〜", H[s].index.max(), len(H[s]), flush=True)
# ---------------- Q374: 照合 ----------------
def mon24(o):
    t = o.index[(o.index.dayofweek == 0) & (o.index.hour == 4)]; t2 = t + pd.Timedelta(hours=24); ok = t2.isin(o.index); return pd.Series(o.reindex(t2[ok]).values / o.reindex(t[ok]).values - 1, index=t[ok])
ych = {}
try:
    import yfinance as yf
    for sym in NEW:
        try:
            y = yf.download(f"{sym}=X", start="2010-01-01", end="2026-11-15", interval="1d", progress=False, auto_adjust=False)["Close"]; y = (y.iloc[:, 0] if hasattr(y, "columns") else y).dropna(); y.index = pd.DatetimeIndex(y.index).tz_localize(None)
            h = H[sym]["close"]; hv = h.reindex(h.index.union(y.index)).ffill().shift(1).reindex(y.index).dropna(); y = y[hv.index]; wy = y.resample("W-FRI").last().pct_change().dropna(); wd = hv.resample("W-FRI").last().pct_change().dropna(); kk = wy.index.intersection(wd.index)
            if len(kk) < 200: raise ValueError(f"週の数が足りない({len(kk)})")
            ych[sym] = (round(float(np.corrcoef(wy[kk], wd[kk])[0, 1]), 4), len(kk))
        except Exception as ex: print("Yahoo 取得できず:", sym, repr(ex)[:100], flush=True)
except Exception as ex: print("yfinance を使えず:", repr(ex)[:100], flush=True)
dk = pd.read_csv("data_dukascopy/EURUSD_hour.csv.gz", parse_dates=["timestamp"]).set_index("timestamp").sort_index(); dk = dk[~dk.index.duplicated(keep="last")]; dk = dk[(dk.high > dk.low) | (dk.volume > 0)]; ech = {}
for e, u in EUR.items():
    j = H[e].index.intersection(H[u].index).intersection(dk.index); a = mon24(H[e]["open"].reindex(j)); b = mon24((dk["open"].reindex(j) * H[u]["open"].reindex(j))); k = a.index.intersection(b.index); ech[e] = (round(float(np.corrcoef(a[k], b[k])[0, 1]), 4), len(k))
rows = []; use = {"USDSGD": True, "SGDJPY": True}
for sym in ["USDNOK", "USDSEK", "USDPLN", "USDHUF", "USDCZK"]:
    y = ych.get(sym); ok = bool(y is not None and y[0] >= 0.98); use[sym] = ok; rows.append(dict(symbol=sym, yahoo_weekly_corr=y[0] if y else np.nan, yahoo_weeks=y[1] if y else 0, cross_corr=np.nan, cross_weeks=0, use=ok))
for sym, u in EUR.items():
    y = ych.get(sym); c = ech[sym]; ok = bool(c[0] >= 0.98 and (y is None or y[0] >= 0.98) and (y is not None or use[u])); use[sym] = ok   # 訂正(docs/244 12/28): 登録どおり、ユーロ建ては自分の 2 つの照合で判断する(相手の USD 建てが Yahoo との照合で落ちても、(2) を満たせば使う)。Yahoo が取れなかった時だけ相手の可否を見る; rows.append(dict(symbol=sym, yahoo_weekly_corr=y[0] if y else np.nan, yahoo_weeks=y[1] if y else 0, cross_corr=c[0], cross_weeks=c[1], use=ok))
C = pd.DataFrame(rows); C.to_csv("results/q374_histdata_check.csv", index=False); print("== Q374 照合 =="); print(C.to_string(index=False)); SY = [s for s in COST if use[s]]; print("使う銘柄:", SY, flush=True)
# ---------------- Q375: 火〜金 × 買い・売り ----------------
WN = (("見ていなかった時期 2010-06〜2015-12", "2010-06-01", "2015-12-31"), ("前の窓 2016-01〜2021-09", "2016-01-01", "2021-09-30"), ("探索 2021-10〜2024-12", "2021-10-01", "2024-12-31"), ("OOS 2025-01〜2026-11", "2025-01-01", "2026-11-30"))
def day_series(sym, dow):
    """その曜日の 4・6・8・10 UTC の足の始値で買い → 24 時間後(無ければその後の最初の足)の始値で決済。粗利(費用の前)の 4 本の合計 ÷ 4 と、建てた本数。"""
    o = H[sym]["open"]; idx = o.index; v = o.values; out = {}
    for hr in (4, 6, 8, 10):
        t = idx[(idx.dayofweek == dow) & (idx.hour == hr)]; pos = np.searchsorted(idx.values, (t + pd.Timedelta(hours=24)).values, side="left"); ok = pos < len(idx); e = v[np.searchsorted(idx.values, t.values)][ok]; x = v[pos[ok]]
        for d, r in zip(t[ok].normalize(), x / e - 1): out.setdefault(d, []).append(r)
    s = pd.Series({d: sum(r) / 4 for d, r in out.items()}).sort_index(); n = pd.Series({d: len(r) for d, r in out.items()}).sort_index(); return s, n
def ev(x, a, b):
    y = x[a:b]; m = y.groupby(pd.PeriodIndex(y.index, freq="M")).sum(); k = int((m > 0).sum()); n = len(m)
    return dict(mean_bps=round(float(y.mean()) * 1e4, 2) if len(y) else np.nan, months=n, plus=k, p=sum(comb(n, i) for i in range(k, n + 1)) / 2 ** n if n else 1.0)
thr = 0.05 / (cum + 80); rows = []; DN = {1: "火", 2: "水", 3: "木", 4: "金"}
for sym in SY:
    c = COST[sym] / 1e4
    for dow in (1, 2, 3, 4):
        g, n = day_series(sym, dow); cst = c * n / 4
        for side, sgn in (("買い", 1.0), ("売り", -1.0)):
            net = sgn * g - cst; half = sgn * g - cst / 2; r = dict(symbol=sym, dow=DN[dow], side=side, days=len(net))
            for wn, a, b in WN:
                z = ev(net, a, b); tag = wn.split()[0]; r.update({f"{k}_{tag}": v for k, v in z.items()})
            zi = ev(half, "2021-10-01", "2024-12-31"); r["mean_bps_探索_費用半分"] = zi["mean_bps"]; r["p_探索_費用半分"] = zi["p"]
            r["pass"] = bool(r["p_探索"] < thr and r["plus_前の窓"] / max(r["months_前の窓"], 1) >= 0.5 and r["mean_bps_探索"] > 0 and r["mean_bps_OOS"] > 0); rows.append(r)
R = pd.DataFrame(rows).sort_values("p_探索").reset_index(drop=True); R.to_csv("results/q375_new_fx_symbols_tue_fri_grid.csv", index=False)
n05 = int((R["p_探索"] < 0.05).sum()); print("== Q375 =="); print("セル", len(R), "・通過", int(R["pass"].sum()), "・p < 0.05 のセル", n05, "(偶然の期待", round(len(R) * 0.05, 1), ")・閾値", f"{thr:.2e}")
cols = ["symbol", "dow", "side", "mean_bps_探索", "plus_探索", "months_探索", "p_探索", "mean_bps_前の窓", "plus_前の窓", "months_前の窓", "mean_bps_OOS", "mean_bps_見ていなかった時期", "plus_見ていなかった時期", "months_見ていなかった時期", "mean_bps_探索_費用半分", "pass"]
print(R[cols].head(12).to_string(index=False)); pos = R[(R["mean_bps_探索"] > 0)]; print("探索の窓で平均がプラスのセル:", len(pos), "/", len(R), "・うち前の窓もプラス:", int((pos["mean_bps_前の窓"] > 0).sum()), "・うち見ていなかった時期もプラス:", int((pos["mean_bps_見ていなかった時期"] > 0).sum()), "・4 つの窓すべてプラス:", int(((R["mean_bps_探索"] > 0) & (R["mean_bps_前の窓"] > 0) & (R["mean_bps_OOS"] > 0) & (R["mean_bps_見ていなかった時期"] > 0)).sum()))
print("費用を半分にした場合に探索の p < 0.05 のセル:", int((R["p_探索_費用半分"] < 0.05).sum())); print("セル", len(R), "・累積", cum, "→", cum + len(R))

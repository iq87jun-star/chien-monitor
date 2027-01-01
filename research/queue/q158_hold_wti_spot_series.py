# -*- coding: utf-8 -*-
"""docs/244 Q158(診断・セル 0・2026-11-05 登録): Hold WTI(と BRENT)の参照系列を Yahoo の期近先物(CL=F・BZ=F)から Dukascopy の CFD の 1 時間足に替えて、5 年の成績と FN 14166201 の保有区間の実 vs 系列を取り直す。
日足の終値 = 各日(UTC・平日)の最後の足の終値。式は recentfit_screen.hold_cell と同じ(終値→終値・月初 5 bps・±上限)。データの継ぎ足し = forward/q20_monitor_data/WTI_*.csv(2026-09〜11)。
使い方: cd research && python3 -W ignore queue/q158_hold_wti_spot_series.py   出力: results/q158_*.csv"""
import os, sys, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
import numpy as np, pandas as pd, recentfit_screen as base
T = pd.Timestamp; base.DATA = os.path.join(ROOT, "data_live"); A, B = T("2021-10-01"), T("2026-08-31")
def cfd(sym):
    d = pd.read_csv(f"data_dukascopy/{sym}_hour.csv.gz", parse_dates=["timestamp"]).set_index("timestamp"); parts = [d] + [pd.read_csv(f, parse_dates=["t"]).set_index("t") for f in sorted(glob.glob(f"forward/q20_monitor_data/{sym}_*_bid.csv"))]
    h = pd.concat(parts).sort_index(); h = h[~h.index.duplicated()]; h = h[(h.high > h.low) & (h.index.dayofweek <= 4)]; return h, h.close.groupby(h.index.normalize()).last()
def hold(c):
    s = base.clip(c.pct_change().dropna()); first = pd.Series(s.index, index=s.index).groupby(pd.PeriodIndex(s.index, freq="M")).min(); s.loc[s.index.isin(first.values)] -= 5e-4; return s
def score(s, a=A, b=B):
    x = s[a:b]; m = x.groupby(pd.PeriodIndex(x.index, freq="M")).sum() * 100; c = x.cumsum(); y = x.groupby(x.index.year).sum() * 100
    return dict(total=round(x.sum() * 100, 1), sharpe=round(x.mean() / x.std() * np.sqrt(252), 2), maxdd=round(float((c - c.cummax()).min()) * 100, 1), worst_month=round(m.min(), 1), plus_months=f"{int((m > 0).sum())}/{len(m)}", **{f"y{k}": round(v, 1) for k, v in y.items()})
fut = base.hold_cell("WTI"); fut.index = pd.DatetimeIndex(fut.index).normalize(); hW, cW = cfd("WTI"); hB, cB = cfd("BRENT"); sW, sB = hold(cW), hold(cB)
rows = [dict(series="WTI 先物(CL=F・これまで)", **score(fut)), dict(series="WTI CFD(Dukascopy)", **score(sW)), dict(series="BRENT CFD(Dukascopy)", **score(sB))]
rows += [dict(series=f"{n}・全期間 2018-01〜2026-08", **score(s, T("2018-01-02"), B)) for n, s in (("WTI 先物", fut), ("WTI CFD", sW), ("BRENT CFD", sB))]
D = pd.DataFrame(rows); D.to_csv("results/q158_hold_wti_score.csv", index=False); pd.set_option("display.width", 260); print(D.to_string(index=False))
j = fut.index.intersection(sW.index); j = j[(j >= A) & (j <= B)]; print("日次の相関(先物 対 CFD):", round(float(np.corrcoef(fut[j], sW[j])[0, 1]), 3), "・月次:", round(float(np.corrcoef(*[s[j].groupby(pd.PeriodIndex(j, freq='M')).sum() for s in (fut, sW)])[0, 1]), 3))
dm = ((fut[j] - sW[j]).groupby(pd.PeriodIndex(j, freq="M")).sum() * 100); print("月ごとの差(先物 − CFD・%): 平均", round(dm.mean(), 2), "・プラスの月", int((dm > 0).sum()), "/", len(dm)); dm.round(2).to_csv("results/q158_monthly_diff.csv")
yc = pd.DataFrame(dict(fut=(1 + fut[j]).groupby(j.year).prod() - 1, cfd=(1 + sW[j]).groupby(j.year).prod() - 1)) * 100
# 実 vs 系列
out = []; fc = base.load_daily("WTI")["close"]; fc.index = pd.DatetimeIndex(fc.index).normalize()
for ac in ("14166201", "6104739"):
    p = pd.read_csv(f"ops_inbox/{ac}/positions.csv", encoding="utf-8-sig"); p = p[p.symbol.astype(str).str.contains("OIL|WTI|XTI|USOUSD|USO", case=False, regex=True)]
    for r in p.itertuples():
        t0, t1 = pd.to_datetime(r.open_time), pd.to_datetime(r.close_time)                                  # 業者の時刻(EET/EEST)→ UTC
        u0, u1 = [t.tz_localize("Europe/Athens", ambiguous=True, nonexistent="shift_forward").tz_convert("UTC").tz_localize(None) for t in (t0, t1)]
        if (u1 - u0).days < 1: continue
        real = r.close_price / r.open_price - 1; hp = [hW.open.asof(u.floor("h")) for u in (u0, u1)]; h_ = hp[1] / hp[0] - 1; f_ = fc.asof(u1.normalize()) / fc.asof(u0.normalize()) - 1
        out.append(dict(acct=ac[-4:], symbol=r.symbol, open_utc=u0, close_utc=u1, days=(u1 - u0).days, entry=r.open_price, cfd_entry=round(hp[0], 3), real_bps=round(real * 1e4), cfd_hour_bps=round(h_ * 1e4), fut_daily_bps=round(f_ * 1e4), real_minus_cfd=round((real - h_) * 1e4), real_minus_fut=round((real - f_) * 1e4)))
E = pd.DataFrame(out); E.drop(columns=[]).to_csv("results/q158_real_vs_series.csv", index=False); print(E.to_string(index=False))

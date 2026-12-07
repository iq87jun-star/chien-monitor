"""D7: IG 証券の指数に、月曜(I1)と荒れた週の夜(I2)を当てる。使い方: python3 -I ig_candidates.py <data_dukascopy> <data_ext>"""
import sys, os, math, datetime as dt
import numpy as np, pandas as pd, holidays
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio_kelly as P, new_ideas as NI6
TEN = ("US500", "NAS100", "GER40"); REF = ("JP225", "AUS200", "HK50", "EUSTX50", "UK100", "US30")
COST = lambda s: 3e-4 if s in ("US500", "NAS100", "US30") else 4e-4
nyse = holidays.NYSE(years=range(2016, 2027))
def i1(s):
    m = P.hourly(s); out = {}
    for mon in pd.date_range(P.P0, P.P1, freq="W-MON"):
        d = mon.date()
        if (d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 3) or d in nyse: continue
        t0, t1 = mon + pd.Timedelta(hours=13), mon + pd.Timedelta(hours=37)
        if t0 in m.index and t1 in m.index: out[mon] = (m.at[t1, "open"] - m.at[t0, "open"]) / m.at[t0, "open"] - COST(s)
    return pd.Series(out)
V = None
def i2(s):
    global V
    if V is None:
        x = pd.read_csv(f"{sys.argv[2]}/VIX_History.csv"); x["d"] = pd.to_datetime(x.DATE, format="%m/%d/%Y"); V = x.set_index("d").CLOSE.astype(float)
    m = P.hourly(s); out = {}
    for mon in pd.date_range(P.P0, P.P1, freq="W-MON"):
        pv = V[V.index < mon]
        if not len(pv) or (mon - pv.index[-1]).days > 4 or pv.iloc[-1] <= 25: continue
        mult = 2.0 if pv.iloc[-1] > 30 else 1.0; t0, t1 = mon + pd.Timedelta(hours=20), mon + pd.Timedelta(hours=37)
        if t0 in m.index and t1 in m.index: out[mon] = mult * ((m.at[t1, "open"] - m.at[t0, "open"]) / m.at[t0, "open"] - COST(s))
    return pd.Series(out)
if __name__ == "__main__":
    S = {}
    for lab, fn in (("I1 月曜の指数", i1), ("I2 荒れた週の夜", i2)):
        print(f"== {lab} ==")
        for s in TEN + REF:
            r = fn(s)
            if r.empty: print(f"{lab[:2]} {s}: 該当なし"); continue
            r.index = pd.DatetimeIndex(r.index); S[f"{lab[:2]}_{s}"] = r
            print(("" if s in TEN else "(参考 2018〜)"), end=""); NI6.screen27(f"{lab[:2]} {s}", r)
    print("\n== 参考: 曜日別(13 UTC 建て 24 時間・費用後・bps)と、2020 年を除いた月曜 ==")
    for s_ in TEN:
        m = P.hourly(s_); row = []
        for wd in range(5):
            v = []
            for d in pd.date_range(P.P0, P.P1):
                if d.weekday() != wd: continue
                t0, t1 = d + pd.Timedelta(hours=13), d + pd.Timedelta(hours=37 if wd < 4 else 13 + 72)
                if t0 in m.index and t1 in m.index: v.append((m.at[t1, "open"] - m.at[t0, "open"]) / m.at[t0, "open"] - COST(s_))
            v = np.array(v); row.append(f"{'月火水木金'[wd]} {v.mean()*1e4:+.1f}(t {v.mean()/v.std()*math.sqrt(len(v)):.1f})")
        x = S[f"I1_{s_}"]; x = x[x.index.year != 2020]
        print(f"{s_}: " + " / ".join(row) + f" | 月曜(2020 年除く){x.mean()*1e4:+.1f} bps t {x.mean()/x.std()*math.sqrt(len(x)):.2f}")
    D = pd.DataFrame(S); D.to_csv(os.path.join(P.HERE, "results", "ig_candidates_daily.csv"))
    R, W = P.matrix("国内", ["M4 月曜の円クロス", "NK 仲値の売り", "NI 荒れた週の夜の指数"])
    J = R.join(D[[c for c in D.columns if c.split("_")[1] in TEN]], how="outer").fillna(0.0); wk = J.groupby(J.index.to_period("W-SUN")).sum()
    print("\n週次の相関:"); print(wk.corr().round(2).to_string())

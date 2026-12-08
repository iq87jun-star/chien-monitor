"""D8: 商品の順張り(TSMOM)と金の買い持ち(事前登録 = D8_commodities.md §0)。
使い方: python3 -I commodities.py <data_dukascopy> <data_ext>   出力: results/commodities_daily.csv
"""
import sys, os, math
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio_kelly as P
import new_ideas as NI
END = pd.Timestamp("2025-12-31"); COST = dict(XAUUSD=3e-4, WTI=6e-4, XAGUSD=6e-4, BRENT=6e-4, USTBOND=3e-4, BUND=3e-4)
def daily(sym):
    f = f"{P.D}/{sym}_day.csv"
    if os.path.exists(f):
        s = pd.read_csv(f, parse_dates=["timestamp"]).set_index("timestamp").close
    else:
        h = P.hourly(sym); s = h.close.groupby(h.index.normalize()).last()
    s = s[s.index.weekday < 5]; return s[s.diff() != 0].dropna()
def tsmom(sym, fin):
    c = daily(sym); me = c.groupby(c.index.to_period("M")).last()
    sig = sum(np.sign(me / me.shift(lb) - 1) for lb in (1, 3, 6, 12)); pos_m = np.sign(sig).shift(1)   # 前月末で決めて当月に持つ
    pos = pd.Series(c.index.to_period("M").map(pos_m), index=c.index).astype(float)
    r = c.pct_change(); prev = pos.shift(1)    # その日の損益は前日の終値で持っていた向き
    gap = c.index.to_series().diff().dt.days.fillna(1)
    ret = prev * r - prev.abs() * fin / 365 * gap - (pos - prev).abs().fillna(0) * COST[sym]
    ret = ret[(prev.fillna(0) != 0) | (pos.fillna(0) != 0)].dropna()
    return ret[(ret.index >= P.P0) & (ret.index <= END)], pos
def hold(sym, fin):
    c = daily(sym); r = c.pct_change() - fin / 365 * c.index.to_series().diff().dt.days
    return r[(r.index >= P.P0) & (r.index <= END)].dropna()

if __name__ == "__main__":
    P.X = sys.argv[2]; NI.N.P.X = sys.argv[2]; P.P1 = END
    S = {}
    for fin in (0.04, 0.02, 0.06):
        print(f"\n===== 保有の金利 年 {fin:.0%} =====")
        for sym, main in (("XAUUSD", 1), ("WTI", 1), ("XAGUSD", 0), ("BRENT", 0), ("USTBOND", 0), ("BUND", 0)):
            r, pos = tsmom(sym, fin); print(("" if main else "(参考)") + f"T {sym}: 年あたり {r.mean()*252*100:+.1f}%(1 倍)", end=" | "); NI.screen27(f"T {sym}", r)
            if fin == 0.04: S[f"T_{sym}"] = r
        h = hold("XAUUSD", fin); print(f"(比較)H XAUUSD: 年あたり {h.mean()*252*100:+.1f}%", end=" | "); NI.screen27("H XAUUSD", h)
        if fin == 0.04: S["H_XAUUSD"] = h
    D = pd.DataFrame(S); D.to_csv(os.path.join(P.HERE, "results", "commodities_daily.csv"))
    # 向きの内訳(金)
    r, pos = tsmom("XAUUSD", 0.04); pm = pos.groupby(pos.index.to_period("M")).first()
    pm = pm[(pm.index >= P.P0.to_period("M")) & (pm.index <= END.to_period("M"))]
    print(f"\n金 TSMOM の月: 買い {(pm>0).sum()} / 売り {(pm<0).sum()} / なし {(pm==0).sum()}")
    for k, lab in ((1, "買い"), (-1, "売り")):
        x = r[pos.shift(1).reindex(r.index) == k]; print(f"  {lab}の日: n {len(x)} 平均 {x.mean()*1e4:+.2f} bps 年あたり {x.mean()*252*100:+.1f}%")
    # M4・NK との週次の相関
    R, W = P.matrix("国内", ["M4 月曜の円クロス", "NK 仲値の売り"])
    J = R.join(D, how="outer").fillna(0.0); J = J[J.index <= END]; wk = J.groupby(J.index.to_period("W-SUN")).sum()
    print("\n週次の相関:"); print(wk.corr().round(2).to_string())

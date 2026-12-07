"""D5: 新しい手法 4 本の検定(事前登録 = D5_new_methods.md §0)。
使い方: python3 -I new_methods.py <data_dukascopy> <data_ext>   出力: results/new_methods_daily.csv(手法別の日次リターン)
"""
import sys, os, math, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd, holidays, jpholiday
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio_kelly as P

LON, NY = ZoneInfo("Europe/London"), ZoneInfo("America/New_York")
COST = dict(EURUSD=0.5e-4, GBPUSD=1.2e-4, AUDUSD=1.0e-4, NZDJPY=1.2e-2, CADJPY=1.6e-2, CHFJPY=1.8e-2, EURGBP=1.2e-4, IDX=3e-4)
H = {}
def hourly(s):
    if s not in H: H[s] = P.hourly(s)
    return H[s]
def utc_naive(local): return pd.Timestamp(local.astimezone(dt.timezone.utc).replace(tzinfo=None))
def price_at(m, t):   # t 時点の値 = その時刻に始まる足の始値
    return m.at[t, "open"] if t in m.index else None

def n1():
    """月末のロンドン値決め前: 最終営業日 15:00 → 16:00 ロンドン時間に EURUSD・GBPUSD・AUDUSD を買う。"""
    uk = holidays.UK(years=range(2016, 2027)); out = {}; ref = {}
    for mstart in pd.date_range(P.P0, P.P1, freq="MS"):
        last = mstart + pd.offsets.MonthEnd(0)
        while last.weekday() > 4 or last.date() in uk: last -= pd.Timedelta(days=1)
        t0 = utc_naive(dt.datetime(last.year, last.month, last.day, 15, tzinfo=LON)); t1 = t0 + pd.Timedelta(hours=1)
        rs = []
        for s in ("EURUSD", "GBPUSD", "AUDUSD"):
            m = hourly(s); a, b = price_at(m, t0), price_at(m, t1)
            if a and b: rs.append((b - a) / a - COST[s] / a * (1 if "JPY" not in s else 1))
        if rs: out[last.normalize()] = np.mean(rs)
    return pd.Series(out, name="N1")
def stocks_up(month_end):
    m = hourly("US500"); s = m.close[(m.index >= month_end.replace(day=1)) & (m.index <= month_end + pd.Timedelta(hours=16))]
    p = m.close[m.index < month_end.replace(day=1)]
    return (s.iloc[-1] > p.iloc[-1]) if len(s) and len(p) else None

def n2():
    """月曜の円クロスの横展開(NZDJPY・CADJPY・CHFJPY)。M4 と同じ規則。"""
    rows = {}
    for sym in ("NZDJPY", "CADJPY", "CHFJPY"):
        b = pd.read_csv(f"{P.D}/{sym}_hour.csv.gz", parse_dates=["timestamp"]).set_index("timestamp"); b = b[b.volume > 0]
        a = pd.read_csv(f"{P.D}/{sym}_hour_ask.csv.gz", parse_dates=["timestamp"]).set_index("timestamp").reindex(b.index)
        m = pd.DataFrame({c: ((b[c] + a[c]) / 2).fillna(b[c]) for c in ("open", "high", "low", "close")}); m["bid_low"] = b.low
        tr = pd.concat([m.high - m.low, (m.high - m.close.shift()).abs(), (m.low - m.close.shift()).abs()], axis=1).max(axis=1); m["atr"] = tr.rolling(24).mean().shift(1)
        dclose = m.close.resample("D").last().dropna(); dclose = dclose[dclose.index.weekday < 5]; sma = dclose.rolling(200).mean()
        for mon in pd.date_range(P.P0, P.P1, freq="W-MON"):
            d = mon.date()
            if (d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 3) or jpholiday.is_holiday(d) or jpholiday.is_holiday(d + dt.timedelta(1)): continue
            if sym == "NZDJPY" and (d in holidays.NZ(years=d.year) or d in holidays.AU(subdiv="NSW", years=d.year)): continue
            pc, ps = dclose[dclose.index < mon], sma[sma.index < mon]
            f = 0.5 if len(ps) and not math.isnan(ps.iloc[-1]) and pc.iloc[-1] >= ps.iloc[-1] else 1.0
            for h in (4, 6, 8, 10):
                t0 = mon + pd.Timedelta(hours=h); t1 = t0 + pd.Timedelta(hours=24)
                if t0 not in m.index or t1 not in m.index or math.isnan(m.at[t0, "atr"]): continue
                e = m.at[t0, "open"]; stop = e - max(3 * m.at[t0, "atr"], 0.10); seg = m.loc[t0:t1 - pd.Timedelta(hours=1)]
                x = (stop - 0.01) if (seg.bid_low <= stop).any() else m.at[t1, "open"]
                rows[mon] = rows.get(mon, 0.0) + ((x - e) / e - COST[sym] / e) * f / 4 / 3
    return pd.Series(rows, name="N2")

def nyse_days():
    hol = holidays.NYSE(years=range(2016, 2027))
    return [d for d in pd.date_range("2016-10-01", "2026-09-30") if d.weekday() < 5 and d.date() not in hol]
def n3():
    """指数の月替わり: 月の最終営業日の NY 16:00 に買い、翌月の第 3 営業日の NY 16:00 に決済。"""
    days = nyse_days(); bym = {}
    for d in days: bym.setdefault((d.year, d.month), []).append(d)
    keys = sorted(bym); out = {}
    for k0, k1 in zip(keys, keys[1:]):
        d0, d1 = bym[k0][-1], bym[k1][2]
        if not (P.P0 <= d0 <= P.P1): continue
        t0 = utc_naive(dt.datetime(d0.year, d0.month, d0.day, 16, tzinfo=NY)); t1 = utc_naive(dt.datetime(d1.year, d1.month, d1.day, 16, tzinfo=NY))
        rs = []
        for s in ("US500", "NAS100"):
            m = hourly(s); a, b = price_at(m, t0), price_at(m, t1)
            if a and b: rs.append((b - a) / a - COST["IDX"])
        if rs: out[d0] = np.mean(rs)
    return pd.Series(out, name="N3")
def n4():
    """EURGBP の夜の売り: 平日 14 UTC(23:00 JST)に売り、21 UTC(06:00 JST)に買い戻す。"""
    m = hourly("EURGBP"); out = {}
    for d in pd.date_range(P.P0, P.P1):
        if d.weekday() > 4: continue
        t0, t1 = d + pd.Timedelta(hours=14), d + pd.Timedelta(hours=21)
        a, b = price_at(m, t0), price_at(m, t1)
        if a and b: out[d] = (a - b) / a - COST["EURGBP"] / a
    return pd.Series(out, name="N4")

if __name__ == "__main__":
    S = {}
    for name, fn, lab in (("N1", n1, "N1 月末の値決め前のドル売り"), ("N2", n2, "N2 月曜の円クロスの横展開"), ("N3", n3, "N3 指数の月替わり"), ("N4", n4, "N4 EURGBP の夜の売り")):
        s = fn(); S[name] = s
        P.screen(lab, pd.DataFrame({"ret": s}))
    # 参考(合否に使わない)
    s = S["N1"]; up = pd.Series({d: stocks_up(d) for d in s.index})
    for flag in (True, False):
        x = s[up == flag]; print(f"  参考 N1 株高の月={flag}: n {len(x)} 平均 {x.mean()*1e4:+.2f} bps t {x.mean()/x.std()*math.sqrt(len(x)):.2f}")
    for k in ("EURUSD", "GBPUSD", "AUDUSD"): pass
    D = pd.DataFrame(S); D.to_csv(os.path.join(P.HERE, "results", "new_methods_daily.csv"))
    # 既存 3 本との相関(日次・同じ日の損益)
    R, W = P.matrix("国内", ["M4 月曜の円クロス", "NK 仲値の売り", "NI 荒れた週の夜の指数"])
    J = R.join(D, how="outer").fillna(0.0)
    print("\n日次の相関(両方に取引がある日に限らない・0 埋め):"); print(J.corr().round(2).to_string())
    wk = J.groupby(J.index.to_period("W-SUN")).sum(); print("\n週次の相関:"); print(wk.corr().round(2).to_string())

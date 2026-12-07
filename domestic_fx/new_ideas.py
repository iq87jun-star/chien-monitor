"""D6: 新しく考えた 4 本の検定(事前登録 = D6_new_ideas.md §0)。
使い方: python3 -I new_ideas.py <data_dukascopy> <data_ext>   出力: results/new_ideas_daily.csv
"""
import sys, os, math, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd, holidays
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio_kelly as P
import new_methods as N

NY, LON = ZoneInfo("America/New_York"), ZoneInfo("Europe/London")
IDXC = 3e-4; W4 = {"GBPJPY": 0.260, "EURJPY": 0.266, "AUDJPY": 0.215, "USDJPY": 0.258}; C4COST = dict(USDJPY=0.4, EURJPY=0.6, GBPJPY=1.1, AUDJPY=0.8)
def ny(d, h): return N.utc_naive(dt.datetime(d.year, d.month, d.day, h, tzinfo=NY))
def px(s, t): return N.price_at(N.hourly(s), t)
DAYS = N.nyse_days()
def us500_close(d): return px("US500", ny(d, 16))

def c1():
    bym = {}
    for d in DAYS: bym.setdefault((d.year, d.month), []).append(d)
    keys = sorted(bym); out = {}
    for k0, k1 in zip(keys, keys[1:]):
        ds = bym[k1]; prev_end = bym[k0][-1]; t4, last = ds[-5], ds[-1]
        if not (P.P0 <= last <= P.P1): continue
        a, b = us500_close(prev_end), us500_close(t4)
        if not a or not b: continue
        mtd = b / a - 1
        if abs(mtd) <= 0.03: continue
        sgn = -1 if mtd > 0 else 1; rs = []
        for s in ("US500", "NAS100"):
            e, x = px(s, ny(t4, 16)), px(s, ny(last, 16))
            if e and x: rs.append(sgn * (x - e) / e - IDXC)
        if rs: out[last] = np.mean(rs)
    return pd.Series(out, name="C1")
def c2():
    V = pd.read_csv(f"{N.P.X}/VIX_History.csv" if hasattr(N.P, "X") else sys.argv[2] + "/VIX_History.csv")
    V["d"] = pd.to_datetime(V.DATE, format="%m/%d/%Y"); v = V.set_index("d").CLOSE.astype(float)
    sig = v[(v >= 25) & (v >= 1.15 * v.shift(1))]
    dayset = DAYS; out = {}; busy_until = pd.Timestamp("1900-01-01")
    for d in sig.index:
        if not (P.P0 <= d <= P.P1): continue
        nxt = [x for x in dayset if x > d][:3]
        if len(nxt) < 3 or nxt[0] <= busy_until: continue
        e0, x0 = nxt[0], nxt[2]; rs = []
        for s in ("US500", "NAS100"):
            e, x = px(s, ny(e0, 10)), px(s, ny(x0, 16))
            if e and x: rs.append((x - e) / e - IDXC)
        if rs: out[x0] = np.mean(rs); busy_until = x0
    return pd.Series(out, name="C2")
def c3():
    uk = holidays.UK(years=range(2016, 2027)); out = {}
    for mstart in pd.date_range(P.P0, P.P1, freq="MS"):
        last = mstart + pd.offsets.MonthEnd(0)
        while last.weekday() > 4 or last.date() in uk: last -= pd.Timedelta(days=1)
        t0 = N.utc_naive(dt.datetime(last.year, last.month, last.day, 15, tzinfo=LON)); t1 = t0 + pd.Timedelta(hours=1)
        prevm = [d for d in DAYS if d < mstart]
        if not prevm: continue
        a = us500_close(prevm[-1]); b = px("US500", t0)
        e, x = px("USDJPY", t0), px("USDJPY", t1)
        if not (a and b and e and x): continue
        sgn = -1 if b > a else 1
        out[last.normalize()] = sgn * (x - e) / e - 0.6 * 0.01 / e
    return pd.Series(out, name="C3")
def c4():
    out = {}
    for i in range(1, len(DAYS) - 1):
        d0, d1 = DAYS[i - 1], DAYS[i]
        if d1.weekday() == 4 or not (P.P0 <= d1 <= P.P1): continue
        a, b = us500_close(d0), us500_close(d1)
        if not a or not b or b / a - 1 > -0.015: continue
        t0 = (d1 + pd.Timedelta(days=1)) + pd.Timedelta(hours=0); t1 = t0 + pd.Timedelta(hours=24)
        r = 0.0; ok = 0
        for s, w in W4.items():
            e, x = px(s, t0), px(s, t1)
            if e and x: r += w * ((x - e) / e - C4COST[s] * 0.01 / e); ok += 1
        if ok == 4: out[t0.normalize()] = r
    return pd.Series(out, name="C4")

def screen27(name, s):
    r = s[(s.index >= P.P0) & (s.index <= P.P1)]; a, b = r[r.index < P.HALF], r[r.index >= P.HALF]
    yr = r.groupby(r.index.year).sum(); ys = [y for y in range(2017, 2027) if y in yr.index or True]
    pos = sum(yr.get(y, 0) > 0 for y in ys); act = sum(y in yr.index for y in ys)
    last = r[r.index >= P.P1 - pd.Timedelta(days=365)].sum(); t = r.mean() / r.std() * math.sqrt(len(r))
    ok = dict(a=r.mean() > 0 and a.mean() > 0 and b.mean() > 0, b=pos >= math.ceil(0.7 * act), c=t >= 2.7, d=last >= 0)
    print(f"{name}: 回数 {len(r)} 平均 {r.mean()*1e4:+.2f} bps(前半 {a.mean()*1e4:+.2f} n{len(a)} / 後半 {b.mean()*1e4:+.2f} n{len(b)})t {t:.2f} 勝率 {100*(r>0).mean():.1f}% プラスの年 {pos}/{act} 直近 12 か月 {last*1e4:+.0f} bps → {'合格' if all(ok.values()) else '不合格 ' + str([k for k, v in ok.items() if not v])}")
    print("     年別(bps): " + " ".join(f"{str(y)[2:]}:{v*1e4:+.0f}" for y, v in yr.items()))
    return all(ok.values())

if __name__ == "__main__":
    P.X = sys.argv[2]; N.P.X = sys.argv[2]
    S = {}
    for k, fn, lab in (("C1", c1, "C1 指数の月末リバランス"), ("C2", c2, "C2 恐怖の日の翌日の指数買い"), ("C3", c3, "C3 月末のドル円のヘッジ戻し"), ("C4", c4, "C4 米株急落の翌日の円クロス買い")):
        S[k] = fn(); screen27(lab, S[k])
    D = pd.DataFrame(S); D.to_csv(os.path.join(P.HERE, "results", "new_ideas_daily.csv"))
    # 参考(合否に使わない): C1 の向き別、C3 の向き別
    s = S["C1"]; print(f"  参考 C1: 建てた月 {len(s)} / 平均 {s.mean()*1e4:+.1f} bps")
    R, W = P.matrix("国内", ["M4 月曜の円クロス", "NK 仲値の売り", "NI 荒れた週の夜の指数"])
    J = R.join(D, how="outer").fillna(0.0); wk = J.groupby(J.index.to_period("W-SUN")).sum()
    print("\n週次の相関:"); print(wk.corr().round(2).to_string())

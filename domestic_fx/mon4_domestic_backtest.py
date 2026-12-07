"""D3: 月曜の円クロス 4 本(Mon4・EA Chien_Mon4_Domestic v1.00 と同じ規則)を、国内の費用で一から組み直したバックテスト。
prop branch の口座モデル(q187〜q199)とは独立に書いた再現。新しい探索ではない(型・時刻・損切り・200 日線は既存の値のまま)。

規則: 月曜 4・6・8・10 UTC の足の始値で 1/4 ずつ買い、24 時間後の足の始値で決済。損切り = 建値 − max(3.0 × ATR(H1, 24), 10 pip)。
200 日線: 前営業日(通常は金曜)の日足終値が 200 日単純平均以上なら × 0.5(C1)。休む日: 12/20〜1/3、日本の祝日の月曜 + 翌火曜が祝日の月曜(円の銘柄)、
豪 NSW・NZ の祝日の月曜(AUD の銘柄)。価格 = Dukascopy H1 の bid と ask の中値。費用 = 往復(pip)を建値から差し引く。損切りの約定は 損切り値 − 1 pip(すべり)。
スワップは含めない(円クロスの買いは受け取り側 = 上振れ要因)。
使い方: python3 -I mon4_domestic_backtest.py <data_dukascopy の場所>   出力: results/mon4_domestic_shots.csv・results/mon4_domestic_weekly.csv
"""
import sys, os, math, statistics, collections, datetime as dt
import numpy as np, pandas as pd, holidays, jpholiday

HERE = os.path.dirname(os.path.abspath(__file__)); D = sys.argv[1]
W = {"GBPJPY": 0.260, "EURJPY": 0.266, "AUDJPY": 0.215, "USDJPY": 0.258}
HOURS = (4, 6, 8, 10); PIP = 0.01
COSTS = {"国内・基本": dict(USDJPY=0.4, EURJPY=0.6, GBPJPY=1.1, AUDJPY=0.8),
         "国内・厳しめ": dict(USDJPY=0.8, EURJPY=1.2, GBPJPY=2.2, AUDJPY=1.6),
         "プロップ研究の仮定(往復 3 pip)": dict(USDJPY=3.0, EURJPY=3.0, GBPJPY=3.0, AUDJPY=3.0)}
AUNZ = {}
def aunz_holiday(d):
    y = d.year
    if y not in AUNZ: AUNZ[y] = (holidays.AU(subdiv="NSW", years=y), holidays.NZ(years=y))
    return d in AUNZ[y][0] or d in AUNZ[y][1]
def skip(sym, d):
    if (d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 3): return "年末年始"
    if jpholiday.is_holiday(d) or jpholiday.is_holiday(d + dt.timedelta(1)): return "日本の祝日"
    if "AUD" in sym and aunz_holiday(d): return "豪NZの祝日"
    return None

def load(sym):
    b = pd.read_csv(f"{D}/{sym}_hour.csv.gz", parse_dates=["timestamp"]).set_index("timestamp")
    a = pd.read_csv(f"{D}/{sym}_hour_ask.csv.gz", parse_dates=["timestamp"]).set_index("timestamp")
    b = b[b.volume > 0]; a = a.reindex(b.index)
    m = pd.DataFrame({c: (b[c] + a[c]) / 2 for c in ("open", "high", "low", "close")}).dropna()
    m["bid_low"] = b["low"].reindex(m.index)
    tr = pd.concat([m.high - m.low, (m.high - m.close.shift()).abs(), (m.low - m.close.shift()).abs()], axis=1).max(axis=1)
    m["atr_prev"] = tr.rolling(24).mean().shift(1)   # 直前の確定 24 本(EA の iATR シフト 1)
    dd = pd.read_csv(f"{D}/{sym}_day.csv", parse_dates=["timestamp"]).set_index("timestamp")["close"]
    sma = dd.rolling(200).mean()
    return m, dd, sma

shots = []
for sym in W:
    m, dclose, sma = load(sym); idx = m.index
    mondays = sorted({t.normalize() for t in idx if t.weekday() == 0 and t >= pd.Timestamp("2016-11-01")})
    for mon in mondays:
        d = mon.date(); why = skip(sym, d)
        if why: continue
        prev = dclose[dclose.index < mon]; ps = sma[sma.index < mon]
        f = 0.5 if (len(ps) and not math.isnan(ps.iloc[-1]) and prev.iloc[-1] >= ps.iloc[-1]) else 1.0
        for h in HOURS:
            t0 = mon + pd.Timedelta(hours=h); t1 = t0 + pd.Timedelta(hours=24)
            if t0 not in idx or t1 not in idx: continue
            e = m.at[t0, "open"]; atr = m.at[t0, "atr_prev"]
            if not atr or math.isnan(atr): continue
            stop = e - max(3.0 * atr, 10 * PIP)
            seg = m.loc[t0:t1 - pd.Timedelta(hours=1)]
            hit = seg[seg.bid_low <= stop]
            if len(hit): x = stop - 1 * PIP; why_x = "損切り"; lo = x
            else: x = m.at[t1, "open"]; why_x = "24h"; lo = seg.bid_low.min()
            shots.append(dict(sym=sym, monday=d, hour=h, f=f, entry=e, exit=x, pips=(x - e) / PIP, ret=(x - e) / e, worst=(min(lo, x) - e) / e, exit_why=why_x))
S = pd.DataFrame(shots)
os.makedirs(f"{HERE}/results", exist_ok=True); S.to_csv(f"{HERE}/results/mon4_domestic_shots.csv", index=False)

H1, H2 = pd.Timestamp("2021-08-01").date(), pd.Timestamp("2026-08-31").date()
def half(d): return "前半 2016-11〜2021-07" if d < H1 else "後半 2021-08〜2026-08"
print(f"1 回(ショット)数 {len(S)}・月曜 {S.monday.nunique()}・損切り {100*(S.exit_why=='損切り').mean():.1f}%")
print("\n== 通貨別: 1 回あたりの値幅(pip・費用前)==")
for sym in W:
    x = S[S.sym == sym]
    yr = x.groupby(x.monday.map(lambda d: d.year)).pips.sum()
    print(f"{sym}: 平均 {x.pips.mean():+.2f}(前半 {x[x.monday<H1].pips.mean():+.2f} / 後半 {x[x.monday>=H1].pips.mean():+.2f})t {x.pips.mean()/x.pips.std()*math.sqrt(len(x)):.1f} 勝率 {100*(x.pips>0).mean():.1f}% | 年別合計 " + " ".join(f"{str(k)[2:]}:{v:+.0f}" for k, v in yr.items()))

rows = []
for cn, C in COSTS.items():
    for tilt in (False, True):
        S["net"] = S.ret - S.sym.map(C) * PIP / S.entry
        S["w"] = S.sym.map(W) / len(HOURS) * (S.f if tilt else 1.0)
        wk = (S.net * S.w).groupby(S.monday).sum()   # 建玉合計 1 倍(L = 1)の週次リターン
        lab = ("C1 200 日線の上は 0.5 倍" if tilt else "C0 そのまま")
        for hn, sel in (("10 年", wk.index >= wk.index.min()), ("前半", wk.index < H1), ("後半", wk.index >= H1)):
            w = wk[sel]
            rows.append(dict(cost=cn, config=lab, window=hn, mondays=len(w), mean_bps=w.mean() * 1e4, t=w.mean() / w.std() * math.sqrt(len(w)), win=100 * (w > 0).mean(), worst_bps=w.min() * 1e4))
        if cn == "国内・基本": wk.rename("ret_L1").to_csv(f"{HERE}/results/mon4_domestic_weekly_{'c1' if tilt else 'c0'}.csv")
R = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20)
print("\n== 週次(建玉合計 = 有効証拠金 × 1 のとき。bps = 0.01%)=="); print(R.round(2).to_string(index=False))

print("\n== L 倍にした場合(国内・基本・C1・単利・年別。税・スワップ前)==")
wk = pd.read_csv(f"{HERE}/results/mon4_domestic_weekly_c1.csv", parse_dates=["monday"]).set_index("monday").ret_L1
for L in (5, 8, 10):
    x = wk * L; eq = (1 + x).cumprod(); dd = (eq / eq.cummax() - 1).min()
    yr = x.groupby(x.index.year).sum() * 100
    print(f"L {L}: 年平均 {x.groupby(x.index.year).sum().mean()*100:+.1f}%・最悪の週 {x.min()*100:+.2f}%・最大の落ち込み(複利){dd*100:.1f}%・10 年の複利 {(eq.iloc[-1]-1)*100:+.0f}% | " + " ".join(f"{str(k)[2:]}:{v:+.1f}" for k, v in yr.items()))

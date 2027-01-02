# -*- coding: utf-8 -*-
"""docs/244 Q331(診断・セル 0・2026-12-16 登録「登録 2で」・「実行」): 公開の無料データで円クロスの試算を 15 年(2011〜)に延ばす。
データ: HistData.com の分足(2010〜2011・米東部の現地時刻 = 夏時間あり → UTC)+ FXCM の公開 H1(2012〜2015)+ いまのデータ(data_dukascopy・2016〜)を継ぐ。
     取ったものは data_hist15/ に置く(git 管理外)。取得は scratchpad の fetch_all.sh 相当(HistData はページの tk を付けた POST・FXCM は週次ファイル)。
既存の口座模型(Q234 / Q310)は 2016 年より前を読めない作り(日足・祝日・200 日線の読込が 2016 年起点)なので、月曜の円クロスだけを EA どおりに組み直した
簡易の模型を使い、2016-11〜2026-07 で既存の模型の結果(Q327 の GBPJPY の週次・Q328 の GBPJPY だけ × 4)と並べて合っていることを確かめてから 2011〜2016 年に使う。
使い方: cd research && python3 -W ignore queue/q331_fx_hist15.py <build|check|run>
出力: results/q331_check.csv(データの照合)・q331_symbol_monthly.csv・q331_summary.csv"""
import os, sys, io, glob, zipfile, gzip
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
H15 = os.path.join(ROOT, "data_hist15"); PAIRS = ["GBPJPY", "AUDJPY", "EURJPY", "USDJPY"]
FX_CUT, DK_CUT = pd.Timestamp("2012-01-01"), pd.Timestamp("2016-01-01")
def load_hd(sym, years):
    parts = []
    for y in years:
        z = zipfile.ZipFile(os.path.join(H15, "histdata_raw", f"{sym}_{y}.zip")); n = [x for x in z.namelist() if x.endswith(".csv")][0]
        d = pd.read_csv(z.open(n), sep=";", header=None, names=["ts", "open", "high", "low", "close", "v"]); lt = pd.to_datetime(d.ts, format="%Y%m%d %H%M%S")
        # 時刻は米東部の現地時刻(夏時間あり)だった: 固定 +5 時間だと 3〜11 月が 1 時間ずれる(2016 年の照合で冬は一致・夏だけ 1 時間ずれ)。現地時刻 → UTC に直す
        d["t"] = lt.dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC").dt.tz_localize(None); d = d.dropna(subset=["t"]); parts.append(d)
    d = pd.concat(parts).set_index("t").sort_index()
    h = d.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna(); h["volume"] = (h.high > h.low).astype(float); return h
def load_fxcm(sym):
    parts = []
    for f in sorted(glob.glob(os.path.join(H15, "fxcm_raw", f"{sym}_*.csv.gz"))):
        try: parts.append(pd.read_csv(f))
        except Exception: pass
    d = pd.concat(parts); d["t"] = pd.to_datetime(d["DateTime"], format="%m/%d/%Y %H:%M:%S.%f")
    h = pd.DataFrame({"open": d.BidOpen.values, "high": d.BidHigh.values, "low": d.BidLow.values, "close": d.BidClose.values}, index=d.t.values).sort_index(); h = h[~h.index.duplicated(keep="last")]
    h["volume"] = (h.high > h.low).astype(float); return h
def load_dk(sym):
    d = pd.read_csv(os.path.join(ROOT, "data_dukascopy", f"{sym}_hour.csv.gz"), parse_dates=["timestamp"]).set_index("timestamp").sort_index(); return d[~d.index.duplicated(keep="last")]
def spliced(sym):
    p = os.path.join(H15, f"{sym}_h1_spliced.csv.gz")
    return pd.read_csv(p, parse_dates=["t"]).set_index("t")
def mon_moves(h, t0, t1):
    """月曜 4・6・8・10 UTC の始値 → 24 時間後の始値の値幅(pips)。"""
    o = h["open"]; out = {}
    for hr in (4, 6, 8, 10):
        t = o.index[(o.index.dayofweek == 0) & (o.index.hour == hr) & (o.index >= t0) & (o.index <= t1)]; t2 = t + pd.Timedelta(hours=24); ok = t2.isin(o.index)
        for a, b in zip(t[ok], t2[ok]): out[a] = (o[b] - o[a]) / 0.01
    return pd.Series(out).sort_index()
MODE = sys.argv[1] if len(sys.argv) > 1 else "run"
if MODE == "build":
    rows = []
    for s in PAIRS:
        hd = load_hd(s, (2010, 2011)); hd16 = load_hd(s, (2016,)); fx = load_fxcm(s); dk = load_dk(s)
        dk = dk[(dk.high > dk.low) | (dk.volume > 0)]
        for nm, src, a, b in (("FXCM", fx, pd.Timestamp("2016-01-01"), pd.Timestamp("2026-07-31")), ("HistData", hd16, pd.Timestamp("2016-01-01"), pd.Timestamp("2016-12-31"))):
            x = mon_moves(src, a, b); y = mon_moves(dk, a, b); j = x.index.intersection(y.index)
            dev = float((x[j] - y[j]).abs().median()); cor = float(np.corrcoef(x[j], y[j])[0, 1])
            rows.append(dict(symbol=s, source=nm, n=len(j), median_abs_dev_pips=round(dev, 3), corr=round(cor, 4), ok=bool(dev <= 0.5 and cor >= 0.98))); print(rows[-1], flush=True)
        sp = pd.concat([hd[hd.index < FX_CUT], fx[(fx.index >= FX_CUT) & (fx.index < DK_CUT)], dk[dk.index >= DK_CUT][["open", "high", "low", "close", "volume"]]])
        sp.index.name = "t"; sp.to_csv(os.path.join(H15, f"{s}_h1_spliced.csv.gz"), compression="gzip")
        print(s, "継いだ系列", sp.index.min(), "〜", sp.index.max(), len(sp), flush=True)
    pd.DataFrame(rows).to_csv("results/q331_check.csv", index=False); sys.exit(0)

# ---------- 月曜の円クロス(EA どおりの簡易模型) ----------
VIX = pd.read_csv("data_ext/VIX_History.csv"); VIX["d"] = pd.to_datetime(VIX["DATE"]); VIX = VIX.set_index("d")["CLOSE"].sort_index().astype(float)
SKW = pd.read_csv("data_ext/SKEW_History.csv"); SKW["d"] = pd.to_datetime(SKW["DATE"]); SKW = SKW.set_index("d")["SKEW"].sort_index().astype(float); SKP = SKW.rolling(252).apply(lambda a: (a[:-1] < a[-1]).mean(), raw=True)
def fri(series, d): v = series.reindex([d - pd.Timedelta(days=3)], method="ffill").values[0]; return v
def shots(sym, e1=True, skew=False):
    """月曜ごとの 4 本の損益(1 倍あたり・コスト後)と 200 日線の係数。戻り値 DataFrame index=月曜(日付)。"""
    h = spliced(sym); h = h[(h.high > h.low) | (h.volume > 0)]; o, hi, lo = h["open"], h["high"], h["low"]
    atr = (hi - lo).rolling(24).mean().shift(1)
    dc = h["close"].groupby((h.index + pd.Timedelta(hours=2)).floor("D")).last(); dc = dc[dc.index.dayofweek <= 4]; sma = dc.rolling(200).mean()
    mons = sorted(set(h.index[(h.index.dayofweek == 0)].normalize())); rows = []
    for d in mons:
        prev = dc[dc.index < d]
        if len(prev) < 200 or np.isnan(sma[prev.index[-1]]): continue
        fac = 0.5 if prev.iloc[-1] >= sma[prev.index[-1]] else 1.0
        hot = fri(VIX, d); hot = bool(hot == hot and hot > 25)
        if skew:
            p = fri(SKP, d)
            if p == p and p > 0.8: continue
        rs = []
        for hr in (4, 6, 8, 10):
            t = d + pd.Timedelta(hours=hr)
            if t not in o.index or np.isnan(atr.get(t, np.nan)): continue
            e = o[t]; sl = max(3.0 * atr[t], 10 * 0.01); te = d + pd.Timedelta(hours=20) if (e1 and not hot) else t + pd.Timedelta(hours=24)
            if te <= t: te = t + pd.Timedelta(hours=24)
            seg = lo[(lo.index >= t) & (lo.index < te)]
            if len(seg) and seg.min() <= e - sl: x = e - sl
            else:
                xx = o.reindex([te]).values[0]
                if xx != xx: xx = h["close"][h.index < te].iloc[-1]
                x = xx
            rs.append(x / e - 1 - 3 * 0.01 / e)
        if rs: rows.append(dict(d=d, r=float(np.sum(rs)) / 4, n=len(rs), fac=fac))
    return pd.DataFrame(rows).set_index("d")
W3 = (pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")); W2 = (pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")); W1 = (pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31"))
WINS = (("③ 2011-01〜2016-10", W3), ("② 2016-11〜2021-07", W2), ("① 2021-08〜2026-07", W1))
LV = np.array([0.5, 0.625, 0.75, 0.875, 1.0])
def run_inst(wk, cols, weeks=520, n_paths=20000, seed=187, start=20042.68 / 2e4 - 1, hwm0=20338.37 / 2e4 - 1, mdd=0.06, arm=0.02, tgt=0.10):
    rng = np.random.default_rng(seed); n = len(cols); c = np.full(n_paths, start); hwm = np.full(n_paths, max(hwm0, start)); alive = np.ones(n_paths, bool); hitw = np.full(n_paths, -1); dead = np.zeros(n_paths, bool)
    for w in range(weeks):
        floor = np.minimum(hwm - mdd, 0.0); s = np.clip((c - floor) / mdd, 0.5, 1.0); idx = cols[rng.integers(0, n, n_paths)]
        c = c + np.where(alive, wk[idx] * s, 0.0); d = alive & (c <= floor + arm); dead |= d; alive &= ~d; hwm = np.maximum(hwm, c)
        hh = alive & (c >= tgt); hitw[hh] = w + 1; alive &= ~hh
    ok = hitw > 0; return dict(reach10y=round(ok.mean() * 100, 1), stop_first=round(dead.mean() * 100, 1), median_weeks=int(np.median(hitw[ok])) if ok.any() else None, within_1y=round((ok & (hitw <= 52)).mean() * 100, 1), within_2y=round((ok & (hitw <= 104)).mean() * 100, 1))
def run_ftmo(wk, starts, start, n_weeks=52, target=0.10, mdd=0.10, pad=0.01):
    """開始週を順にとって 52 週。合格 = +10%、失格 = −10% + pad 以下(週次の終値で判定・日次ガードは入れない)。"""
    ws = wk.index; reach = fail = 0; k = 0
    for s0 in starts:
        i = ws.get_loc(s0); c = start; res = 0
        for j in range(i, min(i + n_weeks, len(ws))):
            c += wk.iloc[j]
            if c >= target: res = 1; break
            if c <= -mdd + pad: res = 2; break
        k += 1; reach += res == 1; fail += res == 2
    return dict(reach=round(reach / k * 100, 1), fail=round(fail / k * 100, 1), n=k)
if MODE == "run":
    S = {s: shots(s) for s in PAIRS}; S7 = {s: shots(s, skew=True) for s in PAIRS}
    # (a) 銘柄ごとの月次(Instant の重みで満額: GBPJPY 0.8055・AUDJPY 0.6945、ほかの 2 つは FTMO の重み × 6.0 で参考)
    WI = {"GBPJPY": 0.8055, "AUDJPY": 0.6945}; WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
    mrows = []; srows = []
    for s in PAIRS:
        w = WF[s] * 6.0; x = S[s].r * S[s].fac * w; M = x.groupby(x.index.to_period("M")).sum() * 100
        for per, v in M.items(): mrows.append(dict(symbol=s, basis="FTMO 0397 の重み × 6.0", month=str(per), pct=round(v, 3)))
        for wn, (a, b) in WINS:
            m = M[(M.index >= pd.Period(a, "M")) & (M.index <= pd.Period(b, "M"))]
            srows.append(dict(part="a", symbol=s, window=wn, months=len(m), mean=round(m.mean(), 3), win=round((m > 0).mean() * 100, 1), worst=round(m.min(), 2), best=round(m.max(), 2))); print(srows[-1], flush=True)
        Y = M.groupby(M.index.year).sum().round(2); print(s, "年ごと:", Y.to_dict(), flush=True)
    pd.DataFrame(mrows).to_csv("results/q331_symbol_monthly.csv", index=False)
    # 週次(暦の週・月曜の日付)
    def weekly(parts):
        z = None
        for s, w, src in parts:
            x = src[s].r * src[s].fac * w; z = x if z is None else z.add(x, fill_value=0.0)
        return z.sort_index()
    # (b) Instant v1.23 = GBPJPY だけ × 3.222、参考: v1.22 の円クロスの部分(GBPJPY 0.8055 + AUDJPY 0.6945)
    for nm, parts in (("Instant v1.23 GBPJPY だけ × 3.222", [("GBPJPY", 3.222, S)]), ("参考: v1.22 の円クロス部分(指数なし)", [("GBPJPY", 0.8055, S), ("AUDJPY", 0.6945, S)])):
        wk = weekly(parts); arr = wk.values; idx = np.arange(len(wk))
        for wn, (a, b) in WINS + (("③+②+① 全部", (W3[0], W1[1])),):
            cols = idx[(wk.index >= a) & (wk.index <= b)]; r = run_inst(arr, cols); srows.append(dict(part="b", form=nm, window=wn, weeks=len(cols), week_mean_pct=round(arr[cols].mean() * 100, 3), **r)); print(srows[-1], flush=True)
    # (c) FTMO 50k(4 銘柄 × 6.0・金なし・12/16 の残高)
    for nm, src, st0 in (("FTMO 0397", S, 51964.29 / 5e4 - 1), ("FTMO 7058(SKEW の見送りあり)", S7, 50122.48 / 5e4 - 1)):
        wk = weekly([(s, WF[s] * 6.0, src) for s in PAIRS])
        for wn, (a, b) in WINS:
            starts = wk.index[(wk.index >= a) & (wk.index <= b)]; r = run_ftmo(wk, starts, st0); srows.append(dict(part="c", form=nm, window=wn, week_mean_pct=round(wk[starts].mean() * 100, 3), **r)); print(srows[-1], flush=True)
    pd.DataFrame(srows).to_csv("results/q331_summary.csv", index=False)
if MODE == "check":
    # 簡易の模型が 2016-11〜2026-07 で既存の模型と合うかを見る(Q327 の GBPJPY の月次・Q328 の GBPJPY だけ × 4)
    S = {"GBPJPY": shots("GBPJPY"), "AUDJPY": shots("AUDJPY")}
    Q = pd.read_csv("results/q327_instant_monthly_by_symbol.csv", index_col=0)
    for s, w in (("GBPJPY", 0.8055), ("AUDJPY", 0.6945)):
        x = S[s].r * S[s].fac * w; M = x.groupby(x.index.to_period("M")).sum() * 100; M.index = M.index.astype(str); j = M.index.intersection(Q.index)
        print(s, "月次の相関(Q327 と)", round(float(np.corrcoef(M[j], Q.loc[j, s])[0, 1]), 3), "平均", round(M[j].mean(), 3), "vs", round(Q.loc[j, s].mean(), 3), "月数", len(j), flush=True)
    wk = S["GBPJPY"].r * S["GBPJPY"].fac * 3.222; arr = wk.values; idx = np.arange(len(wk))
    for wn, (a, b) in WINS[1:]:
        cols = idx[(wk.index >= a) & (wk.index <= b)]; print("GBPJPY だけ × 4", wn, run_inst(arr, cols), "(Q328: ① 止まる 8.2・2 年以内 86.5 / ② 62.5・35.5)", flush=True)

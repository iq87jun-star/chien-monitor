# -*- coding: utf-8 -*-
"""Q321(I-28・docs/244 2026-12-10 登録・診断・セル 0): USDJPY の逆張り(v4)が開いている水曜に水曜ロールが重なる頻度と、重なる週だけロールを減らす形の費用。
使い方: cd research && python3 -W ignore queue/q321_v4_reversal_wed_roll_overlap.py   出力: results/q321_v4_roll_overlap.csv・results/q321_v4_roll_overlap_live.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd
import recentfit_screen as base
from q147_roll_rate_diff_gate import leg, PAIRS, rate_series
def v4_trades(p):
    """v4_cell と同じ規則。戻り値: 建玉の表(建て日・決済日・向き)と日次の損益(v4_cell と同じ形)。"""
    df = base.load_daily(p); o = df["open"].values; hh = df["high"].values; ll = df["low"].values; c = df["close"].values
    idx = df.index; n = len(c); rsi = base.rsi_w(c); atr = base.atr_d(hh, ll, c); bb = 20; cost = 2 * base.pip_size(p); acc = {}; T = []; i = bb + 2
    while i < n - 1:
        win = c[i - bb:i]; mean = win.mean(); sd = win.std(ddof=1); z = (c[i] - mean) / sd if sd > 0 else 0
        down = 0
        for k in range(12):
            if i - k - 1 >= 0 and c[i - k] < c[i - k - 1]: down += 1
            else: break
        up = 0
        for k in range(12):
            if i - k - 1 >= 0 and c[i - k] > c[i - k - 1]: up += 1
            else: break
        retd = (c[i] - c[i - 1]) / c[i - 1] if c[i - 1] else 0
        buy = int(rsi[i] < 35) + int(z < -1.5) + int(down >= 3) + int(retd < -.005); sell = int(rsi[i] > 65) + int(z > 1.5) + int(up >= 3) + int(retd > .005)
        sig = 1 if (buy >= 4 and buy > sell) else (-1 if (sell >= 4 and sell > buy) else 0)
        if sig == 0: i += 1; continue
        entry = o[i + 1]; sld = 1.5 * atr[i]; tpd = 1.2 * sld
        if sld <= 0 or entry <= 0: i += 1; continue
        sl = entry - sig * sld; tp = entry + sig * tpd; ex = None; j = i + 1; held = 0
        while j < n and held < 8:
            if sig > 0:
                if ll[j] <= sl: ex = sl; break
                if hh[j] >= tp: ex = tp; break
            else:
                if hh[j] >= sl: ex = sl; break
                if ll[j] <= tp: ex = tp; break
            j += 1; held += 1
        jx = min(j, n - 1)
        if ex is None: ex = c[jx]
        prev = entry
        for t in range(i + 1, jx + 1):
            px = ex if t == jx else c[t]; r = sig * (px - prev) / entry
            if t == i + 1: r -= cost / entry
            acc[idx[t]] = acc.get(idx[t], 0.0) + r; prev = px
        T.append((idx[i + 1], idx[jx], sig)); i = max(i + 1, j)
    return pd.DataFrame(T, columns=["entry", "exit", "sig"]), base.clip(pd.Series(acc).sort_index())
if __name__ == "__main__":
    T, s = v4_trades("USDJPY"); ref = base.v4_cell("USDJPY")
    print(f"照合: 自前の逆張りの損益の合計 {s.sum():.6f} / v4_cell {ref.sum():.6f}・建玉 {len(T)} 本({T.entry.min().date()}〜{T.exit.max().date()})", flush=True); assert abs(s.sum() - ref.sum()) < 1e-9 and len(s) == len(ref)
    legs = {x: leg(x) for x in PAIRS}; days = pd.DatetimeIndex(sorted(set().union(*[set(legs[x].index) for x in PAIRS]))); jp = rate_series("JPY", days)
    G = pd.DataFrame({x: (rate_series(x[:3], days) - jp >= 2.0).reindex(days).fillna(False).astype(float) for x in PAIRS}, index=days); L = pd.DataFrame({x: legs[x].reindex(days).fillna(0.0) for x in PAIRS}, index=days)
    fam = (L * G).sum(axis=1) / len(PAIRS); usd = L["USDJPY"] * G["USDJPY"] / len(PAIRS); on = G.sum(axis=1) > 0
    D = pd.DataFrame({"roll": fam, "roll_usdjpy": usd, "on": on}); D = D[D.on & (D.index >= T.entry.min())].copy()
    def state(d):
        m = T[(T.entry <= d) & (T.exit >= d)]
        return 0 if not len(m) else int(m.iloc[-1].sig)
    D["v4"] = [state(d) for d in D.index]; D["cls"] = D.v4.map({0: "重ならない", -1: "重なる(逆張り = 売り・ロールと同じ向き)", 1: "重なる(逆張り = 買い)"})
    yrs = (D.index[-1] - D.index[0]).days / 365.25; MULT = 4.5; rows = []
    for nm, x in [("全部", D)] + [(k, v) for k, v in D.groupby("cls")] + [("重なる(合計)", D[D.v4 != 0])]:
        rows.append(dict(group=nm, wednesdays=len(x), share_pct=round(len(x) / len(D) * 100, 1), roll_mean_bps=round(float(x.roll.mean()) * 1e4, 2), roll_win_pct=round(float((x.roll > 0).mean()) * 100, 1),
                         roll_sum_pct_at_4p5=round(float(x.roll.sum()) * MULT * 100, 2), usdjpy_leg_sum_pct_at_4p5=round(float(x.roll_usdjpy.sum()) * MULT * 100, 2)))
    R = pd.DataFrame(rows); ov = D[D.v4 != 0]
    cost = {"T1 重なる水曜はロールを全部見送る": float(ov.roll.sum()) * MULT / yrs * 100, "T2 USDJPY の 1 本だけ見送る": float(ov.roll_usdjpy.sum()) * MULT / yrs * 100, "T3 ロールを 0.7 倍に縮める": 0.3 * float(ov.roll.sum()) * MULT / yrs * 100}
    slsum = {"T1 重なる水曜はロールを全部見送る": 2.27, "T2 USDJPY の 1 本だけ見送る": 2.27 + 0.97 * 2 / 3, "T3 ロールを 0.7 倍に縮める": 2.27 + 0.97 * 0.7}
    C = pd.DataFrame([dict(form=k, cost_pct_per_year=round(v, 3), ruby_sl_sum_pct=round(slsum[k], 2)) for k, v in cost.items()])
    pd.set_option("display.width", 250); print(f"\n期間 {D.index[0].date()}〜{D.index[-1].date()}({yrs:.1f} 年)・ロールの水曜 {len(D)} 回"); print(R.to_string(index=False)); print("\n避ける形の費用(口座比 % / 年・ロール 4.5 倍。マイナス = 見送った方が得だった):"); print(C.to_string(index=False))
    by = ov.groupby(ov.index.year).agg(n=("roll", "size"), roll_pct=("roll", lambda v: round(float(v.sum()) * MULT * 100, 2))); print("\n重なる水曜の年別(回数・ロールの損益 % 4.5 倍):"); print(by.T.to_string())
    R.to_csv(os.path.join(ROOT, "results", "q321_v4_roll_overlap.csv"), index=False); C.to_csv(os.path.join(ROOT, "results", "q321_v4_roll_overlap_cost.csv"), index=False)
    f = len(ov) / len(D) * 100; okc = C[(C.cost_pct_per_year <= 0.10) & (C.ruby_sl_sum_pct <= 3.0)]
    print(f"\n数字の使い方: 重なり {f:.1f}%({'5% 以上' if f >= 5 else '5% 未満'})・費用 0.10% 以下で 3.0% 以下にできる形: {list(okc.form)}")
    if f >= 5 and len(okc): print("  → 候補(費用が最小の形): " + okc.sort_values("cost_pct_per_year").iloc[0]["form"])
    else: print("  → 記録だけ")
    # (v) 実口座の記録
    out = []
    for nm, a, mv, mr in (("ルビー", "6104736", 943112, 943115), ("パール", "6071612", 943102, 943105)):
        try:
            P = pd.concat([pd.read_csv(os.path.join(ROOT, "ops_inbox", a, "positions.csv")), pd.read_csv(os.path.join(ROOT, "ops_inbox", a, "open_positions.csv"), encoding="utf-8-sig").assign(close_time="", profit=np.nan, commission=0.0, swap=0.0)], ignore_index=True)  # 未決済の建玉も数える(逆張りは未決済の側にある)
            P["ot"] = pd.to_datetime(P.open_time, format="%Y.%m.%d %H:%M:%S"); P["ct"] = pd.to_datetime(P.close_time, format="%Y.%m.%d %H:%M:%S", errors="coerce")
            v = P[P.magic == mv]; r = P[P.magic == mr]
            for d, g in r.groupby(r.ot.dt.normalize()):
                t0 = g.ot.min(); m = v[(v.ot <= t0) & ((v.ct > t0) | v.ct.isna())]; out.append(dict(acct=nm, roll_date=str(d.date()), roll_legs=len(g), v4_open=len(m), v4_side=(m.iloc[0]["type"] if len(m) else ""), roll_pnl=(round(float(g.profit.sum() + g.commission.sum() + g.swap.sum()), 0) if g.profit.notna().all() else "未決済")))
        except Exception as e: print("実口座の記録を読めず:", nm, e)
    if out:
        Lv = pd.DataFrame(out); Lv.to_csv(os.path.join(ROOT, "results", "q321_v4_roll_overlap_live.csv"), index=False)
        print("\n実口座(未決済を含む): 口座ごとの水曜の回数と、逆張りが開いていた回数"); print(Lv.groupby("acct").agg(wednesdays=("roll_date", "size"), overlap=("v4_open", lambda x: int((x > 0).sum()))).to_string()); print(Lv[Lv.v4_open > 0].to_string(index=False))

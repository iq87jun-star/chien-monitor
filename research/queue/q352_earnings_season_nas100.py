# -*- coding: utf-8 -*-
"""docs/244 Q352(新規・セル 2・2026-12-23 登録): 決算シーズンの NAS100 の買い。
E1 = 1・4・7・10 月の 15 日以降の最初の取引日 〜 翌月 7 日以前の最後の取引日 / E2 = 23 日以降の最初の取引日 〜 同じ終わり。日足の終値から終値。費用 3 bps(開始日)。
判定 = §1 の新規(q_common の Runner)+ 追加の条件 (x) 期間の中の平均 > 外の平均(探索・OOS・前窓)(y) 2003-01〜2015-12 でも (x) とプラスの月 ≥ 50% (z) 持ち越し費用 年 7% でも探索・OOS の平均がプラス。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q352_earnings_season_nas100.py <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from q_common import *
cum = int(sys.argv[1]); SYM = "NAS100"
d = pd.read_csv("data_dukascopy/NAS100_day.csv"); d["t"] = pd.to_datetime(d["timestamp"]); d = d[(d.volume > 0) & (d.t.dt.dayofweek <= 4)].set_index("t").sort_index(); c0 = d["close"]
lv = pd.read_csv("data_live/NAS100_rf.csv"); lv["t"] = pd.to_datetime(lv["timestamp"]).dt.normalize(); lv = lv.drop_duplicates("t", keep="last").set_index("t").sort_index()["close"]
ra, rb = c0.pct_change(), lv.pct_change(); j = ra.index.intersection(rb.index); j = j[(j >= "2016-02-01") & (j <= "2025-12-31")]; corr = float(np.corrcoef(ra[j], rb[j])[0, 1]); splice = corr >= 0.98
print(f"つなぎの確認: 2016〜2025 年の日次の騰落の相関 {corr:.3f} → " + ("2026 年は data_live をつなぐ" if splice else "つながない(2025-12 までで判定)"))
ret = ra.dropna()
if splice: ret = pd.concat([ret, rb[rb.index > ret.index[-1]].dropna()])
days = ret.index
def windows(start_day):
    inpos = pd.Series(False, index=days); first = []
    for y in range(days[0].year, days[-1].year + 1):
        for m in (1, 4, 7, 10):
            a = pd.Timestamp(y, m, start_day); ny, nm = (y, m + 1) if m < 12 else (y + 1, 1); b = pd.Timestamp(ny, nm, 7); sel = days[(days >= a) & (days <= b)]
            if len(sel) == 0 or sel[0] > a + pd.Timedelta(days=6) or days[-1] < b: continue
            inpos[sel] = True; first.append(sel[0])
    return inpos, pd.DatetimeIndex(first)
def series(start_day, carry=0.0):
    inpos, first = windows(start_day); r = ret[inpos].copy(); r[r.index.isin(first)] -= 3e-4; r -= carry / 252.0; return r, inpos
def mean_bps(x): return round(float(x.mean()) * 1e4, 2) if len(x) else np.nan
R = Runner("Q352", cum, 2, "results/q352_earnings_season_nas100.csv"); extra = []
LONG0, LONG1 = pd.Timestamp("2003-01-01"), pd.Timestamp("2015-12-31")
for nm, sd in (("E1 15 日〜翌月 7 日", 15), ("E2 23 日〜翌月 7 日", 23)):
    r, inpos = series(sd); R.add("EarnSeason", SYM, nm, r); out = ret[~inpos]; rz, _ = series(sd, carry=0.07); e = dict(spec=nm)
    for wn, a, b in (("pre", PRE0, IS0 - pd.Timedelta(days=1)), ("is", IS0, IS1), ("oos", OOS0, END), ("long", LONG0, LONG1)):
        ri = r[(r.index >= a) & (r.index <= b)]; ro = out[(out.index >= a) & (out.index <= b)]; e[f"in_bps_{wn}"] = mean_bps(ri); e[f"out_bps_{wn}"] = mean_bps(ro); e[f"days_{wn}"] = len(ri)
    lm = r[(r.index >= LONG0) & (r.index <= LONG1)]; m = lm.groupby(pd.PeriodIndex(lm.index, freq="M")).apply(lambda q: (1 + q).prod() - 1); e["long_plus_rate"] = round(float((m > 0).mean()), 3); e["long_months"] = len(m)
    e["x_in_gt_out"] = bool(all(e[f"in_bps_{w}"] > e[f"out_bps_{w}"] for w in ("pre", "is", "oos"))); e["y_long"] = bool(e["in_bps_long"] > e["out_bps_long"] and e["long_plus_rate"] >= 0.5)
    e["carry7_is_bps"] = mean_bps(rz[(rz.index >= IS0) & (rz.index <= IS1)]); e["carry7_oos_bps"] = mean_bps(rz[(rz.index >= OOS0) & (rz.index <= END)]); e["z_carry"] = bool(e["carry7_is_bps"] > 0 and e["carry7_oos_bps"] > 0); extra.append(e)
D = R.finish(); E = pd.DataFrame(extra); M = D.merge(E, on="spec")
M["same_sign"] = (M.is_mean_bps > 0) & (M.oos_mean_bps > 0); M["pre_ok"] = M.pre_rate >= 0.5
M["verdict"] = np.where(M.passed & M.x_in_gt_out & M.y_long & M.z_carry, "通過", np.where(M.same_sign & M.pre_ok & M.x_in_gt_out & M.y_long & M.z_carry, "紙の上の観察候補", "棄却"))
M.to_csv("results/q352_earnings_season_nas100.csv", index=False); pd.set_option("display.width", 320)
print(M[["spec", "is_plus", "is_n", "is_mean_bps", "p", "oos_plus", "oos_n", "oos_mean_bps", "pre_n", "pre_rate", "passed", "verdict"]].to_string(index=False))
print(E.to_string(index=False)); print("データの終わり:", days[-1].date(), "・セル 2 ・累積", cum, "→", cum + 2)

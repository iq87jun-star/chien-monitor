# -*- coding: utf-8 -*-
"""docs/244 Q353(新規・セル 2・2026-12-23 登録): 金の夜間の買い。
G1 = 日〜木曜の 22 UTC の始値で買い → 翌日 07 UTC の始値で決済 / G2 = 同じ建て → 翌日 13 UTC の始値で決済。損切りなし。費用 往復 5 bps。
22 UTC の足が無い日(冬時間の休止)は、22 UTC 以降 2 時間以内の最初の足の始値で建てる。決済の時刻の足が無い取引は数えない。
判定 = §1 の新規(q_common の Runner。XAUUSD の前窓は 2021-01〜09)+ (x) 夜間の平均 > 残りの時間(決済 → 次の建て・同じ週の中)の平均(探索・OOS)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q353_gold_overnight_long.py <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from q_common import *
cum = int(sys.argv[1]); SYM = "XAUUSD"; df = load(SYM); selfcheck(SYM, df); o = df["open"]; idx = o.index
days = sorted(set(idx.normalize())); ent = []
for d in days:
    if d.dayofweek not in (6, 0, 1, 2, 3): continue
    for hr in (22, 23):
        t = d + pd.Timedelta(hours=hr)
        if t in o.index: ent.append(t); break
ent = pd.DatetimeIndex(ent); print("建ての数:", len(ent), "・22 UTC", int((ent.hour == 22).sum()), "・23 UTC", int((ent.hour == 23).sum()), "・期間", ent[0], "〜", ent[-1])
R = Runner("Q353", cum, 2, "results/q353_gold_overnight_long.csv"); extra = []
for nm, xh in (("G1 22 → 翌 07 UTC", 7), ("G2 22 → 翌 13 UTC", 13)):
    tout = ent.normalize() + pd.Timedelta(days=1) + pd.Timedelta(hours=xh); pin = o.reindex(ent).values; pout = o.reindex(tout).values
    r = trades(SYM, ent, pin, np.ones(len(ent)), pout); R.add("GoldNight", SYM, nm, r)
    # 残りの時間: 決済の時刻 → 次の建て(同じ週の中)。費用は引かない(夜間の側も粗利で比べる)
    nxt = pd.Series(ent[1:], index=ent[:-1]); rest_t, rest_r, night_g = [], [], []
    for t, to_, pi, po in zip(ent, tout, pin, pout):
        if po != po: continue
        night_g.append((t, po / pi - 1.0)); t2 = nxt.get(t, None)
        if t2 is None or (t2 - to_) > pd.Timedelta(hours=24) or t2 <= to_: continue
        p2 = o.get(t2, np.nan)
        if p2 == p2: rest_t.append(to_); rest_r.append(p2 / po - 1.0)
    ng = pd.Series([x[1] for x in night_g], index=pd.DatetimeIndex([x[0] for x in night_g])); rs = pd.Series(rest_r, index=pd.DatetimeIndex(rest_t)); e = dict(spec=nm)
    for wn, a, b in (("pre", PRE0, IS0 - pd.Timedelta(hours=1)), ("is", IS0, IS1), ("oos", OOS0, END)):
        e[f"night_gross_bps_{wn}"] = round(float(ng[(ng.index >= a) & (ng.index <= b)].mean()) * 1e4, 2); e[f"rest_gross_bps_{wn}"] = round(float(rs[(rs.index >= a) & (rs.index <= b)].mean()) * 1e4, 2)
    e["x_night_gt_rest"] = bool(e["night_gross_bps_is"] > e["rest_gross_bps_is"] and e["night_gross_bps_oos"] > e["rest_gross_bps_oos"]); extra.append(e)
D = R.finish(); E = pd.DataFrame(extra); M = D.merge(E, on="spec"); M["same_sign"] = (M.is_mean_bps > 0) & (M.oos_mean_bps > 0); M["pre_ok"] = M.pre_rate >= 0.5
M["verdict"] = np.where(M.passed & M.x_night_gt_rest, "通過", np.where(M.same_sign & M.pre_ok & M.x_night_gt_rest, "紙の上の観察候補", "棄却"))
M.to_csv("results/q353_gold_overnight_long.csv", index=False); pd.set_option("display.width", 320)
print(M[["spec", "is_plus", "is_n", "is_mean_bps", "is_trades", "p", "oos_plus", "oos_n", "oos_mean_bps", "pre_n", "pre_rate", "passed", "verdict"]].to_string(index=False)); print(E.to_string(index=False)); print("セル 2 ・累積", cum, "→", cum + 2)

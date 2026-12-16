# -*- coding: utf-8 -*-
"""docs/244 Q327(診断・セル 0・2026-12-16 登録): Instant(本口座)のいまの EA の試算を、銘柄ごと(GBPJPY・AUDJPY・US30・JP225)に月次で並べる。
模型 = Q234 / Q246b の本口座(V1 = 指数を US30 + JP225・E1 の決済・損切り幅の合計の上限 2.4%)、満額。
使い方: cd research && python3 -W ignore queue/q327_instant_monthly_by_symbol.py   出力: results/q327_instant_monthly_by_symbol.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
_argv = list(sys.argv)
_src = open(os.path.join(HERE, "q234_apply_all_summary.py"), encoding="utf-8").read().split("\nV = [(")[0]; n4 = {"__name__": "q234_head", "__file__": os.path.join(HERE, "q234_apply_all_summary.py")}; exec(compile(_src, "q234_head", "exec"), n4)
sys.argv = _argv
np, pd = n4["np"], n4["pd"]; fxs, ixs, tot, MM, cap, g, SWAP, fac_state, build, paths_fac, EXIT, P0, P1, PM = (n4[k] for k in ("fxs", "ixs", "tot", "MM", "cap", "g", "SWAP", "fac_state", "build", "paths_fac", "EXIT", "P0", "P1", "PM"))
it_fx = [(s, False, w / tot * MM) for s, w in fxs]; it_ix = [(SWAP[s], True, w / tot * MM) for s, w in ixs]
fac = {(s, False): fac_state(s, False, 0.5) for s, w in fxs}; fac.update({(s, True): fac_state(s, True, 0.5) for s, i, w in it_ix})
def weekly(it):
    EXIT["fx"] = "E1"; EXIT["idx"] = True
    T, dates = build(lambda lv: paths_fac([(sy, ix, w * lv) for sy, ix, w in it], cap, fac, P0, P1), g, None)
    EXIT["fx"] = EXIT["idx"] = False
    return pd.Series(T["cl"][0][-1], index=pd.DatetimeIndex(dates))
D = {"合計": weekly(it_fx + it_ix)}
for x in it_fx + it_ix: D[x[0]] = weekly([x])
W = pd.DataFrame(D).sort_index()
print("照合 週の平均 %(合計・満額):", round(W["合計"].mean() * 100, 3), "・週数", len(W), "・期間", W.index.min().date(), "〜", W.index.max().date())
M = (W.groupby(W.index.to_period("M")).sum() * 100).round(3); M.index = M.index.astype(str)
os.makedirs(os.path.join(ROOT, "results"), exist_ok=True); M.to_csv(os.path.join(ROOT, "results", "q327_instant_monthly_by_symbol.csv"), encoding="utf-8")
Y = M.groupby(M.index.str[:4]).agg(["sum", lambda s: (s > 0).mean() * 100, "min"]).round(2)
print("\n年ごと(合計 % / 勝ち月 % / 最悪月 %)"); print(Y.to_string())
pm = str(pd.Timestamp(PM).to_period("M"))
for nm, sel in (("2021-08 以降", M.index >= pm), ("それ以前", M.index < pm)):
    S = M[sel]; print(f"\n{nm}: 月数 {len(S)}・月の平均 % {S.mean().round(3).to_dict()}・勝ち月 % {((S > 0).mean() * 100).round(1).to_dict()}・最悪月 % {S.min().round(2).to_dict()}・最良月 % {S.max().round(2).to_dict()}")
print("\n直近 12 か月"); print(M.tail(12).to_string())
print("\n週の平均 %(満額):", (W.mean() * 100).round(4).to_dict())

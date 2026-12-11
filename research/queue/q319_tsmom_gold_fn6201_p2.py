# -*- coding: utf-8 -*-
"""Q319(I-27・docs/244 2026-12-09 登録・セル 1): FN 14166201 の次の段階(P2・開始 0・目標 +5%)に金の順張り 0.5 倍を足す。月曜レグ・ガード・模型は Q318 と同じ。
使い方: cd research && python3 -W ignore queue/q319_tsmom_gold_fn6201_p2.py <累積セル数>   出力: results/q319_tsmom_gold_fn6201_p2.csv"""
import sys, runpy
_ARGV = list(sys.argv)
M = runpy.run_path("queue/q315_tsmom_btc_added_to_ftmo50k.py", run_name="q315mod")
pd = M["pd"]; evalrow, GOLD, BTC, ev_ok, worse, scene = (M[k] for k in ("evalrow", "GOLD", "BTC", "ev_ok", "worse", "scene"))
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 1; k6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
    ML, g = scene("521100397", 6.0, False, True, 0.5, None, 1.0)
    c0 = evalrow(ML, g, 53260 / 5e4 - 1, 0.10, 0.01, 0.5, [(GOLD, 0.0, 0.0), (BTC, 0.0, 0.0)])
    print("照合(Q310 FTMO 0397 基準 95.2 / 0.0 / 7・84.2 / 2.0 / 10):", tuple(c0[k] for k in k6), flush=True); assert tuple(c0[k] for k in k6) == (95.2, 0.0, 7, 84.2, 2.0, 10)
    b = evalrow(ML, g, 0.0, 0.05, 0.01, 0.5, [(GOLD, 0.0, 0.0), (BTC, 0.0, 0.0)]); rows = [dict(gold=0.0, swap=0.0, cells=0, verdict="基準(金なし)", **b)]
    for swm, main in ((0.0, True), (-52.0, False)):
        r = evalrow(ML, g, 0.0, 0.05, 0.01, 0.5, [(GOLD, 0.5, swm), (BTC, 0.0, 0.0)])
        rows.append(dict(gold=0.5, swap=swm, cells=1 if main else 0, verdict=("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")) + ("" if main else "(参考)"), **r))
    D = pd.DataFrame(rows); D.to_csv("results/q319_tsmom_gold_fn6201_p2.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 300); print(f"\n== Q319(累積セル {cum} + {N} = {cum + N}) =="); print(D[["gold", "swap", *k6, "score", "verdict", "fires_W1", "fires_W2"]].to_string(index=False))

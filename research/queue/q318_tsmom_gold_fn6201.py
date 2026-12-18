# -*- coding: utf-8 -*-
"""Q318(I-25・docs/244 2026-12-08 登録・セル 2): FN 14166201(P1・いまの残高 +0.556%・目標 +8%)に金の順張り(TSMOM XAUUSD)を 0.25 / 0.5 倍で足す。
月曜レグ = 円クロス 4 本(FTMO 0397 と同じ比率)× 6.0 倍 + 200 日線 + 縮小の下限 0.5・SKEW なし・ガード 4%。模型は Q315 の ep2(7 日の週・BTC なし)。金のスワップ 0 が主、−52 bps / 月は参考。
使い方: cd research && python3 -W ignore queue/q318_tsmom_gold_fn6201.py <累積セル数>   出力: results/q318_tsmom_gold_fn6201.csv"""
import sys, runpy
_ARGV = list(sys.argv)
M = runpy.run_path("queue/q315_tsmom_btc_added_to_ftmo50k.py", run_name="q315mod")
pd = M["pd"]; evalrow, GOLD, BTC, ev_ok, worse, scene = (M[k] for k in ("evalrow", "GOLD", "BTC", "ev_ok", "worse", "scene"))
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 2; k6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
    ML, g = scene("521100397", 6.0, False, True, 0.5, None, 1.0); assert abs(g - 0.04) < 1e-9
    c0 = evalrow(ML, g, 53260 / 5e4 - 1, 0.10, 0.01, 0.5, [(GOLD, 0.0, 0.0), (BTC, 0.0, 0.0)])
    print("照合(Q310 FTMO 0397 基準 95.2 / 0.0 / 7・84.2 / 2.0 / 10):", tuple(c0[k] for k in k6), flush=True); assert tuple(c0[k] for k in k6) == (95.2, 0.0, 7, 84.2, 2.0, 10)
    start = 100556 / 1e5 - 1; rows = []
    b = evalrow(ML, g, start, 0.08, 0.01, 0.5, [(GOLD, 0.0, 0.0), (BTC, 0.0, 0.0)]); rows.append(dict(gold=0.0, swap=0.0, cells=0, verdict="基準(金なし)", **b))
    for swm, main in ((0.0, True), (-52.0, False)):
        for wg in (0.25, 0.5):
            r = evalrow(ML, g, start, 0.08, 0.01, 0.5, [(GOLD, wg, swm), (BTC, 0.0, 0.0)])
            rows.append(dict(gold=wg, swap=swm, cells=1 if main else 0, verdict=("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")) + ("" if main else "(参考)"), **r)); print("done", swm, wg, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q318_tsmom_gold_fn6201.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 300); print(f"\n== Q318(累積セル {cum} + {N} = {cum + N}・開始 {start * 100:+.3f}%) =="); print(D[["gold", "swap", *k6, "score", "verdict", "fires_W1", "fires_W2"]].to_string(index=False))
    x = D[(D.swap == 0.0) & (D.verdict == "改善")]
    if len(x):
        best = x.sort_values("score").iloc[-1]; ref = D[(D.swap == -52.0) & (D.gold == best.gold)].iloc[0]; print(f"選び方: {best.gold} 倍(score {best.score})・−52 の参考 = {ref.verdict} → {'提案' if not ref.verdict.startswith('悪化') else '提案しない'}")
    else: print("選び方: 足さない(改善の型なし)")

"""Q312(I-22・docs/244 2026-12-05 登録): 宝くじ(FTMO 100k・いまの残高 91,717)に金の順張り(TSMOM XAUUSD)を 0.25 倍・0.5 倍で足した場合。
模型・関数は Q310 をそのまま読み込む。構成はいまの配備(月曜 8.0 倍・SKEW・200 日線・縮小の下限 0.5・決済の切り替え E1)。目標 +10%・EA の全停止 −9.5%(手前幅 0.5%)。
使い方: cd research && python3 -W ignore queue/q312_tsmom_gold_lottery.py <累積セル数>   出力: results/q312_tsmom_gold_lottery.csv"""
import sys, runpy
import pandas as pd
_ARGV = list(sys.argv)
M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")
scene, evalrow, ev_ok, worse = M["scene"], M["evalrow"], M["ev_ok"], M["worse"]
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 2; rows = []
    ML, g = scene("531343523", 8.0, True, True, 0.5, "E1", 1.0)
    c0 = evalrow(ML, g, 0.0, 0.05, 0.005, 0.5, 0.0, -52.0)
    print("照合(Q253 宝くじ 次・金なし = 82.4 / 0.0 / 11・60.7 / 0.0 / 13):", {k: c0[k] for k in ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")}, flush=True)
    assert (c0["reach_W1"], c0["fail_W1"], c0["weeks_W1"], c0["reach_W2"], c0["fail_W2"], c0["weeks_W2"]) == (82.4, 0.0, 11, 60.7, 0.0, 13), c0
    start = 91717 / 1e5 - 1; b = None
    for wg in (0.0, 0.25, 0.5):
        r = evalrow(ML, g, start, 0.10, 0.005, 0.5, wg, -52.0)
        if wg == 0.0: b = r
        rows.append(dict(acct="宝くじ いま", size=wg, start_pct=round(start * 100, 2), guard_pct=round(g * 100, 1), cells=0 if wg == 0 else 1, verdict="基準(足さない)" if wg == 0 else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")), **r))
        print("done", wg, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q312_tsmom_gold_lottery.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330)
    print(f"\n== Q312(累積セル {cum} + {N} = {cum + N}) =="); print(D[["acct", "size", "start_pct", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "verdict", "fires_W1", "with_gold_W1", "gold_only_W1", "fires_W2", "with_gold_W2", "gold_only_W2"]].to_string(index=False))
    x = D[D.verdict == "改善"]; print("\n選び方: " + (f"{float(x.sort_values('score').iloc[-1]['size'])} 倍(score {float(x.score.max())}・基準 {float(b['score'])})" if len(x) else "足さない(改善の型なし)"))

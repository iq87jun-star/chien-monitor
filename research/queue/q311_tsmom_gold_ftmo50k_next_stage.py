"""Q311(I-21・docs/244 2026-12-05 登録): FTMO 50k の次の段階(Verification・開始 0・目標 +5%)に金の順張り(TSMOM XAUUSD)0.5 倍を足した場合。
模型・関数は Q310(q310_tsmom_gold_added_to_eval_accounts.py)をそのまま読み込む。本口座後は週末の建玉禁止(docs/178 §3)で対象外(計算しない)。
使い方: cd research && python3 -W ignore queue/q311_tsmom_gold_ftmo50k_next_stage.py <累積セル数>   出力: results/q311_tsmom_gold_ftmo50k_next.csv"""
import sys, runpy
import pandas as pd
_ARGV = list(sys.argv)
M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")
scene, evalrow, ev_ok, worse = M["scene"], M["evalrow"], M["ev_ok"], M["worse"]
#  表示名, キー, 倍率, SKEW, 200 日線, 縮小の下限, 決済, 指数の係数, 開始, 目標, 停止線の手前幅, スワップ bps/月
SC = [("FTMO 50k 次(0397 の構成)", "521100397", 6.0, True, True, 0.5, None, 1.0, 0.0, 0.05, 0.01, -52.0),
      ("FTMO 50k 次(7058 の構成)", "531407058", 6.0, True, True, 0.5, None, 1.0, 0.0, 0.05, 0.01, -52.0)]
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 2; rows = []
    MLc, gc = scene("531343523", 8.0, True, True, 0.5, "E1", 1.0); c0 = evalrow(MLc, gc, 0.0, 0.05, 0.005, 0.5, 0.0, -52.0)
    print("照合(Q253 宝くじ 次・金なし = 82.4 / 0.0 / 11・60.7 / 0.0 / 13):", {k: c0[k] for k in ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")}, flush=True)
    assert (c0["reach_W1"], c0["fail_W1"], c0["weeks_W1"], c0["reach_W2"], c0["fail_W2"], c0["weeks_W2"]) == (82.4, 0.0, 11, 60.7, 0.0, 13), c0
    for nm, key, mm, skew, tilt, smin, mode, fi, start, target, pad, swm in SC:
        ML, g = scene(key, mm, skew, tilt, smin, mode, fi); b = None
        for wg in (0.0, 0.5):
            r = evalrow(ML, g, start, target, pad, smin, wg, swm)
            if wg == 0.0: b = r
            rows.append(dict(acct=nm, size=wg, start_pct=0.0, guard_pct=round(g * 100, 1), cells=0 if wg == 0 else 1, verdict="基準(足さない)" if wg == 0 else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")), **r))
        print("done", nm, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q311_tsmom_gold_ftmo50k_next.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330)
    print(f"\n== Q311(累積セル {cum} + {N} = {cum + N}) =="); print(D[["acct", "size", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "verdict", "fires_W1", "with_gold_W1", "gold_only_W1", "fires_W2", "with_gold_W2", "gold_only_W2"]].to_string(index=False))
    print("\n本口座後: 対象外(FTMO の資金提供後の口座は週末に建玉を閉じる義務・docs/178 §3)")

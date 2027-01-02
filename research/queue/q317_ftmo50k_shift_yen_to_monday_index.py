# -*- coding: utf-8 -*-
"""Q317(I-24・docs/244 2026-12-07 登録・セル 4): FTMO 50k の 2 口座(いまの段階・金の順張り 0.5 倍つき)で、月曜の円クロスの 25% を月曜の指数(NAS100・US500 等分)に振り替える。
T1 = 円 ×0.75 + 指数 合計 0.25 / T2 = 円 ×0.75 + 指数 合計 0.125(円クロスの比重の合計 = 1 に対する比)。模型は Q315 の ep2(7 日の週・金 0.5 倍・BTC なし)。
使い方: cd research && python3 -W ignore queue/q317_ftmo50k_shift_yen_to_monday_index.py <累積セル数>   出力: results/q317_ftmo50k_yen_to_index.csv"""
import sys, runpy
_ARGV = list(sys.argv)
M = runpy.run_path("queue/q315_tsmom_btc_added_to_ftmo50k.py", run_name="q315mod"); Q0 = M["M"]
np, pd = M["np"], M["pd"]; evalrow, GOLD, BTC, ev_ok, worse, LV, TOP = (M[k] for k in ("evalrow", "GOLD", "BTC", "ev_ok", "worse", "LV", "TOP"))
norm_items, make_fac, mon_levels, MODE = (Q0[k] for k in ("norm_items", "make_fac", "mon_levels", "MODE"))
def scene_idx(key, mm, skew, tilt, smin, yen_f, idx_tot):
    items, cap, g = norm_items(key); assert cap is None and not any(i for _, i, _ in items)
    it = [(s, False, w * yen_f) for s, i, w in items] + ([("NAS100", True, idx_tot / 2), ("US500", True, idx_tot / 2)] if idx_tot > 0 else [])
    fac = make_fac(it, skew, 0.5 if tilt else None); levels = list(range(len(LV))) if smin is not None else [TOP]
    MODE["k"] = None; ML = mon_levels(it, None, fac, mm, levels); return {li: ML[li if li in ML else TOP] for li in range(len(LV))}, g
SC = [("FTMO 0397", "521100397", False, 53260 / 5e4 - 1, (99.0, 0.0, 5, 91.3, 0.0, 9)), ("FTMO 7058", "531407058", True, 50919 / 5e4 - 1, (90.0, 0.0, 17, 55.1, 0.0, 21))]
TY = [("指数なし(基準)", 1.0, 0.0), ("T1 円 ×0.75 + 指数 0.25", 0.75, 0.25), ("T2 円 ×0.75 + 指数 0.125", 0.75, 0.125)]
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 4; rows = []; k6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); legs = [(GOLD, 0.5, -52.0), (BTC, 0.0, -150.0)]
    for nm, key, skew, start, ref in SC:
        b = None
        for tn, yf, it in TY:
            ML, g = scene_idx(key, 6.0, skew, True, 0.5, yf, it); r = evalrow(ML, g, start, 0.10, 0.01, 0.5, legs)
            if it == 0.0:
                b = r; print(f"照合 {nm}(指数なし = Q315 の基準行 {ref}):", tuple(r[k] for k in k6), flush=True); assert tuple(r[k] for k in k6) == ref
            rows.append(dict(acct=nm, form=tn, cells=0 if it == 0.0 else 1, verdict="基準" if it == 0.0 else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")), **r)); print("done", nm, tn, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q317_ftmo50k_yen_to_index.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 300); print(f"\n== Q317(累積セル {cum} + {N} = {cum + N}) =="); print(D[["acct", "form", *k6, "score", "verdict", "fires_W1", "fires_W2"]].to_string(index=False))
    for nm in D.acct.unique():
        x = D[(D.acct == nm) & (D.verdict == "改善")]; print(f"  {nm}: " + (f"{x.sort_values('score').iloc[-1]['form']}(score {float(x.score.max())})" if len(x) else "いまのまま(改善の型なし)"))

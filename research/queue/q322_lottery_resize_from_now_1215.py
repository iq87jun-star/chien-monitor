# -*- coding: utf-8 -*-
"""docs/244 Q322(2026-12-15 登録・毎朝の改良検証・台帳 I-29・セル 7): 宝くじ — いまの残高(90,982 = −9.02%・全停止まで 482 ドル)から、月曜の倍率と縮小の下限を計算し直す。
枠組みは Q305 と同じ(Q305 のスクリプトの前半をそのまま読み込む)。型: 倍率 {8.0, 10.0} × 下限 {0.5, 0.3, 0.2, 0.1}。基準 = いまの配備(10.0 × 0.3)。
照合: 開始 −8.28% で Q305 の結果の 8 行を再現。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q322_lottery_resize_from_now_1215.py <累積セル数>   出力: results/q322_lottery_resize_1215.csv"""
import os, sys
_ARGV = list(sys.argv); HERE = os.path.dirname(os.path.abspath(__file__))
_s = open(os.path.join(HERE, "q305_lottery_sizing_near_floor_lower_bounds.py"), encoding="utf-8").read().split('\nif __name__ == "__main__":')[0]
m = {"__name__": "q305_head", "__file__": os.path.join(HERE, "q305_lottery_sizing_near_floor_lower_bounds.py")}; sys.argv = sys.argv[:1]; exec(compile(_s, "q305_head", "exec"), m)
np, pd = m["np"], m["pd"]; norm_items, make_fac, build_full, MODE, ev_ok, worse, run, stop8, NIGHT, KEY, G, MULTS, SMINS = (m[k] for k in ("norm_items", "make_fac", "build_full", "MODE", "ev_ok", "worse", "run", "stop8", "NIGHT", "KEY", "G", "MULTS", "SMINS"))
START = 90982 / 1e5 - 1; START305 = 91717 / 1e5 - 1; N = 7; BASE = (10.0, "下限 0.3")
if __name__ == "__main__":
    cum = int(_ARGV[1]); rows = []; items, _, g0 = norm_items(KEY); assert abs(g0 - G) < 1e-12
    fac = make_fac(items, True, 0.5); res = {}; r305 = pd.read_csv("results/q305_lottery_near_floor.csv"); CK = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
    for mm in MULTS:
        its = list(items) + [(s_, i, w * 0.25 * 8.0 / mm) for s_, i, w in NIGHT]; MODE["k"] = "E1"; T, dates = build_full(its, None, G, fac, mm); MODE["k"] = None; gr = round(float(max((T[t][1][-1] > 0).mean() for t in ("lo", "cl"))) * 100, 1)
        for smin, sn in SMINS:
            c = run(T, dates, START305, smin); y = r305[(abs(r305["mult"] - mm) < 1e-9) & (r305["shrink"] == sn)].iloc[0]; assert all(abs(c[k] - y[k]) < 0.05 for k in CK), (mm, sn, c, y.to_dict())
            r = run(T, dates, START, smin); r2 = run(T, dates, START, smin, weeks=104); r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1)
            r.update({f"reach104_{w}": r2[f"reach_{w}"] for w in ("W1", "W2")}); r.update({f"fail104_{w}": r2[f"fail_{w}"] for w in ("W1", "W2")}); s8 = stop8(T, dates, START, smin); r["stop8_W1"], r["stop8_W2"] = s8; r["guard_rate_full"] = gr; res[(mm, sn)] = r
        print("done mult", mm, "(照合: Q305 の行を再現 OK)", flush=True)
    b = res[BASE]
    for (mm, sn), r in res.items():
        isb = (mm, sn) == BASE; v = "基準" if isb else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし"))
        tag = [] if isb else ((["勝負型"] if all(r[f"reach_{w}"] >= b[f"reach_{w}"] + 2.0 for w in ("W1", "W2")) else []) + (["延命型"] if all(r[f"fail_{w}"] <= b[f"fail_{w}"] - 10.0 for w in ("W1", "W2")) else []))
        rows.append(dict(mult=mm, shrink=sn, cells=0 if isb else 1, verdict=v, ref_tag="・".join(tag), **r))
    D = pd.DataFrame(rows); D.to_csv("results/q322_lottery_resize_1215.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330)
    print(f"\n== Q322(累積セル {cum} + {N} = {cum + N}・宝くじ 開始 {START * 100:+.2f}%・到達 % / 全停止 % / 週数・W1 = 2021-08〜・W2 = 〜2021-07) =="); print(D[["mult", "shrink", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "verdict", "ref_tag", "stop8_W1", "stop8_W2", "reach104_W1", "fail104_W1", "reach104_W2", "fail104_W2"]].to_string(index=False))
    ok = D[(D.cells == 1) & (D.verdict == "改善")].sort_values("score", ascending=False)
    print("\n選び方: 改善の型 =", [(r.mult, r.shrink, r.score) for r in ok.itertuples()] if len(ok) else "なし → いまのまま(10.0 倍 × 下限 0.3)", "/ 基準 score", float(D[D.cells == 0].score.iloc[0]))
    print(f"セルの判定: 改善 {int((D.verdict == '改善').sum())}・影響なし {int((D.verdict == '影響なし').sum())}・悪化 {int((D.verdict == '悪化').sum())} / {N}")

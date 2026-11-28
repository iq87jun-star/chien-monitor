# -*- coding: utf-8 -*-
"""[Q301 は下の説明を参照。以下は Q286 と同じ前半]
docs/244 Q286(2026-11-25 登録・ユーザー「各口座最適ガードを考案してください」・セル 63): 口座ごとのガードの最適な組み合わせ(Fintokei 3 口座・FTMO 50k 2 口座)。
組み合わせ(8): SKEW の見送り × 200 日線の上 0.5 倍 × 損失枠の縮小(下限 0.5)。場面(9): 5 口座のいまの段階と次の段階。「いま」の開始残高は 2026-11-25 06:22 JST。
倍率・決済の型・日次ガードは Q263b の場面のまま。夜の指数は配備・予定どおり(FTMO 7058 いま・パール いま・FTMO 50k 次・トパーズ 次・パール 次)。
判定: 各セル = Q233 の ev_ok(その場面のいまの組み合わせに対して)。その場面の最適 = ev_ok の中で(① 到達 − 失格)+(② 到達 − 失格)が最大。無ければ「いまの組み合わせが最適」。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q286_guard_combo_per_account_eval.py <累積セル数>   出力: results/q286_guard_combo_eval.csv"""
import os, sys, itertools
_ARGV = list(sys.argv)
HERE = os.path.dirname(os.path.abspath(__file__)); _s = open(os.path.join(HERE, "q263b_monday_night_index_account_model.py"), encoding="utf-8").read()
n = {"__name__": "q263b_head", "__file__": os.path.join(HERE, "q263b_monday_night_index_account_model.py")}; exec(compile(_s.split("\nrows = []\n")[0], "q263b_head", "exec"), n)
np, pd = n["np"], n["pd"]; n3 = n["n3"]; norm_items, make_fac, build_full, sim_eval, MODE, PM, table_x, paths_fac, ev_ok = (n[k] for k in ("norm_items", "make_fac", "build_full", "sim_eval", "MODE", "PM", "table_x", "paths_fac", "ev_ok")); VIX = n3["VIX"]; _hot0 = n["hot"]; _C = {}
def _v(d): x = VIX.reindex([pd.Timestamp(d) - pd.Timedelta(days=3)], method="ffill").values[0]; return x if x == x else 0.0
HOTF = {"L": lambda d: 25 < _v(d) <= 30, "H": lambda d: _v(d) > 30}
def band_table(sym, band):                                                  # Q269b と同じ
    k = (sym, band)
    if k not in _C: n["hot"] = HOTF[band]; n["_N"].pop(sym, None); _C[k] = n["night_table"](sym); n["_N"].pop(sym, None); n["hot"] = _hot0
    return _C[k]
paths_fac.__globals__["table"] = lambda sym, idx: band_table(sym[:-2], sym[-1]) if sym[-2:] in ("@L", "@H") else table_x(sym, idx)
IDX = ("NAS100", "US500", "US30", "JP225", "UK100"); NIGHT = [(s + "@L", True, 0.05) for s in IDX] + [(s + "@H", True, 0.10) for s in IDX]
# ---------------- Q301 ----------------
# docs/244 Q301(2026-11-29 登録・毎朝の改良検証・台帳 I-12・セル 5): FN 14166201(月曜の円クロス 6.0 倍 + 200 日線 + 縮小)に、荒れた週の月曜の夜の指数を足す形。
# 場面: P1a = 目標 +8%・開始 +0.235% / P1b = 目標 +8%・開始 +1.973% / P2 = 目標 +5%・開始 0。G2(200 日線の上 0.5 倍 + 縮小の下限 0.5・SKEW なし)・24 時間・全決済ガード 4%・失格線 −10%・全停止 −9%。
# 型: N1 = 指数 5 本・重み 0.05 × 月曜の倍率(VIX 25〜30)・30 超は 2 倍(配備と同じ帯の形)/ N05 = その半分。基準 = 夜なし。P2 の N1 は過去の値の再計算(セル 0)。
# 登録の誤記: 登録では N1 を「Q263b と同じ置き方」、照合先を Q263b の FTMO 50k 次(92.9 / 1.9・82.7 / 6.7)と書いたが、その行は古い形(指数 2 本・帯なし)。登録に数字で書いた形(5 本・帯つき)と同じ過去の行は Q286 の FTMO 50k 次「200 日線 + 縮小」(93.2 / 2.0 / 8・86.2 / 6.2 / 9)で、照合先だけをそちらに直した。型・判定・選び方は変えていない。
# 判定 = ev_ok / 悪化 / 影響なし。選び方 = 3 場面とも悪化でなく 1 場面以上で改善の型をすべて挙げ score 合計が最大。無ければ足さない。
# 使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q301_fn6201_add_monday_night_index.py <累積セル数>   出力: results/q301_fn6201_night_index.csv
MON4 = n["MON4"]; G = 0.04; MULT = 6.0; SC = [("P1a 目標 8%・開始 +0.235%", 100235 / 1e5 - 1, 0.08), ("P1b 目標 8%・開始 +1.973%", 101973 / 1e5 - 1, 0.08), ("P2 目標 5%・開始 0", 0.0, 0.05)]
VAR = [("基準(夜なし)", None), ("N1 夜の指数(配備と同じ大きさ)", 1.0), ("N05 夜の指数(半分)", 0.5)]
def worse(b, v): return bool(any(v[f"reach_{w}"] < b[f"reach_{w}"] - 1.0 or v[f"fail_{w}"] > b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")))
def run(T, dates, start, target):
    r = {}
    for wn, sel in (("W1", np.array([d >= PM for d in dates])), ("W2", np.array([d < PM for d in dates]))):
        cols = np.arange(len(dates))[sel]; rr = [sim_eval(T[tag], cols, start, target, 0.10, 0.01, 0.5, False) for tag in ("lo", "cl")]; r[f"reach_{wn}"] = round(min(x[0] for x in rr), 1); r[f"fail_{wn}"] = round(max(x[1] for x in rr), 1); r[f"weeks_{wn}"] = max((x[2] or 0) for x in rr)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 5; rows = []; fac = make_fac(MON4, False, 0.5); TT = {}
    for vn, k in VAR:
        its = list(MON4) + ([] if k is None else [(s_, i, w * k) for s_, i, w in NIGHT]); MODE["k"] = None; TT[vn] = build_full(its, None, G, fac, MULT); print("built", vn, flush=True)
    for sn, start, target in SC:
        b = None
        for vn, k in VAR:
            T, dates = TT[vn]; r = run(T, dates, start, target); r["guard_rate"] = round(float(max((T[t][1][-1] > 0).mean() for t in ("lo", "cl"))) * 100, 1)
            if k is None: b = r
            if sn.startswith("P2") and k is None: assert (r["reach_W1"], r["fail_W1"], r["weeks_W1"], r["reach_W2"], r["fail_W2"], r["weeks_W2"]) == (89.1, 1.9, 10, 77.6, 6.6, 10), ("Q296 p2", r)
            if sn.startswith("P2") and k == 1.0: assert (r["reach_W1"], r["fail_W1"], r["weeks_W1"], r["reach_W2"], r["fail_W2"], r["weeks_W2"]) == (93.2, 2.0, 8, 86.2, 6.2, 9), ("Q286 FTMO 50k 次・200 日線 + 縮小・夜あり", r)
            cell = 0 if (k is None or (sn.startswith("P2") and k == 1.0)) else 1
            rows.append(dict(scene=sn, variant=vn, cells=cell, verdict="基準" if k is None else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")), **r))
        print("done", sn, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q301_fn6201_night_index.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200)
    print(f"\n== Q301(累積セル {cum} + {N} = {cum + N}・照合: P2 の基準 = Q296 の p2、P2 の N1 = Q286 の FTMO 50k 次(200 日線 + 縮小・夜あり)と一致・到達 % / 失格 % / 中央の週数) =="); print(D[["scene", "variant", "guard_rate", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "verdict", "cells"]].to_string(index=False))
    print("\n選び方(3 場面とも悪化でなく 1 場面以上で改善の型・score の 3 場面合計):"); base = round(float(D[D.verdict == "基準"].score.sum()), 1); ok = []
    for vn, g in D[D.verdict != "基準"].groupby("variant", sort=False):
        good = (not (g.verdict == "悪化").any()) and (g.verdict == "改善").any(); print(f"  {vn}: 判定 {list(g.verdict)}・score 合計 {round(float(g.score.sum()), 1)}(基準 {base})→ {'該当' if good else '該当しない'}")
        if good: ok.append((round(float(g.score.sum()), 1), vn))
    print("  → 追加の候補 =", max(ok)[1] if ok else "なし(夜の指数は足さない)")
    x = D[D.cells == 1]; print(f"新しいセルの判定: 改善 {int((x.verdict == '改善').sum())}・影響なし {int((x.verdict == '影響なし').sum())}・悪化 {int((x.verdict == '悪化').sum())} / {N}")

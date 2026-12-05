# -*- coding: utf-8 -*-
"""[Q304 は下の説明を参照。以下は Q286 と同じ前半]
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
# ---------------- Q304 ----------------
# docs/244 Q304(2026-12-01 登録・毎朝の改良検証・台帳 I-15・診断・セル 0): Fintokei 3 口座 — 全決済ガードの線を越えた 1 時間足の中で、損失がどこまで進んだか。
# 場面・型は Q299 と同じ(T0 いまの形 / T1 幅 2.0% / T2 倍率 0.8 倍 / T3 両方)。満額(数量の段階 1.0)の各週の日次指標の経路から、線(−幅)を最初に割った足の
#   (a) 安値基準の超過 = −(安値基準の指標)− 幅   (b) 終値基準の超過 = 終値基準の指標が最初に線を割った足の −(指標)− 幅   を残高比で取る。
# 数字の使い方: 発動の年あたりの回数(発動率 × 50)・超過の平均 / 中央 / 95% / 最大・超過 > (3.0 − 幅) の割合と年あたりの回数・模型の置き方(幅 × 0.1)との比。照合: 発動率が Q299 の guard_rate と一致。
# 使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q304_guard_bar_overshoot_hourly_model.py   出力: results/q304_guard_bar_overshoot.csv
B = [("トパーズ", "6104739", "いま", 8.0, "E1", False, 0.026, 0.5), ("トパーズ", "6104739", "次(6 倍)", 6.0, "E1", True, 0.026, 0.5),
     ("ルビー", "6104736", "いま", 8.35, "E1", False, 0.024, 1.0), ("ルビー", "6104736", "次(6.3 倍)", 6.3, "E1", False, 0.024, 1.0),
     ("パール", "6071612", "いま", 5.57, "E1", True, 0.024, 1.0), ("パール", "6071612", "次", 5.57, "E1", True, 0.024, 1.0)]
TYPES = [("T0 基準", None, 1.0), ("T1 幅 2.0%", 0.020, 1.0), ("T2 倍率 0.8 倍", None, 0.8), ("T3 幅 2.0% + 倍率 0.8 倍", 0.020, 0.8)]
_G = build_full.__globals__; _orig = _G["run_guard"]; CAP = []
def _wrap(P, g, theta=None):
    rec = {"g": g, "n": len(P)}
    for tag in ("lo", "cl"):
        ov = []
        for p in P:
            M = p["met"][tag]; hit = np.where(M <= -g)[0]
            if len(hit): ov.append(float(-M[int(hit[0])] - g))
        rec[tag] = np.array(ov)
    CAP.append(rec); return _orig(P, g, theta) if theta is not None else _orig(P, g)
_G["run_guard"] = _wrap
def stats(ov, n, g):
    k = len(ov); room = 0.03 - g
    if k == 0: return dict(fires=0, fires_per_year=0.0, mean=0.0, median=0.0, p95=0.0, max=0.0, share_over3=0.0, over3_per_year=0.0, ratio_to_model=0.0)
    return dict(fires=k, fires_per_year=round(k / n * 50, 2), mean=round(float(ov.mean()) * 100, 3), median=round(float(np.median(ov)) * 100, 3), p95=round(float(np.quantile(ov, 0.95)) * 100, 3), max=round(float(ov.max()) * 100, 3),
                share_over3=round(float((ov > room + 1e-12).mean()) * 100, 1), over3_per_year=round(float((ov > room + 1e-12).sum()) / n * 50, 3), ratio_to_model=round(float(ov.mean()) / (0.1 * g), 2))
if __name__ == "__main__":
    rows = []; r299 = pd.read_csv("results/q299_fintokei_after_second_warning.csv")
    for nm, key, stage, mm, mode, night, gcur, fi in B:
        items, _, _ = norm_items(key); itx = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; its = itx + (NIGHT if night else []); fac = make_fac(items, True, 0.5)
        for tn, gw, f in TYPES:
            g = gcur if gw is None else gw; CAP.clear(); MODE["k"] = mode; T, dates = build_full(its, None, g, fac, mm * f); MODE["k"] = None
            assert len(CAP) >= 1, "run_guard が呼ばれていない(取り出せない)"; rec = CAP[-1]; nw = rec["n"]; assert nw == len(dates)
            gr = round(float(max((T[t][1][-1] > 0).mean() for t in ("lo", "cl"))) * 100, 1); y = r299[(r299.acct == nm) & (r299.stage == stage) & (r299.type == tn)].iloc[0]; assert abs(gr - y.guard_rate) < 0.05, (nm, stage, tn, gr, y.guard_rate)
            assert len(rec["lo"]) == int((T["lo"][1][-1] > 0).sum()) and len(rec["cl"]) == int((T["cl"][1][-1] > 0).sum()), (nm, stage, tn)
            for basis, tag in (("安値基準", "lo"), ("終値基準", "cl")):
                rows.append(dict(acct=nm, stage=stage, type=tn, width_pct=round(g * 100, 1), mult=round(mm * f, 2), basis=basis, weeks=nw, room_to_3pct=round((0.03 - g) * 100, 1), model_over=round(0.1 * g * 100, 2), **stats(rec[tag], nw, g)))
        print("done", nm, stage, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q304_guard_bar_overshoot.csv", index=False)
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200)
    print("\n== Q304(診断・セル 0・超過は残高比のポイント・照合: 発動率が Q299 と一致) =="); print(D.to_string(index=False))
    flag = D[(D.ratio_to_model > 2.0) | ((D.basis == "終値基準") & (D.over3_per_year >= 0.2))]
    print("\n報告の条件(平均の超過 > 模型の 2 倍、または 終値基準で 3% 超えが年 0.2 回以上)に当たる行:", len(flag)); print(flag[["acct", "stage", "type", "basis", "fires_per_year", "mean", "model_over", "ratio_to_model", "share_over3", "over3_per_year"]].to_string(index=False) if len(flag) else "なし")

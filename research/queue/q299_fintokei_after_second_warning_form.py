# -*- coding: utf-8 -*-
"""[Q299 は下の説明を参照。以下は Q286 と同じ前半]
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
# ---------------- Q299 ----------------
# docs/244 Q299(2026-11-29 登録・毎朝の改良検証・台帳 I-10・セル 6): Fintokei 3 口座 — 注意 2 回目の後の形を「幅 2.0%」「倍率 0.8 倍」「両方」で比べ直す。
# 場面・開始残高は Q289・Q297 と同じ。型: T0 基準 / T1 幅 2.0% / T2 倍率 0.8 倍 / T3 両方(新しいセルは T3 の 6 場面)。
# 3% 超えの見込み回数(年)= 「いま」の発動回数 × 1[幅 + すべり × 数量の係数 > 3.0%]・すべり 0.2 / 0.4 / 0.6%。
# 選び方: 口座ごとに T1〜T3 のうち 3 通りのすべりのすべてで見込み回数が最小の型 → score の 2 場面合計が最大。無ければ すべり 0.6% の回数が最小(同数は score)。
# 使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q299_fintokei_after_second_warning_form.py <累積セル数>   出力: results/q299_fintokei_after_second_warning.csv
B = [("トパーズ", "6104739", "いま", 8.0, 35338207 / 35e6 - 1, 0.08, 0.01, "E1", False, 0.026, 0.5), ("トパーズ", "6104739", "次(6 倍)", 6.0, 0.0, 0.06, 0.01, "E1", True, 0.026, 0.5),
     ("ルビー", "6104736", "いま", 8.35, 10046032 / 1e7 - 1, 0.08, 0.01, "E1", False, 0.024, 1.0), ("ルビー", "6104736", "次(6.3 倍)", 6.3, 0.0, 0.06, 0.01, "E1", False, 0.024, 1.0),
     ("パール", "6071612", "いま", 5.57, 5060687 / 5e6 - 1, 0.08, 0.01, "E1", True, 0.024, 1.0), ("パール", "6071612", "次", 5.57, 0.0, 0.06, 0.01, "E1", True, 0.024, 1.0)]
TYPES = [("T0 基準", None, 1.0, 0), ("T1 幅 2.0%", 0.020, 1.0, 0), ("T2 倍率 0.8 倍", None, 0.8, 0), ("T3 幅 2.0% + 倍率 0.8 倍", 0.020, 0.8, 1)]; SLIP = (0.2, 0.4, 0.6)
def worse(b, v): return bool(any(v[f"reach_{w}"] < b[f"reach_{w}"] - 1.0 or v[f"fail_{w}"] > b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")))
def ev(its, fac, mode, g, mult, start, target, pad0):
    MODE["k"] = mode; T, dates = build_full(its, None, g, fac, mult); MODE["k"] = None; r = {"guard_rate": round(float(max((T[t][1][-1] > 0).mean() for t in ("lo", "cl"))) * 100, 1)}
    for wn, sel in (("W1", np.array([d >= PM for d in dates])), ("W2", np.array([d < PM for d in dates]))):
        cols = np.arange(len(dates))[sel]; rr = [sim_eval(T[tag], cols, start, target, 0.10, pad0, 0.5, False) for tag in ("lo", "cl")]; r[f"reach_{wn}"] = round(min(x[0] for x in rr), 1); r[f"fail_{wn}"] = round(max(x[1] for x in rr), 1); r[f"weeks_{wn}"] = max((x[2] or 0) for x in rr)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); r["fires_per_year"] = round(r["guard_rate"] / 100 * 50, 2); return r
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 6; rows = []; r289 = pd.read_csv("results/q289_warning_policy_eval.csv"); r297 = pd.read_csv("results/q297_fintokei_mult_down.csv"); CK = ("reach_W1", "fail_W1", "reach_W2", "fail_W2", "guard_rate")
    for nm, key, stage, mm, start, target, pad0, mode, night, gcur, fi in B:
        items, _, _ = norm_items(key); itx = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; its = itx + (NIGHT if night else []); fac = make_fac(items, True, 0.5); b = None
        for tn, gw, f, cell in TYPES:
            g = gcur if gw is None else gw; r = ev(its, fac, mode, g, mm * f, start, target, pad0)
            if tn.startswith("T0"): b = r; y = r289[(r289.acct == nm) & (r289.stage == stage) & (r289.verdict == "基準")].iloc[0]
            elif tn.startswith("T1"): y = r289[(r289.acct == nm) & (r289.stage == stage) & (r289.form == "安全側") & (abs(r289.width_pct - 2.0) < 1e-9) & (abs(r289.mult_factor - 1.0) < 1e-9)].iloc[0]
            elif tn.startswith("T2"): y = r297[(r297.acct == nm) & (r297.stage == stage) & (abs(r297.mult_factor - 0.8) < 1e-9)].iloc[0]
            else: y = None
            if y is not None: assert all(abs(r[c] - y[c]) < 0.05 for c in CK), (nm, stage, tn, r, y.to_dict())
            rows.append(dict(acct=nm, stage=stage, type=tn, width_pct=round(g * 100, 1), mult_factor=f, mult=round(mm * f, 2), cells=cell, verdict="基準" if tn.startswith("T0") else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")), **r))
        print("done", nm, stage, flush=True)
    D = pd.DataFrame(rows); assert int(D.cells.sum()) == N
    now = D[D.stage == "いま"].set_index(["acct", "type"]).fires_per_year
    for sl in SLIP: D[f"over3_per_year_slip{sl}"] = [round(float(now[(a, t)]) * (1.0 if w + sl * f > 3.0 + 1e-9 else 0.0), 2) for a, t, w, f in zip(D.acct, D.type, D.width_pct, D.mult_factor)]
    D.to_csv("results/q299_fintokei_after_second_warning.csv", index=False)
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200)
    print(f"\n== Q299(累積セル {cum} + {N} = {cum + N}・照合: T0・T1 は Q289、T2 は Q297 の行と一致・到達 % / 失格 % / 中央の週数) =="); print(D[["acct", "stage", "type", "width_pct", "mult", "guard_rate", "fires_per_year", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "verdict"] + [f"over3_per_year_slip{sl}" for sl in SLIP]].to_string(index=False))
    print("\n選び方(口座ごと・T1〜T3):")
    for nm in ("トパーズ", "ルビー", "パール"):
        x = D[(D.acct == nm) & (~D.type.str.startswith("T0"))]; tab = {}
        for tn, g in x.groupby("type", sort=False): tab[tn] = dict(score=round(float(g.score.sum()), 1), fires=float(g[g.stage == "いま"].fires_per_year.iloc[0]), over=[float(g[g.stage == "いま"][f"over3_per_year_slip{sl}"].iloc[0]) for sl in SLIP], verdicts=list(g.verdict))
        mins = [min(v["over"][i] for v in tab.values()) for i in range(3)]; cand = [tn for tn, v in tab.items() if all(abs(v["over"][i] - mins[i]) < 1e-9 for i in range(3))]
        if cand: pick = max(cand, key=lambda t: tab[t]["score"]); how = "3 通りとも最小の型の中で score 最大"
        else: m6 = min(v["over"][2] for v in tab.values()); cand = [tn for tn, v in tab.items() if abs(v["over"][2] - m6) < 1e-9]; pick = max(cand, key=lambda t: tab[t]["score"]); how = "該当なし → すべり 0.6% の回数が最小"
        b0 = D[(D.acct == nm) & (D.type.str.startswith("T0"))]; print(f"  {nm}: 基準 score 合計 {round(float(b0.score.sum()), 1)}・発動 年 {float(b0[b0.stage == 'いま'].fires_per_year.iloc[0])} 回・3% 超え {[float(b0[b0.stage == 'いま'][f'over3_per_year_slip{sl}'].iloc[0]) for sl in SLIP]}")
        for tn, v in tab.items(): print(f"     {tn}: score 合計 {v['score']}・発動 年 {v['fires']} 回・3% 超え(すべり 0.2 / 0.4 / 0.6%)= {v['over']}・判定 {v['verdicts']}")
        print(f"     → 2 回目の後の形 = {pick}({how}・候補 {cand})")
    print(f"\n新しいセル(T3)の判定: 改善 {int(((D.cells == 1) & (D.verdict == '改善')).sum())}・影響なし {int(((D.cells == 1) & (D.verdict == '影響なし')).sum())}・悪化 {int(((D.cells == 1) & (D.verdict == '悪化')).sum())} / {N}")

# -*- coding: utf-8 -*-
"""[Q308 は下の説明を参照。以下は Q286 と同じ前半]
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
# ---------------- Q307 ----------------
# docs/244 Q307(2026-12-03 登録・毎朝の改良検証・台帳 I-19・診断・セル 0): Fintokei 3 口座の評価中の見込みに、配備中の水曜ロール(4.5 倍)を入れると到達・失格がどれだけ動くか。
# 場面は Q306 B と同じ 6 つ(K 3)。R0 = ロールなし / R1 = roll_week(Roll5 × 4.5)を、その週に月曜を建てる時だけ足す。照合: R0 = Q306 B の K 3。
# 使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q307_fintokei_eval_with_wed_roll.py   出力: results/q307_fintokei_eval_roll.csv
_SG = sim_eval.__globals__; LVQ = _SG["LV"]; NPATH = _SG["NP"]; roll_week = n["roll_week"]; RW = 4.5
def sim_r(T, add, cols, start, target, mdd, pad, smin, K=3, weeks=52, n_paths=NPATH, seed=187):   # Q306 の sim_k に「建てる週だけロールを足す」を加えたもの
    pnl, fired, peak = T[0][:, cols], T[1][:, cols], T[2][:, cols]; ad = add[cols]; nn = pnl.shape[1]; rng = np.random.default_rng(seed); c = np.full(n_paths, float(start)); alive = np.ones(n_paths, bool); res = np.zeros(n_paths, int); wk = np.zeros(n_paths, int); fires = np.zeros(n_paths, int)
    for w in range(weeks):
        if w % 4 == 0: fires[:] = 0
        idx = rng.integers(0, nn, n_paths); floor = np.full(n_paths, -mdd)
        s = np.clip((c - floor) / mdd, smin, 1.0); gi = np.abs(LVQ[None, :] - s[:, None]).argmin(axis=1); act = alive & (fires < K)
        x = np.where(act, pnl[gi, idx], 0.0); pk = np.where(act, peak[gi, idx], -1.0); hit = alive & ((c + pk >= target) | (c + x >= target)); c = c + x; fires += np.where(act, fired[gi, idx], 0); res[hit] = 1; wk[hit] = w + 1; alive &= ~hit
        r = np.where(act & alive, ad[idx], 0.0); hit2 = alive & (c + r >= target); c = c + r; res[hit2] = 1; wk[hit2] = w + 1; alive &= ~hit2
        dead = alive & (c <= floor + pad); res[dead] = 2; alive &= ~dead
    ok = res == 1; return float(ok.mean()) * 100, float((res == 2).mean()) * 100, (int(np.median(wk[ok])) if ok.any() else None)
def run(T, add, dates, start, target, pad):
    r = {}
    for wn, sel in (("W1", np.array([d >= PM for d in dates])), ("W2", np.array([d < PM for d in dates]))):
        cols = np.arange(len(dates))[sel]; rr = [sim_r(T[tag], add, cols, start, target, 0.10, pad, 0.5) for tag in ("lo", "cl")]
        r[f"reach_{wn}"] = round(min(x[0] for x in rr), 1); r[f"fail_{wn}"] = round(max(x[1] for x in rr), 1); r[f"weeks_{wn}"] = max((x[2] or 0) for x in rr)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
# ---------------- Q308 ----------------
# docs/244 Q308(2026-12-04 登録・毎朝の改良検証・台帳 I-20・セル 18): Q299 の 4 型を、水曜ロール(2026 年の水準)込みで出し直す。場面・開始・K 2・すべりは Q299 と同じ。
# 使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q308_fintokei_after_second_warning_with_roll.py <累積セル数>   出力: results/q308_fintokei_after_second_warning_roll.csv
B = [("トパーズ", "6104739", "いま", 8.0, 35338207 / 35e6 - 1, 0.08, 0.01, "E1", False, 0.026, 0.5), ("トパーズ", "6104739", "次(6 倍)", 6.0, 0.0, 0.06, 0.01, "E1", True, 0.026, 0.5),
     ("ルビー", "6104736", "いま", 8.35, 10046032 / 1e7 - 1, 0.08, 0.01, "E1", False, 0.024, 1.0), ("ルビー", "6104736", "次(6.3 倍)", 6.3, 0.0, 0.06, 0.01, "E1", False, 0.024, 1.0),
     ("パール", "6071612", "いま", 5.57, 5060687 / 5e6 - 1, 0.08, 0.01, "E1", True, 0.024, 1.0), ("パール", "6071612", "次", 5.57, 0.0, 0.06, 0.01, "E1", True, 0.024, 1.0)]
TYPES = [("T0 基準", None, 1.0), ("T1 幅 2.0%", 0.020, 1.0), ("T2 倍率 0.8 倍", None, 0.8), ("T3 幅 2.0% + 倍率 0.8 倍", 0.020, 0.8)]; SLIP = (0.2, 0.4, 0.6)
def worse(b, v): return bool(any(v[f"reach_{w}"] < b[f"reach_{w}"] - 1.0 or v[f"fail_{w}"] > b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")))
def runk(T, add, dates, start, target, pad):
    r = {}
    for wn, sel in (("W1", np.array([d >= PM for d in dates])), ("W2", np.array([d < PM for d in dates]))):
        cols = np.arange(len(dates))[sel]; rr = [sim_r(T[tag], add, cols, start, target, 0.10, pad, 0.5, K=2) for tag in ("lo", "cl")]
        r[f"reach_{wn}"] = round(min(x[0] for x in rr), 1); r[f"fail_{wn}"] = round(max(x[1] for x in rr), 1); r[f"weeks_{wn}"] = max((x[2] or 0) for x in rr)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 18; rows = []; r299 = pd.read_csv("results/q299_fintokei_after_second_warning.csv"); CK = ("reach_W1", "fail_W1", "reach_W2", "fail_W2")
    for nm, key, stage, mm, start, target, pad0, mode, night, gcur, fi in B:
        items, _, _ = norm_items(key); itx = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; its = itx + (NIGHT if night else []); fac = make_fac(items, True, 0.5); b = None
        for tn, gw, f in TYPES:
            g = gcur if gw is None else gw; MODE["k"] = mode; T, dates = build_full(its, None, g, fac, mm * f); MODE["k"] = None
            add = roll_week(dates, RW, g); dd = pd.to_datetime(dates); w1 = np.array([x >= PM for x in dd]); y26 = np.array([x.year == 2026 for x in dd]); sc = float(add[y26].mean() / add[w1].mean()); add = add * sc
            y = r299[(r299.acct == nm) & (r299.stage == stage) & (r299.type == tn)].iloc[0]; r0 = runk(T, np.zeros(len(dates)), dates, start, target, pad0); assert all(abs(r0[c] - y[c]) < 0.05 for c in CK), (nm, stage, tn, r0, y.to_dict())
            r = runk(T, add, dates, start, target, pad0)
            if tn.startswith("T0"): b = r
            rows.append(dict(acct=nm, stage=stage, type=tn, width_pct=round(g * 100, 1), mult=round(mm * f, 2), roll_scale=round(sc, 3), cells=0 if tn.startswith("T0") else 1, verdict="基準" if tn.startswith("T0") else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")),
                             **r, score_q299=float(y.score), **{f"over3_per_year_slip{s}": float(y[f"over3_per_year_slip{s}"]) for s in SLIP}))
        print("done", nm, stage, "(照合 OK)", flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q308_fintokei_after_second_warning_roll.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200)
    print(f"\n== Q308(累積セル {cum} + {N} = {cum + N}・ロール 2026 年の水準込み・照合: ロールなしで Q299 と一致) =="); print(D[["acct", "stage", "type", "width_pct", "mult", "roll_scale", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "score_q299", "verdict"]].to_string(index=False))
    print("\n選び方(口座ごと・T1〜T3・Q299 と同じ):")
    for nm in ("トパーズ", "ルビー", "パール"):
        x = D[(D.acct == nm) & (~D.type.str.startswith("T0"))]; tab = {}
        for tn, gg in x.groupby("type", sort=False): tab[tn] = dict(score=round(float(gg.score.sum()), 1), s299=round(float(gg.score_q299.sum()), 1), over=[float(gg[gg.stage == "いま"][f"over3_per_year_slip{s}"].iloc[0]) for s in SLIP], verdicts=list(gg.verdict))
        mins = [min(v["over"][i] for v in tab.values()) for i in range(3)]; cand = [tn for tn, v in tab.items() if all(abs(v["over"][i] - mins[i]) < 1e-9 for i in range(3))]
        pick = max(cand, key=lambda t: tab[t]["score"]); pick299 = max(cand, key=lambda t: tab[t]["s299"])
        b0 = D[(D.acct == nm) & (D.type.str.startswith("T0"))]; print(f"  {nm}: 基準 score 合計 {round(float(b0.score.sum()), 1)}(Q299 {round(float(b0.score_q299.sum()), 1)})")
        for tn, v in tab.items(): print(f"     {tn}: score 合計 {v['score']}(Q299 {v['s299']})・3% 超え {v['over']}・判定 {v['verdicts']}")
        print(f"     → ロール込みの選び = {pick}(候補 {cand})/ Q299 の選び = {pick299} / " + ("同じ" if pick == pick299 else "違う"))
    print(f"\nセルの判定: 改善 {int((D.verdict == '改善').sum())}・影響なし {int((D.verdict == '影響なし').sum())}・悪化 {int((D.verdict == '悪化').sum())} / {N}")

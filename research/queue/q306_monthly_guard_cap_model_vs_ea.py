# -*- coding: utf-8 -*-
"""[Q306 は下の説明を参照。以下は Q286 と同じ前半]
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
# ---------------- Q306 ----------------
# docs/244 Q306(2026-12-02 登録・毎朝の改良検証・台帳 I-18・A 診断 セル 0 + B セル 18): 全決済ガードの月内の上限。K = 「月内(4 週の区切り)に K 回発動したら残りを休む」。模型のこれまで = K 2・EA のいま = K 3。
# A: 8 場面で K 2(過去の計算)と K 3(EA)を並べる。B: Fintokei 3 口座 × いま(2026-12-02 朝の残高)/ 次 × K {1, 2, なし} を基準 K 3 と ev_ok で判定。
# 選び方: 口座ごとに 2 段階とも悪化でなく 1 つ以上改善の型をすべて挙げ score の 2 段階合計が最大。無ければいまのまま。併記: 104 週・年あたりの発動回数。照合: K 2 で Q299 T0・Q305 基準・Q301 P1a 基準と一致。
# 使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q306_monthly_guard_cap_model_vs_ea.py <累積セル数>   出力: results/q306_monthly_guard_cap.csv
_SG = sim_eval.__globals__; LVQ = _SG["LV"]; NPATH = _SG["NP"]; MON4 = n["MON4"]
def sim_k(T, cols, start, target, mdd, pad, smin, trail, K, weeks=52, n_paths=NPATH, seed=187):   # sim_eval と同じ。違いは「fires < 2」→「fires < K」と発動回数の集計だけ
    pnl, fired, peak = T[0][:, cols], T[1][:, cols], T[2][:, cols]; nn = pnl.shape[1]; rng = np.random.default_rng(seed); c = np.full(n_paths, float(start)); hwm = np.full(n_paths, max(float(start), 0.0)); alive = np.ones(n_paths, bool); res = np.zeros(n_paths, int); wk = np.zeros(n_paths, int); fires = np.zeros(n_paths, int); totf = 0; aw = 0
    for w in range(weeks):
        if w % 4 == 0: fires[:] = 0
        idx = rng.integers(0, nn, n_paths); floor = (np.minimum(hwm, 0.10) - mdd) if trail else np.full(n_paths, -mdd)
        s = np.ones(n_paths) if smin is None else np.clip((c - floor) / mdd, smin, 1.0); gi = np.abs(LVQ[None, :] - s[:, None]).argmin(axis=1); act = (alive & (fires < K)) if K is not None else alive.copy(); aw += int(alive.sum())
        x = np.where(act, pnl[gi, idx], 0.0); pk = np.where(act, peak[gi, idx], -1.0); hit = alive & ((c + pk >= target) | (c + x >= target)); c = c + x; f = np.where(act, fired[gi, idx], 0); fires += f; totf += int(f.sum()); res[hit] = 1; wk[hit] = w + 1; alive &= ~hit
        dead = alive & (c <= floor + pad); res[dead] = 2; alive &= ~dead; hwm = np.maximum(hwm, c)
    ok = res == 1; return float(ok.mean()) * 100, float((res == 2).mean()) * 100, (int(np.median(wk[ok])) if ok.any() else None), (totf / aw * 50 if aw else 0.0)
def worse(b, v): return bool(any(v[f"reach_{w}"] < b[f"reach_{w}"] - 1.0 or v[f"fail_{w}"] > b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")))
def run(T, dates, start, target, pad, smin, K, weeks=52):
    r = {}
    for wn, sel in (("W1", np.array([d >= PM for d in dates])), ("W2", np.array([d < PM for d in dates]))):
        cols = np.arange(len(dates))[sel]; rr = [sim_k(T[tag], cols, start, target, 0.10, pad, smin, False, K, weeks=weeks) for tag in ("lo", "cl")]
        r[f"reach_{wn}"] = round(min(x[0] for x in rr), 1); r[f"fail_{wn}"] = round(max(x[1] for x in rr), 1); r[f"weeks_{wn}"] = max((x[2] or 0) for x in rr); r[f"fires_{wn}"] = round(max(x[3] for x in rr), 2)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
# 口座, キー, 段階, 倍率, 過去の計算の開始, いまの開始(B 用), 目標, pad, 決済, 夜の指数, 幅, 指数の係数
FT = [("トパーズ", "6104739", "いま", 8.0, 35338207 / 35e6 - 1, 34459118 / 35e6 - 1, 0.08, 0.01, "E1", False, 0.026, 0.5), ("トパーズ", "6104739", "次", 6.0, 0.0, 0.0, 0.06, 0.01, "E1", True, 0.026, 0.5),
      ("ルビー", "6104736", "いま", 8.35, 10046032 / 1e7 - 1, 9816910 / 1e7 - 1, 0.08, 0.01, "E1", False, 0.024, 1.0), ("ルビー", "6104736", "次", 6.3, 0.0, 0.0, 0.06, 0.01, "E1", False, 0.024, 1.0),
      ("パール", "6071612", "いま", 5.57, 5060687 / 5e6 - 1, 4960208 / 5e6 - 1, 0.08, 0.01, "E1", True, 0.024, 1.0), ("パール", "6071612", "次", 5.57, 0.0, 0.0, 0.06, 0.01, "E1", True, 0.024, 1.0)]
KS = [(1, "K 1"), (2, "K 2"), (3, "K 3(いま)"), (None, "なし")]; CK = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 18; rows = []; r299 = pd.read_csv("results/q299_fintokei_after_second_warning.csv"); r305 = pd.read_csv("results/q305_lottery_near_floor.csv"); r301 = pd.read_csv("results/q301_fn6201_night_index.csv")
    for nm, key, stage, mm, s_old, s_now, target, pad0, mode, night, g, fi in FT:
        items, _, _ = norm_items(key); itx = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; its = itx + (NIGHT if night else []); fac = make_fac(items, True, 0.5)
        MODE["k"] = mode; T, dates = build_full(its, None, g, fac, mm); MODE["k"] = None
        st299 = "いま" if stage == "いま" else [x for x in r299[r299.acct == nm].stage.unique() if x != "いま"][0]; y = r299[(r299.acct == nm) & (r299.stage == st299) & (r299.type.str.startswith("T0"))].iloc[0]
        a2 = run(T, dates, s_old, target, pad0, 0.5, 2); assert all(abs(a2[c] - y[c]) < 0.05 for c in CK), (nm, stage, a2, y.to_dict()); a3 = run(T, dates, s_old, target, pad0, 0.5, 3)
        for kn, r in (("K 2(過去の計算)", a2), ("K 3(EA)", a3)): rows.append(dict(part="A", acct=nm, stage=stage, K=kn, start_pct=round(s_old * 100, 2), cells=0, verdict="", **r))
        res = {kn: (run(T, dates, s_now, target, pad0, 0.5, K), run(T, dates, s_now, target, pad0, 0.5, K, weeks=104)) for K, kn in KS}; b = res["K 3(いま)"][0]
        for K, kn in KS:
            r, r2 = res[kn]; isb = (K == 3); v = "基準" if isb else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし"))
            rows.append(dict(part="B", acct=nm, stage=stage, K=kn, start_pct=round(s_now * 100, 2), cells=0 if isb else 1, verdict=v, **r, **{f"reach104_{w}": r2[f"reach_{w}"] for w in ("W1", "W2")}, **{f"fail104_{w}": r2[f"fail_{w}"] for w in ("W1", "W2")}))
        print("done", nm, stage, "(照合 OK)", flush=True)
    # A: 宝くじ(Q305 の基準)
    items, _, g0 = norm_items("531343523"); fac = make_fac(items, True, 0.5); its = list(items) + [(s_, i, w * 0.25) for s_, i, w in NIGHT]; MODE["k"] = "E1"; T, dates = build_full(its, None, 0.04, fac, 8.0); MODE["k"] = None
    y = r305[(abs(r305["mult"] - 8.0) < 1e-9) & (r305["shrink"] == "下限 0.5")].iloc[0]; a2 = run(T, dates, 91717 / 1e5 - 1, 0.10, 0.005, 0.5, 2); assert all(abs(a2[c] - y[c]) < 0.05 for c in CK), ("宝くじ", a2, y.to_dict()); a3 = run(T, dates, 91717 / 1e5 - 1, 0.10, 0.005, 0.5, 3)
    for kn, r in (("K 2(過去の計算)", a2), ("K 3(EA)", a3)): rows.append(dict(part="A", acct="宝くじ", stage="いま", K=kn, start_pct=round((91717 / 1e5 - 1) * 100, 2), cells=0, verdict="", **r))
    print("done 宝くじ(照合 OK)", flush=True)
    # A: FN 14166201(Q301 の P1a 基準)
    fac = make_fac(MON4, False, 0.5); MODE["k"] = None; T, dates = build_full(list(MON4), None, 0.04, fac, 6.0)
    y = r301[(r301.scene.str.startswith("P1a")) & (r301.variant.str.startswith("基準"))].iloc[0]; a2 = run(T, dates, 100235 / 1e5 - 1, 0.08, 0.01, 0.5, 2); assert all(abs(a2[c] - y[c]) < 0.05 for c in CK), ("FN 6201", a2, y.to_dict()); a3 = run(T, dates, 100235 / 1e5 - 1, 0.08, 0.01, 0.5, 3)
    for kn, r in (("K 2(過去の計算)", a2), ("K 3(EA)", a3)): rows.append(dict(part="A", acct="FN 14166201", stage="P1", K=kn, start_pct=round((100235 / 1e5 - 1) * 100, 2), cells=0, verdict="", **r))
    print("done FN 14166201(照合 OK)", flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q306_monthly_guard_cap.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200)
    A = D[D.part == "A"]; print("\n== Q306 A(診断・セル 0・K 2 = 過去の計算と一致を確認済み) =="); print(A[["acct", "stage", "K", "start_pct", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "fires_W1", "fires_W2"]].to_string(index=False))
    mv = []
    for (nm, st), gdf in A.groupby(["acct", "stage"], sort=False):
        x2, x3 = gdf.iloc[0], gdf.iloc[1]; dd = {c: round(float(x3[c] - x2[c]), 1) for c in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")}; mv.append((nm, st, dd, max(abs(v) for v in dd.values()) >= 1.0))
    print("K 2 → K 3 の差(到達 W1 / 失格 W1 / 到達 W2 / 失格 W2):"); [print("  ", m) for m in mv]; print("1 ポイント以上動いた場面:", sum(1 for m in mv if m[3]), "/", len(mv))
    Bd = D[D.part == "B"]; print(f"\n== Q306 B(累積セル {cum} + {N} = {cum + N}・基準 = K 3) =="); print(Bd[["acct", "stage", "K", "start_pct", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "verdict", "fires_W1", "fires_W2", "reach104_W1", "fail104_W1", "reach104_W2", "fail104_W2"]].to_string(index=False))
    print("\n選び方(口座ごと):")
    for nm in ("トパーズ", "ルビー", "パール"):
        x = Bd[Bd.acct == nm]; cand = []
        for kn in ("K 1", "K 2", "なし"):
            gk = x[x.K == kn]; vs = list(gk.verdict)
            if "悪化" not in vs and "改善" in vs: cand.append((kn, round(float(gk.score.sum()), 1)))
            print(f"   {nm} {kn}: 判定 {vs}・score 合計 {round(float(gk.score.sum()), 1)}")
        b0 = round(float(x[x.K == 'K 3(いま)'].score.sum()), 1); print(f"  → {nm}: 基準 score 合計 {b0}・候補 {cand} → " + (max(cand, key=lambda t: t[1])[0] if cand else "いまのまま(K 3)"))
    print(f"\nセルの判定: 改善 {int((Bd.verdict == '改善').sum())}・影響なし {int((Bd.verdict == '影響なし').sum())}・悪化 {int((Bd.verdict == '悪化').sum())} / {N}")

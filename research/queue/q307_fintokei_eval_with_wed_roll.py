# -*- coding: utf-8 -*-
"""[Q307 は下の説明を参照。以下は Q286 と同じ前半]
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
FT = [("トパーズ", "6104739", "いま", 8.0, 34459118 / 35e6 - 1, 0.08, "E1", False, 0.026, 0.5), ("トパーズ", "6104739", "次", 6.0, 0.0, 0.06, "E1", True, 0.026, 0.5),
      ("ルビー", "6104736", "いま", 8.35, 9816910 / 1e7 - 1, 0.08, "E1", False, 0.024, 1.0), ("ルビー", "6104736", "次", 6.3, 0.0, 0.06, "E1", False, 0.024, 1.0),
      ("パール", "6071612", "いま", 5.57, 4960208 / 5e6 - 1, 0.08, "E1", True, 0.024, 1.0), ("パール", "6071612", "次", 5.57, 0.0, 0.06, "E1", True, 0.024, 1.0)]
CK = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
if __name__ == "__main__":
    rows = []; r306 = pd.read_csv("results/q306_monthly_guard_cap.csv"); r306 = r306[(r306.part == "B") & (r306.K == "K 3(いま)")]
    for nm, key, stage, mm, start, target, mode, night, g, fi in FT:
        items, _, _ = norm_items(key); itx = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; its = itx + (NIGHT if night else []); fac = make_fac(items, True, 0.5)
        MODE["k"] = mode; T, dates = build_full(its, None, g, fac, mm); MODE["k"] = None
        z = np.zeros(len(dates)); add = roll_week(dates, RW, g)
        r0 = run(T, z, dates, start, target, 0.01); y = r306[(r306.acct == nm) & (r306.stage == stage)].iloc[0]; assert all(abs(r0[c] - y[c]) < 0.05 for c in CK), (nm, stage, r0, y.to_dict())
        r1 = run(T, add, dates, start, target, 0.01)
        rs = dict(roll_mean_bps=round(float(add.mean()) * 1e4, 1), roll_weeks_nonzero=int((add != 0).sum()), roll_worst_pct=round(float(add.min()) * 100, 2), weeks=len(dates))
        for tn, r in (("R0 ロールなし", r0), ("R1 ロールあり(4.5 倍)", r1)): rows.append(dict(acct=nm, stage=stage, type=tn, start_pct=round(start * 100, 2), **r, **rs))
        print("done", nm, stage, "(照合 OK)", rs, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q307_fintokei_eval_roll.csv", index=False)
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200)
    print("\n== Q307(診断・セル 0・R0 = Q306 B の K 3 と一致) =="); print(D[["acct", "stage", "type", "start_pct", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "roll_mean_bps", "roll_worst_pct"]].to_string(index=False))
    mv = []
    for (nm, st), gdf in D.groupby(["acct", "stage"], sort=False):
        a0, a1 = gdf.iloc[0], gdf.iloc[1]; dd = {c: round(float(a1[c] - a0[c]), 1) for c in ("reach_W1", "fail_W1", "reach_W2", "fail_W2", "weeks_W1", "weeks_W2")}; mv.append((nm, st, dd, max(abs(dd[c]) for c in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")) >= 1.0))
    print("R0 → R1 の差:"); [print("  ", m) for m in mv]; print("1 ポイント以上動いた場面:", sum(1 for m in mv if m[3]), "/", len(mv))

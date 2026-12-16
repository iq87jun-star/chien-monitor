# -*- coding: utf-8 -*-
"""docs/244 Q334(セル 3・2026-12-16 登録・「実行」): 「休む規則」R4(銘柄ごとに、直近 52 週の紙の成績 ≤ 0 ならその銘柄だけ休む)を口座の形に当てはめる。
休む印 = Q333 と同じ(Q331 の簡易の模型の紙の成績・2010-10〜。7058 は SKEW の見送りを入れた紙の成績)。
A = 簡易の模型・並びを保つ(FTMO 52 週: ③②①、Instant v1.23 104 週: ③②①)。B = FTMO の ②① を Q310 の口座模型で(休む週はその銘柄の数量 0)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q334_pause_rule_r4_account_fit.py A | B <口座キー> | sum <累積セル数>
出力: results/q334_part_A.csv・q334_part_B_<口座キー>.csv・q334_pause_rule_r4_account_fit.csv"""
import os, sys, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
NOW = {"521100397": 51964.29 / 5e4 - 1, "531407058": 50122.48 / 5e4 - 1}; NAME = {"521100397": "FTMO 0397", "531407058": "FTMO 7058"}
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; PAIRS = list(WF)
W3 = (pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")); W2 = (pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")); W1 = (pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31"))
WINS = (("W3", "③ 2011-01〜2016-10", W3), ("W2", "② 2016-11〜2021-07", W2), ("W1", "① 2021-08〜2026-07", W1))
if PART == "sum":
    cum = int(_ARGV[2]); A = pd.read_csv("results/q334_part_A.csv"); rows = []
    def g(acct, form, win, col): return float(A[(A.acct == acct) & (A.form == form) & (A.win == win)][col].iloc[0])
    for key in NOW:
        B = pd.read_csv(f"results/q334_part_B_{key}.csv"); b = B[B.form == "基準"].iloc[0]; r = B[B.form == "R4"].iloc[0]; nm = NAME[key]
        notworse = all(r[f"reach_{w}"] >= b[f"reach_{w}"] - 1.0 and r[f"fail_{w}"] <= b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")); d3 = g(nm, "R4", "W3", "fail") - g(nm, "基準", "W3", "fail")
        rows.append(dict(acct=nm, cells=1, B_not_worse=bool(notworse), W3_fail_base=g(nm, "基準", "W3", "fail"), W3_fail_R4=g(nm, "R4", "W3", "fail"), W3_reach_base=g(nm, "基準", "W3", "reach"), W3_reach_R4=g(nm, "R4", "W3", "reach"),
                         **{f"base_{k}": b[k] for k in K6}, **{f"R4_{k}": r[k] for k in K6}, verdict="採用候補" if (notworse and d3 <= -10.0) else "いまのまま"))
    nm = "Instant v1.23"; c23 = all(g(nm, "R4", w, "reach") >= g(nm, "基準", w, "reach") - 3.0 and g(nm, "R4", w, "fail") <= g(nm, "基準", w, "fail") + 2.0 for w in ("W2", "W1")); d3 = g(nm, "R4", "W3", "fail") - g(nm, "基準", "W3", "fail")
    rows.append(dict(acct=nm, cells=1, B_not_worse=bool(c23), W3_fail_base=g(nm, "基準", "W3", "fail"), W3_fail_R4=g(nm, "R4", "W3", "fail"), W3_reach_base=g(nm, "基準", "W3", "reach"), W3_reach_R4=g(nm, "R4", "W3", "reach"), verdict="採用候補" if (c23 and d3 <= -10.0) else "いまのまま"))
    D = pd.DataFrame(rows); D.to_csv("results/q334_pause_rule_r4_account_fit.csv", index=False); print(D.T.to_string()); print(A.to_string(index=False))
    print("セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum())); sys.exit(0)
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
def flag(paper, n=52):
    v = paper.values; out = np.ones(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= 13: out[i] = v[i - k:i].sum() > 0
    return pd.Series(out, index=paper.index)
def paper(skew):
    S = {s: q331.shots(s, skew=skew) for s in PAIRS}; return S, pd.DataFrame({s: S[s].r * S[s].fac * WF[s] * 6.0 for s in PAIRS}).sort_index().fillna(0.0)
if PART == "A":
    rows = []
    for key, skew in (("521100397", False), ("531407058", True)):
        S, X = paper(skew); F = pd.DataFrame({s: flag(X[s]) for s in PAIRS})
        for form, wk in (("基準", X.sum(axis=1)), ("R4", (X * F).sum(axis=1))):
            for wk_, wn, (a, b) in WINS:
                starts = wk.index[(wk.index >= a) & (wk.index <= b)]; r = q331.run_ftmo(wk, starts, NOW[key]); rows.append(dict(acct=NAME[key], form=form, win=wk_, window=wn, n=r["n"], reach=r["reach"], fail=r["fail"], undecided=round(100 - r["reach"] - r["fail"], 1))); print(rows[-1], flush=True)
        if not skew: S0, X0 = S, X
    # Instant v1.23(GBPJPY だけ × 3.222・並びを保つ・104 週・104 週ぶんのデータがある開始週だけ)
    g = (S0["GBPJPY"].r * S0["GBPJPY"].fac * 3.222).reindex(X0.index).fillna(0.0); fg = flag(X0["GBPJPY"])
    def inst(x, a, b, weeks=104, start=20042.68 / 2e4 - 1, hwm0=20338.37 / 2e4 - 1, mdd=0.06, arm=0.02, tgt=0.10):
        v = x.values; idx = np.where((x.index >= a) & (x.index <= b))[0]; idx = idx[idx + weeks <= len(v)]; reach = dead = 0
        for i in idx:
            c = start; hwm = max(hwm0, start); res = 0
            for j in range(i, i + weeks):
                floor = min(hwm - mdd, 0.0); s = min(max((c - floor) / mdd, 0.5), 1.0); c += v[j] * s
                if c <= floor + arm: res = 2; break
                hwm = max(hwm, c)
                if c >= tgt: res = 1; break
            reach += res == 1; dead += res == 2
        n = len(idx); return dict(n=n, reach=round(reach / n * 100, 1), fail=round(dead / n * 100, 1), undecided=round((n - reach - dead) / n * 100, 1))
    for form, x in (("基準", g), ("R4", g * fg)):
        for wk_, wn, (a, b) in WINS:
            rows.append(dict(acct="Instant v1.23", form=form, win=wk_, window=wn, **inst(x, a, b))); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv("results/q334_part_A.csv", index=False)
    chk = {("FTMO 0397", "reach"): 24.3, ("FTMO 0397", "fail"): 26.9, ("FTMO 7058", "reach"): 12.1, ("FTMO 7058", "fail"): 59.8}; D = pd.DataFrame(rows)
    for (ac, col), v in chk.items():
        got = float(D[(D.acct == ac) & (D.form == "基準") & (D.win == "W3")][col].iloc[0]); assert abs(got - v) < 0.05, (ac, col, got, v)
    print("照合 OK(Q331 (c) の ③ の行)", flush=True)
elif PART == "B":
    KEY = _ARGV[2]; skew_paper = KEY == "531407058"; S, X = paper(skew_paper); F = {s: flag(X[s]) for s in PAIRS}
    OFF = {s: {pd.Timestamp(d): 0.0 for d, on in F[s].items() if not on} for s in PAIRS}
    print({s: {"休む月曜(2016-11〜)": int(sum(1 for d in OFF[s] if d >= W2[0])), "全月曜": int((F[s].index >= W2[0]).sum())} for s in PAIRS}, flush=True)
    M = runpy.run_path(os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"), run_name="q310mod")
    evalrow, worse, SC, norm_items, make_fac, mon_levels, MODE, LV = (M[k] for k in ("evalrow", "worse", "SC", "norm_items", "make_fac", "mon_levels", "MODE", "LV")); TOP = len(LV) - 1
    nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == KEY][0]
    def scene(pause):
        items, cap, g = norm_items(key); items = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; fac = make_fac(items, skew, 0.5 if tilt else None)
        if pause:
            n0 = 0
            for (s, ix), dmap in fac.items():
                if ix or s not in OFF: continue
                for d in list(dmap):
                    if pd.Timestamp(d) in OFF[s]: dmap[d] = 0.0; n0 += 1
            print("数量 0 にした月曜 × 銘柄:", n0, flush=True)
        levels = list(range(len(LV))) if smin is not None else [TOP]; MODE["k"] = mode; ML = mon_levels(items, None, fac, mm, levels); MODE["k"] = None
        return {li: ML[li if li in ML else TOP] for li in range(len(LV))}, g
    rows = []
    for form, pz in (("基準", False), ("R4", True)):
        ML, g = scene(pz); r = evalrow(ML, g, NOW[key], target, pad, smin, 0.5, swm)
        if not pz:
            y = pd.read_csv(f"results/q330_part_{key}_base.csv").iloc[0]; assert all(abs(r[k] - y[k]) < 0.05 for k in K6), (r, y.to_dict()); print("照合 OK(Q330 の基準行)", nm, tuple(r[k] for k in K6), flush=True)
        rows.append(dict(acct=nm, form=form, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q334_part_B_{key}.csv", index=False)

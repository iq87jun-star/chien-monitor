# -*- coding: utf-8 -*-
"""docs/244 Q344(セル 6・2026-12-20 登録・「実行」): FTMO 50k の 2 口座を堅実に進める形(P = 休む規則 R4・L = 月曜 4.5 倍・PL = 両方)を、期限なしに近い物差し(104 週)で比べる。
②① = Q310 の口座模型(金の順張り 0.5 と日次ガードあり・12/20 の残高から)。進める長さ H = 52 / 104 週(模型の 52 週の 3 か所だけを H に替える)。
③ = Q331 の簡易の週次(月曜の 4 銘柄・合格 +10%・失格 −9%・7058 は SKEW あり)を H = 52 / 104 週で。
判定(104 週): (i) ②① とも失格 ≤ 基準 (ii) ③ の失格が基準より 10 以上低い (iii) ②① とも合格 ≥ 基準 − 3。選び方 = 3 期間の失格の合計が最小(同点は ②① の 52 週の合格の合計が大きい方)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q344_ftmo50k_steady_forms_no_deadline.py A | B <口座キー> <H> | sum <累積セル数>
出力: results/q344_part_A.csv・q344_part_B_<口座キー>_<H>.csv・q344_ftmo50k_steady_forms.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
NOW = {"521100397": 51964.29 / 5e4 - 1, "531407058": 50122.48 / 5e4 - 1}; NAME = {"521100397": "FTMO 0397", "531407058": "FTMO 7058"}
WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; PAIRS = list(WF); K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
FORMS = (("基準(いま)", 1.0, False), ("P 休む規則", 1.0, True), ("L 4.5 倍", 0.75, False), ("PL 休む規則 + 4.5 倍", 0.75, True))
def flag(paper, n=52):
    v = paper.values; out = np.ones(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= 13: out[i] = v[i - k:i].sum() > 0
    return pd.Series(out, index=paper.index)
def load_q331():
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def paper(q331, skew):
    S = {s: q331.shots(s, skew=skew) for s in PAIRS}; X = pd.DataFrame({s: S[s].r * S[s].fac * WF[s] * 6.0 for s in PAIRS}).sort_index().fillna(0.0); return X, pd.DataFrame({s: flag(X[s]) for s in PAIRS})
if PART == "A":
    q331 = load_q331(); rows = []
    WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
    for key, skew in (("521100397", False), ("531407058", True)):
        X, F = paper(q331, skew)
        for form, f, pz in FORMS:
            wk = ((X * F).sum(axis=1) if pz else X.sum(axis=1)) * f
            for H in (52, 104):
                for k, a, b in WINS:
                    starts = wk.index[(wk.index >= a) & (wk.index <= b)]
                    if H > 52: starts = starts[[wk.index.get_loc(s) + H <= len(wk) for s in starts]]      # 104 週は、104 週ぶんのデータがある開始週だけ
                    r = q331.run_ftmo(wk, starts, NOW[key], n_weeks=H); rows.append(dict(acct=NAME[key], form=form, H=H, win=k, n=r["n"], reach=r["reach"], fail=r["fail"], und=round(100 - r["reach"] - r["fail"], 1)))
            print(NAME[key], form, "done", flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q344_part_A.csv", index=False)
    g = lambda ac, fm, col: float(D[(D.acct == ac) & (D.form == fm) & (D.H == 52) & (D.win == "W3")][col].iloc[0])
    assert (g("FTMO 0397", "基準(いま)", "reach"), g("FTMO 0397", "基準(いま)", "fail"), g("FTMO 0397", "P 休む規則", "reach"), g("FTMO 0397", "P 休む規則", "fail")) == (24.3, 26.9, 12.8, 0.0)
    assert (g("FTMO 7058", "基準(いま)", "reach"), g("FTMO 7058", "基準(いま)", "fail"), g("FTMO 7058", "P 休む規則", "reach"), g("FTMO 7058", "P 休む規則", "fail")) == (12.1, 59.8, 11.6, 0.4); print("照合 OK(Q334 の A の行)")
    print(D[D.win == "W3"].pivot_table(index=["acct", "form"], columns="H", values=["reach", "fail", "und"]).to_string())
elif PART == "B":
    KEY, H = _ARGV[2], int(_ARGV[3]); q331 = load_q331(); X, F = paper(q331, KEY == "531407058")
    OFF = {s: {pd.Timestamp(d) for d, on in F[s].items() if not on} for s in PAIRS}
    p310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); src = open(p310, encoding="utf-8").read()
    assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", f"s + {H}").replace("s + 51", f"s + {H - 1}").replace("return 0, 52", f"return 0, {H}")
    M = {"__name__": "q310mod", "__file__": p310}; sys.argv = [p310]; exec(compile(src, p310, "exec"), M)
    evalrow, SC, norm_items, make_fac, mon_levels, MODE, LV, STARTS = (M[k] for k in ("evalrow", "SC", "norm_items", "make_fac", "mon_levels", "MODE", "LV", "STARTS")); TOP = len(LV) - 1
    print(KEY, "H", H, "開始週の数", {k: len(v) for k, v in STARTS.items()}, flush=True)
    nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == KEY][0]
    def scene(mult, pause):
        items, cap, g = norm_items(key); items = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; fac = make_fac(items, skew, 0.5 if tilt else None)
        if pause:
            for (s, ix), dmap in fac.items():
                if ix or s not in OFF: continue
                for d in list(dmap):
                    if pd.Timestamp(d) in OFF[s]: dmap[d] = 0.0
        levels = list(range(len(LV))) if smin is not None else [TOP]; MODE["k"] = mode; ML = mon_levels(items, None, fac, mult, levels); MODE["k"] = None
        return {li: ML[li if li in ML else TOP] for li in range(len(LV))}, g
    rows = []
    for form, f, pz in FORMS:
        ML, g = scene(mm * f, pz); r = evalrow(ML, g, NOW[key], target, pad, smin, 0.5, swm); rows.append(dict(acct=nm, form=form, H=H, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q344_part_B_{KEY}_{H}.csv", index=False)
else:
    cum = int(_ARGV[2]); A = pd.read_csv("results/q344_part_A.csv"); B = pd.concat([pd.read_csv(f"results/q344_part_B_{k}_{h}.csv") for k in NOW for h in (52, 104)])
    b = lambda ac, fm, h: B[(B.acct == ac) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda ac, fm, h, col: float(A[(A.acct == ac) & (A.form == fm) & (A.H == h) & (A.win == "W3")][col].iloc[0])
    REF = {("FTMO 0397", "基準(いま)"): (95.7, 0.0, 81.6, 1.5), ("FTMO 0397", "P 休む規則"): (92.4, 0.0, 79.6, 0.0), ("FTMO 0397", "L 4.5 倍"): (88.6, 0.0, 75.0, 0.0),
           ("FTMO 7058", "基準(いま)"): (81.4, 0.0, 41.3, 1.5), ("FTMO 7058", "P 休む規則"): (81.0, 0.0, 36.7, 2.6), ("FTMO 7058", "L 4.5 倍"): (72.4, 1.4, 35.7, 0.0)}
    for (ac, fm), v in REF.items():
        r = b(ac, fm, 52); got = (r.reach_W1, r.fail_W1, r.reach_W2, r.fail_W2); assert all(abs(x - y) < 0.05 for x, y in zip(got, v)), (ac, fm, got, v)
    print("照合 OK(52 週: Q334 の B・Q325 の 4.5 倍の行)"); rows = []
    for ac in NAME.values():
        b0 = b(ac, "基準(いま)", 104)
        for fm, f, pz in FORMS:
            r = b(ac, fm, 104); r52 = b(ac, fm, 52); f3 = a3(ac, fm, 104, "fail"); f30 = a3(ac, "基準(いま)", 104, "fail")
            c1 = r.fail_W1 <= b0.fail_W1 and r.fail_W2 <= b0.fail_W2; c2 = f3 <= f30 - 10.0; c3 = r.reach_W1 >= b0.reach_W1 - 3.0 and r.reach_W2 >= b0.reach_W2 - 3.0; base = fm.startswith("基準")
            rows.append(dict(acct=ac, form=fm, cells=0 if base else 1, reach_W1_104=r.reach_W1, fail_W1_104=r.fail_W1, weeks_W1_104=r.weeks_W1, reach_W2_104=r.reach_W2, fail_W2_104=r.fail_W2, weeks_W2_104=r.weeks_W2, reach_W3_104=a3(ac, fm, 104, "reach"), fail_W3_104=f3, und_W3_104=a3(ac, fm, 104, "und"),
                             reach_W1_52=r52.reach_W1, fail_W1_52=r52.fail_W1, reach_W2_52=r52.reach_W2, fail_W2_52=r52.fail_W2, reach_W3_52=a3(ac, fm, 52, "reach"), fail_W3_52=a3(ac, fm, 52, "fail"),
                             c1_fail_not_higher=bool(c1), c2_w3_fail_minus10=bool(c2), c3_reach_within3=bool(c3), fail_sum_104=round(r.fail_W1 + r.fail_W2 + f3, 1), reach52_sum=round(r52.reach_W1 + r52.reach_W2, 1), verdict="基準" if base else ("堅実の候補" if (c1 and c2 and c3) else "候補外")))
    D = pd.DataFrame(rows); D.to_csv("results/q344_ftmo50k_steady_forms.csv", index=False)
    print(D[["acct", "form", "verdict", "reach_W1_104", "fail_W1_104", "weeks_W1_104", "reach_W2_104", "fail_W2_104", "weeks_W2_104", "reach_W3_104", "fail_W3_104", "und_W3_104", "fail_sum_104"]].to_string(index=False))
    print(D[["acct", "form", "reach_W1_52", "fail_W1_52", "reach_W2_52", "fail_W2_52", "reach_W3_52", "fail_W3_52", "c1_fail_not_higher", "c2_w3_fail_minus10", "c3_reach_within3"]].to_string(index=False))
    for ac in NAME.values():
        c = D[(D.acct == ac) & (D.verdict == "堅実の候補")].sort_values(["fail_sum_104", "reach52_sum"], ascending=[True, False]); print(ac, "選び方の結論:", c.iloc[0].form if len(c) else "いまのまま")
    print("セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))

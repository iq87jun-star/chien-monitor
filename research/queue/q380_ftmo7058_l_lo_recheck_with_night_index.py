# -*- coding: utf-8 -*-
"""docs/244 Q380(2026-12-28 登録・ユーザー「登録実行」・セル 3): 7058 の切替の提案(月曜 4.5 倍 + 金は買いの月だけ・Q360)を、夜の指数 1.5 つきの形で確かめ直す。
型 = 基準(いま)/ L 月曜 4.5 倍 / LO 金は買いの月だけ / L+LO 両方(すべて夜の指数 1.5 つき。夜の指数は月曜の倍率と別なので 4.5 倍でも 1.5 のまま)。
模型は Q379 と同じ(②① = Q310 の口座模型 + 夜の指数の項目、③ = Q360 の A + HistData の夜の指数)。判定は Q360 と同じ 3 条件(基準 = 夜の指数つきの「いま」)。
照合のため、夜の指数なしの 4 型(= Q360)も同じコードで計算して並べる。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q380_ftmo7058_l_lo_recheck_with_night_index.py p <52|104> | A | sum <累積セル数>
出力: results/q380_part_*.csv・results/q380_ftmo7058_forms_with_night_index.csv"""
import os, sys, io, contextlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd
_ARGV = list(sys.argv); PART = _ARGV[1]; P379 = os.path.join(HERE, "q379_night_index_off_or_half_7058_fn6201.py")
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); KEY = "531407058"; ACCT = "FTMO 7058"
FORMS = (("基準(いま)", 1.0, False), ("L 月曜 4.5 倍", 0.75, False), ("LO 金は買いの月だけ", 1.0, True), ("L+LO 両方", 0.75, True))
def near(r, v): return all(x is None or abs(float(r[k]) - x) < 0.05 for k, x in zip(K6, v))
if PART == "p":
    H = int(_ARGV[2]); sys.argv = [P379, "head"]; ns = {"__file__": P379, "__name__": "q379_head"}; exec(compile(open(P379, encoding="utf-8").read().split('if PART == "chk":')[0], "q379_head", "exec"), ns)
    M = ns["load310"](H); ns["install_night"](M); evalrow, SC = M["evalrow"], M["SC"]; D0 = M["DIR"].copy(); LOD = np.maximum(D0, 0.0); rows = []
    nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == KEY][0]; assert (mm, skew, tilt, smin, target, pad, swm) == (6.0, True, True, 0.5, 0.10, 0.01, -52.0)
    for night in (1.0, 0.0):
        for f in (1.0, 0.75):
            ML, g = ns["scene_n"](M, key, mm * f, skew, tilt, smin, mode, fi, ns["night_items"](mm * f, night))      # 夜の指数は 1 本 0.3 のまま(月曜の倍率で割って項目に入れる)
            for form, ff, lo in FORMS:
                if ff != f: continue
                M["DIR"][:] = LOD if lo else D0; r = evalrow(ML, g, ns["NOW7"], target, pad, smin, 0.5, swm); M["DIR"][:] = D0
                rows.append(dict(acct=ACCT, night=night, form=form, H=H, **{c: r[c] for c in (*K6, "score")})); print(rows[-1], flush=True)
    D = pd.DataFrame(rows); g_ = lambda n, fm: D[(D.night == n) & (D.form == fm)].iloc[0]
    ref = (100.0, 0.0, 22, 70.1, 4.9, 66) if H == 104 else (83.8, 0.0, None, 43.4, 1.5, None); assert near(g_(1.0, "基準(いま)"), ref), ("照合 (a)", tuple(g_(1.0, "基準(いま)")[c] for c in K6)); print("照合 (a) OK(基準・夜の指数つき = Q379 の N1.5)", flush=True)
    Q = pd.read_csv(f"results/q360_part_p7058_{H}.csv")
    for form, _, _ in FORMS:
        y = Q[Q.form == form].iloc[0]; assert near(g_(0.0, form), tuple(float(y[c]) for c in K6)), ("照合 (b)", form, tuple(g_(0.0, form)[c] for c in K6), tuple(y[c] for c in K6))
    print("照合 (b) OK(夜の指数なしの 4 型 = Q360)", flush=True); D.to_csv(f"results/q380_part_p_{H}.csv", index=False)
elif PART == "A":
    sys.argv = [P379, "A"]; ns = {"__file__": P379, "__name__": "q379_A"}
    with contextlib.redirect_stdout(io.StringIO()): exec(compile(open(P379, encoding="utf-8").read(), "q379_A", "exec"), ns)      # Q379 の ③ の部品(月曜の週次・金・夜の指数の系列・simple)をそのまま使う
    U1, GB, GL, NP_, NA_, simple, WINS, NOW7 = (ns[k] for k in ("U1", "GB", "GL", "NP_", "NA_", "simple", "WINS", "NOW7")); a, b = WINS[0][1:]; rows = []
    for wname, NW in (("主(US500 0.9・JP225 0.3・UK100 0.3)", NP_), ("併記(3 本 × 0.3)", NA_), ("夜の指数なし(Q360)", None)):
        for form, f, lo in FORMS:
            v = (U1 * 6.0 * f + (GL if lo else GB) + (NW if NW is not None else 0.0)).values
            for H in (52, 104): rows.append(dict(acct=ACCT, weights=wname, form=form, H=H, win="W3", **simple(v, a, b, NOW7, H, 0.10, 1.0)))
    D = pd.DataFrame(rows); g3 = lambda wn, fm, h, col: float(D[D.weights.str.startswith(wn) & (D.form == fm) & (D.H == h)][col].iloc[0]); Q = pd.read_csv("results/q360_part_A.csv"); Q = Q[Q.win == "W3"]
    for form, _, _ in FORMS:
        for h in (52, 104):
            y = Q[(Q.form == form) & (Q.H == h)].iloc[0]; assert (g3("夜の指数なし", form, h, "reach"), g3("夜の指数なし", form, h, "fail")) == (float(y.reach), float(y.fail)), ("照合 (b) ③", form, h)
    assert (g3("主", "基準(いま)", 104, "fail"), g3("主", "基準(いま)", 52, "fail")) == (79.3, 54.8); print("照合 OK((a) 基準の ③ = Q379 の 79.3 / 54.8・(b) 夜の指数なしの ③ = Q360)")
    D.to_csv("results/q380_part_A.csv", index=False); pd.set_option("display.width", 250); print(D.to_string(index=False))
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q380_part_p_{h}.csv") for h in (52, 104)], ignore_index=True); A = pd.read_csv("results/q380_part_A.csv"); rows = []
    b = lambda n, fm, h: B[(B.night == n) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda wn, fm, h, col: float(A[A.weights.str.startswith(wn) & (A.form == fm) & (A.H == h)][col].iloc[0])
    for n, wn, tag in ((1.0, "主", "夜の指数つき"), (0.0, "夜の指数なし", "夜の指数なし(Q360 の再計算)")):
        bs = b(n, "基準(いま)", 104); f3b = a3(wn, "基準(いま)", 104, "fail")
        for fm, f, lo in FORMS:
            r = b(n, fm, 104); r52 = b(n, fm, 52); f3 = a3(wn, fm, 104, "fail"); isb = fm.startswith("基準")
            c1 = all(r[f"fail_{w}"] <= bs[f"fail_{w}"] for w in ("W1", "W2")); c2 = f3 <= f3b - 10.0; c3 = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 3.0 for w in ("W1", "W2"))
            rows.append(dict(q="Q380", acct=ACCT, night=tag, form=fm, cells=1 if (n == 1.0 and not isb) else 0, **{f"{k}_104": r[k] for k in K6}, reach_W3_104=a3(wn, fm, 104, "reach"), fail_W3_104=f3, und_W3_104=a3(wn, fm, 104, "und"),
                             **{f"{k}_52": r52[k] for k in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")}, fail_W3_52=a3(wn, fm, 52, "fail"), fail_W3_104_alt=(a3("併記", fm, 104, "fail") if n == 1.0 else np.nan),
                             c1=None if isb else bool(c1), c2=None if isb else bool(c2), c3=None if isb else bool(c3), fail_sum_104=round(r.fail_W1 + r.fail_W2 + f3, 1), reach52_sum=round(r52.reach_W1 + r52.reach_W2, 1), ok=(not isb) and bool(c1 and c2 and c3)))
    Q = pd.DataFrame(rows); picks = {}
    for tag in Q.night.unique():
        c = Q[(Q.night == tag) & Q.ok].sort_values(["fail_sum_104", "reach52_sum"], ascending=[True, False]); picks[tag] = c.iloc[0].form if len(c) else "条件を満たす形なし(いまのまま)"
    Q["pick"] = [picks[t] == f for t, f in zip(Q.night, Q.form)]; Q.to_csv("results/q380_ftmo7058_forms_with_night_index.csv", index=False); pd.set_option("display.width", 330)
    print(Q[["night", "form", "reach_W1_104", "fail_W1_104", "weeks_W1_104", "reach_W2_104", "fail_W2_104", "weeks_W2_104", "reach_W3_104", "fail_W3_104", "und_W3_104", "fail_sum_104", "c1", "c2", "c3", "ok"]].to_string(index=False))
    print(Q[["night", "form", "reach_W1_52", "fail_W1_52", "reach_W2_52", "fail_W2_52", "fail_W3_52", "fail_W3_104_alt", "reach52_sum"]].to_string(index=False)); print("結論:", picks)
    assert picks["夜の指数なし(Q360 の再計算)"] == "L+LO 両方"; N = int(Q.cells.sum()); assert N == 3; print("セル", N, "・累積", cum, "→", cum + N)

# -*- coding: utf-8 -*-
"""docs/244 Q383(I-54・セル 2)・Q384(I-55・セル 1)(2026-12-30 登録): パールの夜の指数を外す / 半分にする形と、月曜 × 0.75(夜の指数は 1.39 のまま)の確かめ直し。
②① = Q310 の口座模型 + Q379 の夜の指数の置き方(ガード 2.4%・E1・水曜ロールなし)。③ = Q348 の簡易の週次 + HistData の夜の指数。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q383_q384_pearl_night_index_and_mon075.py p <52|104> | A | sum <累積セル数>   出力: results/q383_*.csv・q384_*.csv"""
import os, sys, io, contextlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd
_ARGV = list(sys.argv); PART = _ARGV[1]; P379 = os.path.join(HERE, "q379_night_index_off_or_half_7058_fn6201.py"); P347 = os.path.join(HERE, "q347_no_deadline_fn6201_and_fintokei.py")
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); NOW = 4826158 / 5e6 - 1; MM = 5.57; NM = 1.39 / 1.5; G = 0.024
FORMS = (("基準(いま)", 1.0, 1.0), ("夜の指数 半分", 1.0, 0.5), ("夜の指数 外す", 1.0, 0.0), ("L 月曜 × 0.75(夜は 1.39)", 0.75, 1.0), ("参考: L・夜なし", 0.75, 0.0))
if PART == "p":
    H = int(_ARGV[2]); sys.argv = [P379, "head"]; ns = {"__file__": P379, "__name__": "q379_head"}; exec(compile(open(P379, encoding="utf-8").read().split('if PART == "chk":')[0], "q379_head", "exec"), ns)
    M = ns["load310"](H); ns["install_night"](M); nm, key, mm, skew, tilt, smin, mode, fi, s0, target, pad, swm = [s for s in M["SC"] if s[1] == "6071612"][0]; assert (mm, skew, tilt, smin, mode, target, pad) == (MM, True, True, 0.5, "E1", 0.08, 0.01); rows = []
    for form, f, k in FORMS:
        ML, g = ns["scene_n"](M, key, mm * f, skew, tilt, smin, mode, fi, ns["night_items"](mm * f, NM * k)); r = M["evalrow"](ML, G, NOW, target, pad, smin, 0.0, swm); rows.append(dict(form=form, H=H, **{c: r[c] for c in (*K6, "score", "fires_W1", "fires_W2")})); print(rows[-1], flush=True)
        if H == 52 and f == 1.0 and k == 0.0:
            c = M["evalrow"](ML, g, s0, target, pad, smin, 0.0, swm); assert abs(g - 0.028) < 1e-9 and ns["near"](c, (71.0, 0.0, 26, 36.2, 8.2, 23)), (g, c); print("照合 (a) OK(Q310 のパール)", flush=True)
    pd.DataFrame(rows).to_csv(f"results/q383_part_p_{H}.csv", index=False)
elif PART == "A":
    sys.argv = [P379, "A"]; ns = {"__file__": P379, "__name__": "q379_A"}
    with contextlib.redirect_stdout(io.StringIO()): exec(compile(open(P379, encoding="utf-8").read(), "q379_A", "exec"), ns)
    sys.argv = [P347, "head"]; n7 = {"__file__": P347, "__name__": "q347_head"}; exec(compile(open(P347, encoding="utf-8").read().split('if PART == "fnA":')[0], "q347_head", "exec"), n7)
    sys.argv = [P379, "head"]; h = {"__file__": P379, "__name__": "q379_head"}; exec(compile(open(P379, encoding="utf-8").read().split('if PART == "chk":')[0], "q379_head", "exec"), h); items, _, _ = h["load310"](52)["norm_items"]("6071612")
    U = n7["unit_frame"](ns["q331"], {s: w for s, i, w in items if not i}, skew=True).sum(axis=1); NW = ns["NP_"].reindex(U.index).fillna(0.0) * NM; a, b = ns["WINS"][0][1:]; rows = []
    run = lambda f, k, H: n7["simple"]((U * MM * f + NW * k).values, U.index, a, b, NOW, H, target=0.08, pad=0.01, g=G)
    for form, f, k in FORMS:
        for H in (52, 104): rows.append(dict(form=form, H=H, **run(f, k, H)))
    D = pd.DataFrame(rows); t = lambda fm, H: tuple(D[(D.form == fm) & (D.H == H)][["reach", "fail"]].iloc[0]); assert t("夜の指数 外す", 104) == (16.1, 67.2) and t("夜の指数 外す", 52) == (14.1, 28.5) and t("参考: L・夜なし", 104) == (15.7, 49.2) and t("参考: L・夜なし", 52) == (13.1, 23.0), D
    print("照合 (b) OK(Q348 の ③)"); D.to_csv("results/q383_part_A.csv", index=False); print(D.to_string(index=False))
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q383_part_p_{h}.csv") for h in (52, 104)]); A = pd.read_csv("results/q383_part_A.csv"); f_ = lambda X, fm, h: X[(X.form == fm) & (X.H == h)].iloc[0]; b0 = f_(B, FORMS[0][0], 104); a0 = f_(A, FORMS[0][0], 104).fail; rows = []
    for fm, f, k in FORMS:
        r, r5, a, a5 = f_(B, fm, 104), f_(B, fm, 52), f_(A, fm, 104), f_(A, fm, 52); need = 10.0 if fm.startswith("L ") else 2.0; judge = not (fm.startswith("基準") or fm.startswith("参考"))
        c1 = all(r[f"fail_{w}"] <= b0[f"fail_{w}"] for w in ("W1", "W2")); c2 = a.fail <= a0 - need; c3 = all(r[f"reach_{w}"] >= b0[f"reach_{w}"] - 3 for w in ("W1", "W2"))
        rows.append(dict(form=fm, cells=int(judge), **{f"{c}_104": r[c] for c in K6}, reach_W3_104=a.reach, fail_W3_104=a.fail, **{f"{c}_52": r5[c] for c in K6}, fail_W3_52=a5.fail, fires_W1=r.fires_W1, fires_W2=r.fires_W2, c1=bool(c1) if judge else None, c2=bool(c2) if judge else None, c3=bool(c3) if judge else None, ok=bool(judge and c1 and c2 and c3), fail_sum=round(r.fail_W1 + r.fail_W2 + a.fail, 1)))
    Q = pd.DataFrame(rows); Q.to_csv("results/q383_q384_pearl_forms.csv", index=False); pd.set_option("display.width", 300); print(Q.T.to_string()); print("累積", cum, "→", cum + int(Q.cells.sum()))

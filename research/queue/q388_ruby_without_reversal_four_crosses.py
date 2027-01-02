# -*- coding: utf-8 -*-
"""docs/244 Q388(I-59・セル 4・2027-01-02 登録・毎朝の改良検証): ルビーの逆張りを外し、円クロスを 4 本に分ける・× 0.5 まで下げる形。
模型 = Q386(q386_q387_fintokei_all_legs_and_four_crosses.py の前半をそのまま使う)。水曜ロールはあり。基準 = いま(逆張りあり)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q388_ruby_without_reversal_four_crosses.py p <52|104> [2|3] | sum <累積セル数>   出力: results/q388_*.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); _A = list(sys.argv); P = os.path.join(HERE, "q386_q387_fintokei_all_legs_and_four_crosses.py")
sys.argv = [P, "p", "ルビー", _A[2] if _A[1] == "p" else "104", _A[3] if len(_A) > 3 and _A[1] == "p" else "2"]; G = {"__name__": "q386_head", "__file__": P}; exec(compile(open(P, encoding="utf-8").read().split('if PART == "chk":')[0], "q386_head", "exec"), G)
pd, K6, ACC, WF, ROLL_X, HALT, load = (G[k] for k in ("pd", "K6", "ACC", "WF", "ROLL_X", "HALT", "load"))
FORMS = {"基準(いま・逆張りあり)": (1.0, 1.0, False), "照合: LV 2 本 × 0.75・逆張りなし": (0.75, 0.0, False), "D4V 4 本 × 1.0・逆張りなし": (1.0, 0.0, True), "D4LV 4 本 × 0.75・逆張りなし": (0.75, 0.0, True), "HV 2 本 × 0.5・逆張りなし": (0.5, 0.0, False), "D4HV 4 本 × 0.5・逆張りなし": (0.5, 0.0, True)}
if _A[1] == "p":
    H = int(_A[2]); key, now, gd, mm, fi, v4, _ = ACC["ルビー"]; M, _, _ = load(H); _, _, mm0, skew, tilt, smin, mode, fi0, s0, tg, pad, sw = [s for s in M["SC"] if s[1] == key][0]; assert (mm0, fi0) == (mm, fi)
    norm_items, make_fac, mon_levels, MODE, LV = (M[k] for k in ("norm_items", "make_fac", "mon_levels", "MODE", "LV")); R0 = pd.read_csv(f"results/q386_part_{key}_{H}{'' if HALT == 2 else '_halt3'}.csv"); rows = []
    for form, (f, vx, four) in FORMS.items():
        it = [(s, False, w) for s, w in WF.items()] if four else [(s, i, w) for s, i, w in norm_items(key)[0]]; MODE["k"] = mode; ML = mon_levels(it, None, make_fac(it, skew, 0.5 if tilt else None), mm * f, list(range(len(LV)))); MODE["k"] = None
        M["VW"], M["RW"] = v4 * vx, ROLL_X; r = M["evalrow"]({li: ML[li] for li in range(len(LV))}, gd, now, tg, pad, smin, 0.0, sw); M["VW"] = M["RW"] = 0.0
        rows.append(dict(form=form, H=H, cells=0 if form[:2] in ("基準", "照合") else 1, **{k: r[k] for k in (*K6, "fires_W1", "fires_W2")})); print(rows[-1], flush=True)
    for i, nm in ((0, "基準(いま)"), (1, "LV × 0.75・逆張りなし")): b = R0[R0.form == nm].iloc[0]; assert all(abs(rows[i][k] - b[k]) < 0.05 for k in K6), (rows[i], b.to_dict())
    print("照合 OK", H, HALT); pd.DataFrame(rows).to_csv(f"results/q388_part_{H}{'' if HALT == 2 else '_halt3'}.csv", index=False)
else:
    cum = int(_A[2]); A, B = pd.read_csv("results/q388_part_104.csv"), pd.read_csv("results/q388_part_52.csv"); b = A.iloc[0]; rows = []
    for (_, r), (_, r5) in zip(A.iterrows(), B.iterrows()):
        c1 = all(r[f"fail_{w}"] <= b[f"fail_{w}"] for w in ("W1", "W2")); c3 = all(r[f"reach_{w}"] >= b[f"reach_{w}"] - 3 for w in ("W1", "W2")); rows.append(dict(form=r.form, cells=int(r.cells), **{f"{k}_104": r[k] for k in K6}, **{f"{k}_52": r5[k] for k in K6}, fail_sum=round(r.fail_W1 + r.fail_W2, 1), c1=c1, c3=c3, fail2_le50=bool(r.fail_W2 <= 50)))
    Q = pd.DataFrame(rows); Q.to_csv("results/q388_ruby_forms.csv", index=False); pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); print(Q.to_string(index=False)); print("累積", cum, "→", cum + int(Q.cells.sum()))

# -*- coding: utf-8 -*-
"""docs/244 Q343(I-36・セル 1・2026-12-20 登録): FTMO 7058 で SKEW の見送りを外した場合。
②① = Q310 の口座模型(12/18 の残高 50,122.48 から・金の順張り 0.5 と日次ガードあり)で SKEW あり / なし。
③ = Q331 の簡易の週次(月曜の 4 銘柄 × 6.0・52 週・合格 +10%・失格 −9%)。見送った週は損益 0 として置き、同じ開始週を使う。
判定: なしが改善 = 口座模型で ev_ok かつ ③ の失格が あり 以下。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q343_ftmo7058_without_skew_gate.py A | B | sum <累積セル数>"""
import os, sys, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
KEY = "531407058"; NOW = 50122.48 / 5e4 - 1; K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
if PART == "A":
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
    WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
    def wk(skew):
        z = None
        for s, w in WF.items():
            S = q331.shots(s, skew=skew); x = S.r * S.fac * w * 6.0; z = x if z is None else z.add(x, fill_value=0.0)
        return z.sort_index()
    off = wk(False); on = wk(True).reindex(off.index).fillna(0.0); rows = []
    for nm, x in (("SKEW あり(いま)", on), ("SKEW なし", off)):
        for k, a, b in (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31"))):
            starts = x.index[(x.index >= a) & (x.index <= b)]; r = q331.run_ftmo(x, starts, NOW); rows.append(dict(form=nm, win=k, **r, skipped_pct=round(float((on[starts] == 0).mean()) * 100, 1) if nm.startswith("SKEW あり") else 0.0)); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv("results/q343_part_A.csv", index=False)
elif PART == "B":
    M = runpy.run_path(os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"), run_name="q310mod"); scene, evalrow, SC = M["scene"], M["evalrow"], M["SC"]
    nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == KEY][0]; assert skew is True; rows = []
    for form, sk in (("SKEW あり(いま)", True), ("SKEW なし", False)):
        ML, g = scene(key, mm, sk, tilt, smin, mode, fi); r = evalrow(ML, g, NOW, target, pad, smin, 0.5, swm)
        if sk:
            y = pd.read_csv(f"results/q330_part_{KEY}_base.csv").iloc[0]; assert all(abs(r[k] - y[k]) < 0.05 for k in K6), (r, y.to_dict()); print("照合 OK(Q330 の基準行)", tuple(r[k] for k in K6), flush=True)
        rows.append(dict(form=form, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv("results/q343_part_B.csv", index=False)
else:
    cum = int(_ARGV[2]); A = pd.read_csv("results/q343_part_A.csv"); B = pd.read_csv("results/q343_part_B.csv"); M = runpy.run_path(os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"), run_name="q310mod") if False else None
    b = B[B.form.str.startswith("SKEW あり")].iloc[0]; r = B[B.form == "SKEW なし"].iloc[0]
    ev = all(r[f"reach_{w}"] >= b[f"reach_{w}"] - 1.0 and r[f"fail_{w}"] <= b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")) and any(r[f"reach_{w}"] >= b[f"reach_{w}"] + 2.0 or r[f"fail_{w}"] <= b[f"fail_{w}"] - 2.0 for w in ("W1", "W2"))
    worse = any(r[f"reach_{w}"] < b[f"reach_{w}"] - 1.0 or r[f"fail_{w}"] > b[f"fail_{w}"] + 1.0 for w in ("W1", "W2"))
    f3on = float(A[(A.form.str.startswith("SKEW あり")) & (A.win == "W3")].fail.iloc[0]); f3off = float(A[(A.form == "SKEW なし") & (A.win == "W3")].fail.iloc[0])
    verdict = "改善(外す案を提案)" if (ev and f3off <= f3on) else "いまのまま"
    print(B.to_string(index=False)); print(A.to_string(index=False)); print(dict(口座模型_ev_ok=bool(ev), 口座模型_悪化=bool(worse), W3_失格_あり=f3on, W3_失格_なし=f3off, 判定=verdict))
    pd.DataFrame([dict(acct="FTMO 7058", cells=1, ev_ok=bool(ev), worse=bool(worse), fail_W3_on=f3on, fail_W3_off=f3off, verdict=verdict, **{f"on_{k}": b[k] for k in K6}, **{f"off_{k}": r[k] for k in K6})]).to_csv("results/q343_ftmo7058_without_skew_gate.csv", index=False)
    print("セル 1 ・累積", cum, "→", cum + 1)

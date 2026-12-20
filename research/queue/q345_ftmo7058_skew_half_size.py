# -*- coding: utf-8 -*-
"""docs/244 Q345(I-37・セル 1)・Q346(I-38・セル 2)(2026-12-21 登録): FTMO 7058 の SKEW の扱い。
形: あり(いまの全部見送り)/ 半分(SKEW の高い月曜は円クロスの係数 0 → 0.5)/ なし。
②① = Q310 の口座模型(残高 50,122.48・金の順張り 0.5 と日次ガードあり)。52 週(Q345)と 104 週(Q346・Q344 と同じ替え方)。
③ = Q331 の簡易の週次(月曜の 4 銘柄 × 6.0)。見送った週は損益 0 として置き、暦の週で数える(Q343 と同じ)。
判定: 改善 = 口座模型で ev_ok(基準 = あり)かつ ③ の失格が基準以下。Q346 は改善の形のうち 3 期間の失格の合計が小さい方。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q345_ftmo7058_skew_half_size.py A | B <52|104> | sum <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
KEY = "531407058"; NOW = 50122.48 / 5e4 - 1; K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
FORMS = ("SKEW あり(いま)", "半分で建てる", "見送りなし"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; PAIRS = list(WF)
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def flag(paper, n=52):
    v = paper.values; out = np.ones(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= 13: out[i] = v[i - k:i].sum() > 0
    return pd.Series(out, index=paper.index)
if PART == "A":
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
    def frame(skew): return pd.DataFrame({s: (lambda S: S.r * S.fac * WF[s] * 6.0)(q331.shots(s, skew=skew)) for s in PAIRS}).sort_index().fillna(0.0)
    XOFF = frame(False); XTR = frame(True); XON = XTR.reindex(XOFF.index).fillna(0.0)      # XTR = 建てた月曜だけの並び(Q334・Q344 の数え方)/ XON = 暦の週(見送りは 0)
    off = XOFF.sum(axis=1); on = XON.sum(axis=1); half = on + 0.5 * (off - on); rows = []
    def run(nm, wk, H, tag, skp=None):
        for k, a, b in WINS:
            starts = wk.index[(wk.index >= a) & (wk.index <= b)]
            if H > 52: starts = starts[[wk.index.get_loc(s) + H <= len(wk) for s in starts]]
            r = q331.run_ftmo(wk, starts, NOW, n_weeks=H); rows.append(dict(set=tag, form=nm, H=H, win=k, n=r["n"], reach=r["reach"], fail=r["fail"], und=round(100 - r["reach"] - r["fail"], 1)))
    for H in (52, 104):
        for nm, wk in zip(FORMS, (on, half, off)): run(nm, wk, H, "main")
    # 照合と数え直し: Q344 の 7058 の ③ は「建てた月曜だけ」を 52 / 104 本数えていた。暦の週(見送りは 0)で数え直した行を並べる
    FT = pd.DataFrame({s: flag(XTR[s]) for s in PAIRS}); FC = pd.DataFrame({s: flag(XON[s]) for s in PAIRS})
    for H in (52, 104):
        for nm, f, pz in (("基準(いま)", 1.0, False), ("P 休む規則", 1.0, True), ("L 4.5 倍", 0.75, False), ("PL 休む規則 + 4.5 倍", 0.75, True)):
            run(nm, ((XTR * FT).sum(axis=1) if pz else XTR.sum(axis=1)) * f, H, "q344_traded")
            run(nm, ((XON * FC).sum(axis=1) if pz else XON.sum(axis=1)) * f, H, "q344_calendar")
    D = pd.DataFrame(rows); D.to_csv("results/q345_part_A.csv", index=False)
    g = lambda st, fm, h, col: float(D[(D.set == st) & (D.form == fm) & (D.H == h) & (D.win == "W3")][col].iloc[0])
    assert (g("main", FORMS[0], 52, "reach"), g("main", FORMS[0], 52, "fail"), g("main", FORMS[2], 52, "reach"), g("main", FORMS[2], 52, "fail")) == (10.2, 43.9, 10.2, 40.7); print("照合 OK(Q343 の A: ③ 52 週 あり 10.2 / 43.9・なし 10.2 / 40.7)")
    assert (g("q344_traded", "基準(いま)", 52, "reach"), g("q344_traded", "基準(いま)", 52, "fail"), g("q344_traded", "基準(いま)", 104, "reach"), g("q344_traded", "基準(いま)", 104, "fail")) == (12.1, 59.8, 12.1, 83.0); print("照合 OK(Q344 の A: 7058 の基準 ③ 12.1 / 59.8・12.1 / 83.0 = 建てた月曜だけの数え方)")
    print("見送った月曜の割合(③ / ② / ①):", [round(float((XON.sum(axis=1)[(XON.index >= a) & (XON.index <= b)] == 0).mean()) * 100, 1) for k, a, b in WINS])
    print(D.to_string(index=False))
elif PART == "B":
    H = int(_ARGV[2]); p310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); src = open(p310, encoding="utf-8").read()
    assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", f"s + {H}").replace("s + 51", f"s + {H - 1}").replace("return 0, 52", f"return 0, {H}")
    M = {"__name__": "q310mod", "__file__": p310}; sys.argv = [p310]; exec(compile(src, p310, "exec"), M)
    evalrow, SC, norm_items, make_fac, mon_levels, MODE, LV, STARTS = (M[k] for k in ("evalrow", "SC", "norm_items", "make_fac", "mon_levels", "MODE", "LV", "STARTS")); TOP = len(LV) - 1
    print("H", H, "開始週の数", {k: len(v) for k, v in STARTS.items()}, flush=True)
    nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == KEY][0]; assert skew is True
    def scene(form):
        items, cap, g = norm_items(key); items = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; lo = 0.5 if tilt else None
        fon = make_fac(items, True, lo); foff = make_fac(items, False, lo); nsk = 0
        if form == FORMS[0]: fac = fon
        elif form == FORMS[2]: fac = foff
        else:
            fac = {}
            for kk, dmap in foff.items():
                fac[kk] = {}
                for d, v in dmap.items():
                    sk = fon[kk][d] == 0.0 and v != 0.0; nsk += sk; fac[kk][d] = 0.5 * v if sk else v
        levels = list(range(len(LV))) if smin is not None else [TOP]; MODE["k"] = mode; ML = mon_levels(items, None, fac, mm, levels); MODE["k"] = None
        return {li: ML[li if li in ML else TOP] for li in range(len(LV))}, g, nsk
    rows = []
    for form in FORMS:
        ML, g, nsk = scene(form); r = evalrow(ML, g, NOW, target, pad, smin, 0.5, swm); rows.append(dict(form=form, H=H, **{k: r[k] for k in (*K6, "score")}, half_cells=nsk)); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q345_part_B_{H}.csv", index=False)
else:
    cum = int(_ARGV[2]); A = pd.read_csv("results/q345_part_A.csv"); B = pd.concat([pd.read_csv(f"results/q345_part_B_{h}.csv") for h in (52, 104)])
    b = lambda fm, h: B[(B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda fm, h, col, w="W3": float(A[(A.set == "main") & (A.form == fm) & (A.H == h) & (A.win == w)][col].iloc[0])
    for fm, h, v in ((FORMS[0], 52, (81.4, 0.0, 21, 41.3, 1.5, 20)), (FORMS[2], 52, (82.4, 1.4, 19, 67.9, 4.6, 18)), (FORMS[0], 104, (100.0, 0.0, 27, 77.1, 2.1, 67))):
        r = b(fm, h); assert all(abs(r[k] - x) < 0.05 for k, x in zip(K6, v)), (fm, h, tuple(r[k] for k in K6), v)
    print("照合 OK(52 週: Q330 の基準行・Q343 の見送りなし / 104 週: Q344 の 7058 の基準行)"); rows = []
    for h in (52, 104):
        bs = b(FORMS[0], h); f3b = a3(FORMS[0], h, "fail")
        for fm in FORMS:
            r = b(fm, h); f3 = a3(fm, h, "fail"); base = fm == FORMS[0]
            ev = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 1.0 and r[f"fail_{w}"] <= bs[f"fail_{w}"] + 1.0 for w in ("W1", "W2")) and any(r[f"reach_{w}"] >= bs[f"reach_{w}"] + 2.0 or r[f"fail_{w}"] <= bs[f"fail_{w}"] - 2.0 for w in ("W1", "W2"))
            rows.append(dict(H=h, form=fm, **{k: r[k] for k in K6}, reach_W3=a3(fm, h, "reach"), fail_W3=f3, und_W3=a3(fm, h, "und"), ev_ok=None if base else bool(ev), w3_fail_not_higher=None if base else bool(f3 <= f3b),
                             fail_sum=round(r.fail_W1 + r.fail_W2 + f3, 1), reach_sum=round(r.reach_W1 + r.reach_W2, 1), verdict="基準" if base else ("改善" if (ev and f3 <= f3b) else "いまのまま")))
    D = pd.DataFrame(rows); D.to_csv("results/q345_ftmo7058_skew_forms.csv", index=False); print(D.to_string(index=False))
    q345 = D[(D.H == 52) & (D.form == FORMS[1])].iloc[0].verdict; c = D[(D.H == 104) & (D.verdict == "改善")].sort_values(["fail_sum", "reach_sum"], ascending=[True, False])
    print("Q345(52 週・半分):", q345, "/ Q346(104 週)選び方の結論:", c.iloc[0].form if len(c) else "いまのまま")
    print(A[A.set != "main"].pivot_table(index=["form", "H"], columns=["set", "win"], values=["reach", "fail"]).to_string())
    print("セル 3(Q345 1・Q346 2)・累積", cum, "→", cum + 3)

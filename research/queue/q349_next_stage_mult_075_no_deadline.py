# -*- coding: utf-8 -*-
"""docs/244 Q349(I-41・セル 5)・Q350(I-42・診断・セル 0)(2026-12-23 登録): 次の段階の版の月曜の倍率 × 0.75 を期限なしの物差し(104 週)で見る。
型: FTMO 50k(Verification +5%・0397 と 7058 は同じ構成)/ FN 6201(P2 +5%)/ トパーズ・ルビー・パール(P2 +6%)。開始 0。
②① = Q311(Q310 の模型・SKEW あり・金なし)/ Q319(Q315 の ep2・金なし)/ Q308 の「次」の行。52 週と 104 週。③ = 簡易の週次(Q347・348 と同じ作り・開始 0)。
判定(104 週・Q344 と同じ): (i) ②① の失格 ≤ 基準 (ii) ③ の失格が 10 ポイント以上低い (iii) ②① の合格 ≥ 基準 − 3。
Q350: いまの段階(Q344・347・348 の 104 週)× 次の段階(この計算の 104 週)の積。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q349_next_stage_mult_075_no_deadline.py ftmo <52|104> | fn <52|104> | fin | A | sum <累積セル数>"""
import os, sys, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
FORMS = (("基準", 1.0), ("× 0.75", 0.75))
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def load_q331():
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def unit_frame(q331, weights, skew=False):
    off = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s)) for s, w in weights.items()}).sort_index().fillna(0.0)
    if not skew: return off
    on = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s, skew=True)) for s, w in weights.items()}).sort_index(); return on.reindex(off.index).fillna(0.0)
def simple(v, index, a, b, start, H, target, mdd=0.10, pad=0.01, smin=0.5, g=None, K=2):
    idx = [i for i in np.where((index >= a) & (index <= b))[0] if (H <= 52 or i + H <= len(v))]; reach = fail = 0; wk = []
    for i in idx:
        c = start; res = 0; fires = 0
        for j in range(i, min(i + H, len(v))):
            if (j - i) % 4 == 0: fires = 0
            if g is not None and fires >= K: continue
            s = min(max((c + mdd) / mdd, smin), 1.0); x = v[j] * s
            if g is not None and x <= -g: x = -g; fires += 1
            c += x
            if c >= target: res = 1; wk.append(j - i + 1); break
            if c <= -mdd + pad: res = 2; break
        reach += res == 1; fail += res == 2
    n = len(idx); return dict(n=n, reach=round(reach / n * 100, 1), fail=round(fail / n * 100, 1), und=round((n - reach - fail) / n * 100, 1), weeks=int(np.median(wk)) if wk else 0)
def load310(H):
    p310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); src = open(p310, encoding="utf-8").read()
    assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", f"s + {H}").replace("s + 51", f"s + {H - 1}").replace("return 0, 52", f"return 0, {H}")
    M = {"__name__": "q310mod", "__file__": p310}; sys.argv = [p310]; exec(compile(src, p310, "exec"), M); return M
if PART == "ftmo":
    H = int(_ARGV[2]); M = load310(H); scene, evalrow = M["scene"], M["evalrow"]; rows = []
    for form, f in FORMS:
        ML, g = scene("521100397", 6.0 * f, True, True, 0.5, None, 1.0); r = evalrow(ML, g, 0.0, 0.05, 0.01, 0.5, 0.0, -52.0)
        if H == 52 and f == 1.0: assert tuple(r[k] for k in K6) == (92.4, 0.0, 15, 65.3, 0.0, 20), r; print("照合 OK(Q311 の基準)", flush=True)
        rows.append(dict(acct="FTMO 50k", form=form, H=H, mult=6.0 * f, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q349_part_ftmo_{H}.csv", index=False)
elif PART == "fn":
    H = int(_ARGV[2]); M = load310(H); p315 = os.path.join(HERE, "q315_tsmom_btc_added_to_ftmo50k.py"); s5 = open(p315, encoding="utf-8").read(); LOAD = 'M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")'
    assert s5.count(LOAD) == 1 and s5.count("s + 52") == 1 and s5.count("return 0, 52") == 1
    s5 = s5.replace(LOAD, "M = __M310__").replace("s + 52", f"s + {H}").replace("return 0, 52", f"return 0, {H}")
    N = {"__name__": "q315mod", "__file__": p315, "__M310__": M}; sys.argv = [p315]; exec(compile(s5, p315, "exec"), N); evalrow, GOLD, BTC, scene = N["evalrow"], N["GOLD"], N["BTC"], N["scene"]; rows = []
    for form, f in FORMS:
        ML, g = scene("521100397", 6.0 * f, False, True, 0.5, None, 1.0); r = evalrow(ML, g, 0.0, 0.05, 0.01, 0.5, [(GOLD, 0.0, 0.0), (BTC, 0.0, 0.0)])
        if H == 52 and f == 1.0: assert tuple(r[k] for k in K6) == (91.4, 0.0, 11, 71.9, 4.6, 13), r; print("照合 OK(Q319 の基準)", flush=True)
        rows.append(dict(acct="FN 6201", form=form, H=H, mult=6.0 * f, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q349_part_fn_{H}.csv", index=False)
elif PART == "fin":
    M = runpy.run_path(os.path.join(HERE, "q308_fintokei_after_second_warning_with_roll.py"), run_name="q308mod")
    B, norm_items, make_fac, build_full, MODE, roll_week, sim_r, PM, RW, NIGHT = (M[k] for k in ("B", "norm_items", "make_fac", "build_full", "MODE", "roll_week", "sim_r", "PM", "RW", "NIGHT"))
    def runk(T, add, dates, start, target, pad, H):
        r = {}
        for wn, sel in (("W1", np.array([d >= PM for d in dates])), ("W2", np.array([d < PM for d in dates]))):
            cols = np.arange(len(dates))[sel]; rr = [sim_r(T[tag], add, cols, start, target, 0.10, pad, 0.5, K=2, weeks=H) for tag in ("lo", "cl")]
            r[f"reach_{wn}"] = round(min(x[0] for x in rr), 1); r[f"fail_{wn}"] = round(max(x[1] for x in rr), 1); r[f"weeks_{wn}"] = max((x[2] or 0) for x in rr)
        r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
    q331 = load_q331(); ref = pd.read_csv("results/q308_fintokei_after_second_warning_roll.csv"); rows = []; rowsA = []
    for nm, key, stage, mm, start0, target, pad0, mode, night, gcur, fi in B:
        if not stage.startswith("次"): continue
        assert start0 == 0.0; items, _, _ = norm_items(key); itx = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; its = itx + (NIGHT if night else []); fac = make_fac(items, True, 0.5)
        U = unit_frame(q331, {s_: w for s_, i, w in items if not i}, skew=True).sum(axis=1)
        for form, f in FORMS:
            MODE["k"] = mode; T, dates = build_full(its, None, gcur, fac, mm * f); MODE["k"] = None
            add = roll_week(dates, RW, gcur); dd = pd.to_datetime(dates); w1 = np.array([x >= PM for x in dd]); y26 = np.array([x.year == 2026 for x in dd]); add = add * float(add[y26].mean() / add[w1].mean())
            for H in (52, 104):
                r = runk(T, add, dates, 0.0, target, pad0, H)
                if H == 52 and f == 1.0:
                    y = ref[(ref.acct == nm) & (ref.stage == stage) & ref.type.str.startswith("T0")].iloc[0]; assert all(abs(r[k] - y[k]) < 0.05 for k in K6), (nm, r, y.to_dict()); print("照合 OK(Q308 の次・T0)", nm, flush=True)
                rows.append(dict(acct=nm, form=form, H=H, mult=round(mm * f, 3), **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
                for k, a, b in WINS: rowsA.append(dict(acct=nm, form=form, H=H, win=k, **simple(U.values * mm * f, U.index, a, b, 0.0, H, target, pad=pad0, g=gcur)))
    pd.DataFrame(rows).to_csv("results/q349_part_fin.csv", index=False); pd.DataFrame(rowsA).to_csv("results/q349_part_finA.csv", index=False)
elif PART == "A":
    q331 = load_q331(); rows = []
    for acct, skew in (("FTMO 50k", True), ("FN 6201", False)):
        U = unit_frame(q331, WF, skew=skew).sum(axis=1)
        for form, f in FORMS:
            for H in (52, 104):
                for k, a, b in WINS: rows.append(dict(acct=acct, form=form, H=H, win=k, **simple(U.values * 6.0 * f, U.index, a, b, 0.0, H, 0.05)))
    D = pd.DataFrame(rows); D.to_csv("results/q349_part_A.csv", index=False); print(D[D.win == "W3"].to_string(index=False))
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q349_part_{p}.csv") for p in ("ftmo_52", "ftmo_104", "fn_52", "fn_104", "fin")], ignore_index=True); A = pd.concat([pd.read_csv("results/q349_part_A.csv"), pd.read_csv("results/q349_part_finA.csv")], ignore_index=True)
    b = lambda ac, fm, h: B[(B.acct == ac) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda ac, fm, h, col, w="W3": float(A[(A.acct == ac) & (A.form == fm) & (A.H == h) & (A.win == w)][col].iloc[0]); rows = []
    for ac in ("FTMO 50k", "FN 6201", "トパーズ", "ルビー", "パール"):
        bs = b(ac, "基準", 104); f3b = a3(ac, "基準", 104, "fail")
        for fm, _ in FORMS:
            r = b(ac, fm, 104); r52 = b(ac, fm, 52); f3 = a3(ac, fm, 104, "fail"); isb = fm == "基準"
            c1 = all(r[f"fail_{w}"] <= bs[f"fail_{w}"] for w in ("W1", "W2")); c2 = f3 <= f3b - 10.0; c3 = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 3.0 for w in ("W1", "W2"))
            rows.append(dict(acct=ac, form=fm, mult=r.mult, cells=0 if isb else 1, **{f"{k}_104": r[k] for k in K6}, reach_W3_104=a3(ac, fm, 104, "reach"), fail_W3_104=f3, und_W3_104=a3(ac, fm, 104, "und"), **{f"{k}_52": r52[k] for k in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")}, reach_W3_52=a3(ac, fm, 52, "reach"), fail_W3_52=a3(ac, fm, 52, "fail"),
                             c1_fail_not_higher=None if isb else bool(c1), c2_w3_fail_minus10=None if isb else bool(c2), c3_reach_within3=None if isb else bool(c3), verdict="基準" if isb else ("堅実の候補" if (c1 and c2 and c3) else "決めてある倍率のまま")))
    D = pd.DataFrame(rows); D.to_csv("results/q349_next_stage_mult_075.csv", index=False); pd.set_option("display.width", 330); N = int(D.cells.sum()); assert N == 5
    print(D[["acct", "form", "mult", "verdict", "reach_W1_104", "fail_W1_104", "weeks_W1_104", "reach_W2_104", "fail_W2_104", "weeks_W2_104", "reach_W3_104", "fail_W3_104", "und_W3_104"]].to_string(index=False))
    print(D[["acct", "form", "reach_W1_52", "fail_W1_52", "reach_W2_52", "fail_W2_52", "reach_W3_52", "fail_W3_52", "c1_fail_not_higher", "c2_w3_fail_minus10", "c3_reach_within3"]].to_string(index=False))
    # Q350: いまの段階 × 次の段階(104 週)
    S1 = pd.concat([pd.read_csv("results/q344_ftmo50k_steady_forms.csv"), pd.read_csv("results/q347_q348_no_deadline_forms.csv")], ignore_index=True)
    MAP = (("FTMO 0397", "FTMO 0397", "基準(いま)", "L 4.5 倍", "FTMO 50k"), ("FTMO 7058", "FTMO 7058", "基準(いま)", "L 4.5 倍", "FTMO 50k"), ("FN 6201", "FN 6201", "基準(いま)", "L 4.5 倍", "FN 6201"), ("トパーズ", "トパーズ", "基準(いま)", "L × 0.75", "トパーズ"), ("ルビー", "ルビー", "基準(いま)", "L × 0.75", "ルビー"), ("パール", "パール", "基準(いま)", "L × 0.75", "パール"))
    out = []
    for nm, a1, f1b, f1l, a2 in MAP:
        for tag, f1, f2 in (("いまの倍率", f1b, "基準"), ("両方 × 0.75", f1l, "× 0.75")):
            s1 = S1[(S1.acct == a1) & (S1.form == f1)].iloc[0]; s2 = D[(D.acct == a2) & (D.form == f2)].iloc[0]
            out.append(dict(acct=nm, form=tag, **{f"s1_reach_{w}": s1[f"reach_{w}_104"] for w in ("W1", "W2", "W3")}, **{f"s2_reach_{w}": s2[f"reach_{w}_104"] for w in ("W1", "W2", "W3")},
                            **{f"both_{w}": round(s1[f"reach_{w}_104"] * s2[f"reach_{w}_104"] / 100, 1) for w in ("W1", "W2", "W3")}, weeks_W1=int(s1.weeks_W1_104 + s2.weeks_W1_104), weeks_W2=int(s1.weeks_W2_104 + s2.weeks_W2_104)))
    E = pd.DataFrame(out); E.to_csv("results/q350_reach_funded_two_stage.csv", index=False); print(E.to_string(index=False)); print("セル", N, "・累積", cum, "→", cum + N)

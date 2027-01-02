# -*- coding: utf-8 -*-
"""docs/244 Q347(I-39・セル 3)・Q348(I-40・セル 3)(2026-12-22 登録): 期限なしの物差し(104 週)を FN 6201 と Fintokei の 3 口座に広げる。
Q347 FN 6201: 基準 / P 休む規則 / L 月曜 4.5 倍 / PL 両方。②① = Q325 の FN 6201 の模型(Q318 = Q315 の ep2)を 52 / 104 週、③ = Q338 の簡易の週次。
Q348 Fintokei 3 口座: 基準 / L 月曜 × 0.75。②① = Q325 の Fintokei の模型(Q308・週の無作為抽出)を 52 / 104 週、③ = ガードの頭打ちと月内 2 回の休みを入れた簡易の週次。
判定(104 週・Q344 と同じ): (i) ②① の失格 ≤ 基準 (ii) ③ の失格が 10 ポイント以上低い (iii) ②① の合格 ≥ 基準 − 3。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q347_no_deadline_fn6201_and_fintokei.py fn <52|104> | fnA | fin | sum <累積セル数>"""
import os, sys, runpy
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; PAIRS = list(WF)
FORMS = (("基準(いま)", 1.0, False), ("P 休む規則", 1.0, True), ("L 4.5 倍", 0.75, False), ("PL 休む規則 + 4.5 倍", 0.75, True))
FN_NOW = 98411.66 / 1e5 - 1; FN_Q325 = 98440.53 / 1e5 - 1; FN_Q338 = 98425.53 / 1e5 - 1
FIN_NOW = {"トパーズ": 33801952 / 35e6 - 1, "ルビー": 9545035 / 1e7 - 1, "パール": 4826158 / 5e6 - 1}; FIN_Q325 = {"トパーズ": 33808056 / 35e6 - 1, "ルビー": 9545060 / 1e7 - 1, "パール": 4831009 / 5e6 - 1}
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def flag(paper, n=52):
    v = paper.values; out = np.ones(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= 13: out[i] = v[i - k:i].sum() > 0
    return pd.Series(out, index=paper.index)
def load_q331():
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def unit_frame(q331, weights, skew=False):
    """銘柄ごとの週次(倍率 1 あたり・200 日線の係数つき)。skew=True は見送った週を 0 として暦の週に並べる。"""
    off = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s)) for s, w in weights.items()}).sort_index().fillna(0.0)
    if not skew: return off
    on = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s, skew=True)) for s, w in weights.items()}).sort_index(); return on.reindex(off.index).fillna(0.0)
def simple(v, index, a, b, start, H, target=0.08, mdd=0.10, pad=0.01, smin=0.5, g=None, K=2):
    """開始週から順に H 週。損失枠の縮小つき。g を与えると週の損失を −g で頭打ちにし、4 週の区切りで K 回頭打ちになったら残りを休む。"""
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
if PART == "fnA":
    q331 = load_q331(); U = unit_frame(q331, WF); F = pd.DataFrame({s: flag(U[s] * 6.0) for s in PAIRS}); rows = []
    for form, f, pz in FORMS:
        v = ((U * F).sum(axis=1) if pz else U.sum(axis=1)).values * 6.0 * f
        for H in (52, 104):
            for k, a, b in WINS: rows.append(dict(acct="FN 6201", form=form, H=H, win=k, **simple(v, U.index, a, b, FN_NOW, H)))
    c = simple(U.sum(axis=1).values * 6.0, U.index, WINS[0][1], WINS[0][2], FN_Q338, 52); assert (c["reach"], c["fail"]) == (13.1, 31.1), c; print("照合 OK(Q338 の 6.0 倍の ③: 13.1 / 31.1)")
    D = pd.DataFrame(rows); D.to_csv("results/q347_part_fnA.csv", index=False); print(D.to_string(index=False))
elif PART == "fn":
    H = int(_ARGV[2]); q331 = load_q331(); U = unit_frame(q331, WF); F = pd.DataFrame({s: flag(U[s] * 6.0) for s in PAIRS}); OFF = {s: {pd.Timestamp(d) for d, on in F[s].items() if not on} for s in PAIRS}
    p310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); src = open(p310, encoding="utf-8").read()
    assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", f"s + {H}").replace("s + 51", f"s + {H - 1}").replace("return 0, 52", f"return 0, {H}")
    M = {"__name__": "q310mod", "__file__": p310}; sys.argv = [p310]; exec(compile(src, p310, "exec"), M)
    p315 = os.path.join(HERE, "q315_tsmom_btc_added_to_ftmo50k.py"); s5 = open(p315, encoding="utf-8").read(); LOAD = 'M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")'
    assert s5.count(LOAD) == 1 and s5.count("s + 52") == 1 and s5.count("return 0, 52") == 1
    s5 = s5.replace(LOAD, "M = __M310__").replace("s + 52", f"s + {H}").replace("return 0, 52", f"return 0, {H}")
    N = {"__name__": "q315mod", "__file__": p315, "__M310__": M}; sys.argv = [p315]; exec(compile(s5, p315, "exec"), N)
    evalrow, GOLD, BTC = N["evalrow"], N["GOLD"], N["BTC"]; norm_items, make_fac, mon_levels, MODE, LV, STARTS = (M[k] for k in ("norm_items", "make_fac", "mon_levels", "MODE", "LV", "STARTS")); TOP = len(LV) - 1
    print("FN 6201 H", H, "開始週の数", {k: len(v) for k, v in STARTS.items()}, flush=True)
    def scene(mult, pause):
        items, cap, g = norm_items("521100397"); fac = make_fac(items, False, 0.5)
        if pause:
            for (s, ix), dmap in fac.items():
                if ix or s not in OFF: continue
                for d in list(dmap):
                    if pd.Timestamp(d) in OFF[s]: dmap[d] = 0.0
        MODE["k"] = None; ML = mon_levels(items, None, fac, mult, list(range(len(LV)))); return {li: ML[li if li in ML else TOP] for li in range(len(LV))}, g
    legs = [(GOLD, 0.5, 0.0), (BTC, 0.0, 0.0)]; rows = []
    for form, f, pz in FORMS:
        ML, g = scene(6.0 * f, pz)
        if H == 52 and not pz:
            c = evalrow(ML, g, FN_Q325, 0.08, 0.01, 0.5, legs); y = pd.read_csv("results/q325_part_fn.csv"); y = y[abs(y.f - f) < 1e-9].iloc[0]
            assert all(abs(c[k] - y[k]) < 0.05 for k in K6), (form, c, y.to_dict()); print("照合 OK(Q325)", form, tuple(c[k] for k in K6), flush=True)
        r = evalrow(ML, g, FN_NOW, 0.08, 0.01, 0.5, legs); rows.append(dict(acct="FN 6201", form=form, H=H, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q347_part_fn_{H}.csv", index=False)
elif PART == "fin":
    M = runpy.run_path(os.path.join(HERE, "q308_fintokei_after_second_warning_with_roll.py"), run_name="q308mod")
    B, norm_items, make_fac, build_full, MODE, roll_week, sim_r, PM, RW, NIGHT = (M[k] for k in ("B", "norm_items", "make_fac", "build_full", "MODE", "roll_week", "sim_r", "PM", "RW", "NIGHT"))
    def runk(T, add, dates, start, target, pad, H):
        r = {}
        for wn, sel in (("W1", np.array([d >= PM for d in dates])), ("W2", np.array([d < PM for d in dates]))):
            cols = np.arange(len(dates))[sel]; rr = [sim_r(T[tag], add, cols, start, target, 0.10, pad, 0.5, K=2, weeks=H) for tag in ("lo", "cl")]
            r[f"reach_{wn}"] = round(min(x[0] for x in rr), 1); r[f"fail_{wn}"] = round(max(x[1] for x in rr), 1); r[f"weeks_{wn}"] = max((x[2] or 0) for x in rr)
        r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
    q331 = load_q331(); ref = pd.read_csv("results/q325_part_fin.csv"); rows = []; rowsA = []
    for nm, key, stage, mm, start0, target, pad0, mode, night, gcur, fi in B:
        if stage != "いま": continue
        items, _, _ = norm_items(key); itx = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; its = itx + (NIGHT if night else []); fac = make_fac(items, True, 0.5)
        U = unit_frame(q331, {s_: w for s_, i, w in items if not i}, skew=True).sum(axis=1)
        for form, f in (("基準(いま)", 1.0), ("L × 0.75", 0.75)):
            MODE["k"] = mode; T, dates = build_full(its, None, gcur, fac, mm * f); MODE["k"] = None
            add = roll_week(dates, RW, gcur); dd = pd.to_datetime(dates); w1 = np.array([x >= PM for x in dd]); y26 = np.array([x.year == 2026 for x in dd]); add = add * float(add[y26].mean() / add[w1].mean())
            c = runk(T, add, dates, FIN_Q325[nm], target, pad0, 52); y = ref[(ref.acct == nm) & (abs(ref.f - f) < 1e-9)].iloc[0]
            assert all(abs(c[k] - y[k]) < 0.05 for k in K6), (nm, form, c, y.to_dict()); print("照合 OK(Q325)", nm, form, tuple(c[k] for k in K6), flush=True)
            for H in (52, 104):
                r = runk(T, add, dates, FIN_NOW[nm], target, pad0, H); rows.append(dict(acct=nm, form=form, H=H, mult=round(mm * f, 3), **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
                for k, a, b in WINS: rowsA.append(dict(acct=nm, form=form, H=H, win=k, **simple(U.values * mm * f, U.index, a, b, FIN_NOW[nm], H, target=target, pad=pad0, g=gcur)))
    pd.DataFrame(rows).to_csv("results/q348_part_fin.csv", index=False); A = pd.DataFrame(rowsA); A.to_csv("results/q348_part_finA.csv", index=False); print(A.to_string(index=False))
else:
    cum = int(_ARGV[2]); out = []
    def judge(B, A, base, forms, label):
        b = lambda ac, fm, h: B[(B.acct == ac) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda ac, fm, h, col: float(A[(A.acct == ac) & (A.form == fm) & (A.H == h) & (A.win == "W3")][col].iloc[0]); rows = []
        for ac in B.acct.unique():
            bs = b(ac, base, 104); f3b = a3(ac, base, 104, "fail")
            for fm in forms:
                r = b(ac, fm, 104); r52 = b(ac, fm, 52); f3 = a3(ac, fm, 104, "fail"); isb = fm == base
                c1 = all(r[f"fail_{w}"] <= bs[f"fail_{w}"] for w in ("W1", "W2")); c2 = f3 <= f3b - 10.0; c3 = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 3.0 for w in ("W1", "W2"))
                rows.append(dict(q=label, acct=ac, form=fm, cells=0 if isb else 1, **{f"{k}_104": r[k] for k in K6}, reach_W3_104=a3(ac, fm, 104, "reach"), fail_W3_104=f3, und_W3_104=a3(ac, fm, 104, "und"), **{f"{k}_52": r52[k] for k in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")},
                                 reach_W3_52=a3(ac, fm, 52, "reach"), fail_W3_52=a3(ac, fm, 52, "fail"), c1_fail_not_higher=None if isb else bool(c1), c2_w3_fail_minus10=None if isb else bool(c2), c3_reach_within3=None if isb else bool(c3),
                                 fail_sum_104=round(r.fail_W1 + r.fail_W2 + f3, 1), reach52_sum=round(r52.reach_W1 + r52.reach_W2, 1), verdict="基準" if isb else ("堅実の候補" if (c1 and c2 and c3) else "候補外")))
        return rows
    Bf = pd.concat([pd.read_csv(f"results/q347_part_fn_{h}.csv") for h in (52, 104)]); Af = pd.read_csv("results/q347_part_fnA.csv"); out += judge(Bf, Af, "基準(いま)", [f[0] for f in FORMS], "Q347")
    Bn = pd.read_csv("results/q348_part_fin.csv"); An = pd.read_csv("results/q348_part_finA.csv"); out += judge(Bn, An, "基準(いま)", ["基準(いま)", "L × 0.75"], "Q348")
    D = pd.DataFrame(out); D.to_csv("results/q347_q348_no_deadline_forms.csv", index=False); pd.set_option("display.width", 320)
    print(D[["q", "acct", "form", "verdict", "reach_W1_104", "fail_W1_104", "weeks_W1_104", "reach_W2_104", "fail_W2_104", "weeks_W2_104", "reach_W3_104", "fail_W3_104", "und_W3_104", "fail_sum_104"]].to_string(index=False))
    print(D[["acct", "form", "reach_W1_52", "fail_W1_52", "reach_W2_52", "fail_W2_52", "reach_W3_52", "fail_W3_52", "c1_fail_not_higher", "c2_w3_fail_minus10", "c3_reach_within3"]].to_string(index=False))
    c = D[(D.q == "Q347") & (D.verdict == "堅実の候補")].sort_values(["fail_sum_104", "reach52_sum"], ascending=[True, False]); print("Q347 FN 6201 選び方の結論:", c.iloc[0].form if len(c) else "いまのまま")
    for ac in Bn.acct.unique(): print("Q348", ac, "結論:", "× 0.75 が堅実の候補" if (D[(D.q == "Q348") & (D.acct == ac) & (D.form == "L × 0.75")].verdict.iloc[0] == "堅実の候補") else "いまのまま")
    N = int(D.cells.sum()); assert N == 6; print("セル", N, "・累積", cum, "→", cum + N)

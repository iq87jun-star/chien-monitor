# -*- coding: utf-8 -*-
"""docs/244 Q330(2026-12-16 登録・ユーザー「登録」「実行」・セル 12): FTMO 50k の 2 口座(0397・7058)の月曜の円クロスを
(a) 銘柄ごとの月次(診断)・(b) AUDJPY を外す形(B1 そのまま / B2 合計を保つ)・(c) GBPJPY だけ × F 1/2/3/4 で、いまの 4 銘柄と比べる。
模型 = Q325 の FTMO の部(Q310 の口座模型・12/16 の残高から)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q330_ftmo50k_symbols_audjpy_gbpjpy.py <口座キー> <part>
  part = base / b / c1 / c2 / c3 / c4 / a   出力: results/q330_part_<口座キー>_<part>.csv
  まとめ: ... sum <累積セル数>   出力: results/q330_ftmo50k_symbols.csv・results/q330_ftmo50k_symbol_monthly.csv"""
import os, sys, runpy
_ARGV = list(sys.argv); HERE = os.path.dirname(os.path.abspath(__file__)); sys.argv = sys.argv[:1]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
NOW = {"521100397": 51964.29 / 5e4 - 1, "531407058": 50122.48 / 5e4 - 1}; NAME = {"521100397": "FTMO 0397", "531407058": "FTMO 7058"}
if _ARGV[1] == "sum":
    import pandas as pd, glob
    cum = int(_ARGV[2]); rows = []
    for key in NOW:
        b = pd.read_csv(f"results/q330_part_{key}_base.csv").iloc[0].to_dict(); rows.append(b)
        for part in ("b", "c1", "c2", "c3", "c4"): rows.extend(pd.read_csv(f"results/q330_part_{key}_{part}.csv").to_dict("records"))
    D = pd.DataFrame(rows); D.to_csv("results/q330_ftmo50k_symbols.csv", index=False)
    print(D[["acct", "form", "cells", "verdict", *K6, "score"]].to_string(index=False))
    for key in NOW:
        S = D[(D.acct == NAME[key]) & D.form.str.startswith("C")]; bb = D[(D.acct == NAME[key]) & (D.form == "基準")].iloc[0]
        ok = S[(S.fail_W1 <= bb.fail_W1 + 1.0) & (S.fail_W2 <= bb.fail_W2 + 1.0)]
        print(NAME[key], "GBPJPY だけで出せる倍率:", (ok.F.max() if len(ok) else "なし"))
        imp = D[(D.acct == NAME[key]) & (D.verdict == "改善")]
        print(NAME[key], "選び方の結論:", (imp.sort_values("score").iloc[-1].form if len(imp) else "いまの形のまま"))
    print("セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))
    A = pd.concat([pd.read_csv(f) for f in sorted(glob.glob("results/q330_part_*_a.csv"))]); A.to_csv("results/q330_ftmo50k_symbol_monthly.csv", index=False)
    sys.exit(0)
KEY, PART = _ARGV[1], _ARGV[2]
M = runpy.run_path(os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"), run_name="q310mod")
pd, np = M["pd"], M["np"]; evalrow, ev_ok, worse, SC, norm_items, make_fac, mon_levels, MODE, LV, PM = (M[k] for k in ("evalrow", "ev_ok", "worse", "SC", "norm_items", "make_fac", "mon_levels", "MODE", "LV", "PM"))
TOP = len(LV) - 1
sc = [s for s in SC if s[1] == KEY][0]; nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = sc
def scene2(tf):
    items, cap, g = norm_items(key); items = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; items = tf(items)
    fac = make_fac(items, skew, 0.5 if tilt else None); levels = list(range(len(LV))) if smin is not None else [TOP]
    MODE["k"] = mode; ML = mon_levels(items, None, fac, mm, levels); MODE["k"] = None; return {li: ML[li if li in ML else TOP] for li in range(len(LV))}, g
ident = lambda it: it
def drop_aud(it): return [x for x in it if x[0] != "AUDJPY"]
def drop_aud_keep(it):
    r = drop_aud(it); s0 = sum(w for s, i, w in it if not i); s1 = sum(w for s, i, w in r if not i); return [(s, i, (w * s0 / s1 if not i else w)) for s, i, w in r]
def gbp(F): return lambda it: [(s, i, w * F) for s, i, w in it if s == "GBPJPY"]
items0, _, _ = norm_items(key); print(nm, "月曜の銘柄と重み:", [(s, i, round(w, 4)) for s, i, w in items0], flush=True)
base = None
def run_base():
    ML, g = scene2(ident); return evalrow(ML, g, NOW[key], target, pad, smin, 0.5, swm)
def row(form, F, cells, r, b):
    return dict(acct=nm, form=form, F=F, start_pct=round(NOW[key] * 100, 2), cells=cells, verdict=("基準(いま)" if b is None else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし"))), **{k: r[k] for k in (*K6, "score")})
if PART == "base":
    r = run_base(); ref = pd.read_csv("results/q325_part_ftmo.csv"); y = ref[(ref.acct == nm) & (ref.f == 1.0)].iloc[0]
    assert all(abs(r[k] - y[k]) < 0.05 for k in K6), (r, y.to_dict()); print("照合 OK", nm, tuple(r[k] for k in K6), flush=True)
    pd.DataFrame([row("基準", 1.0, 0, r, None)]).to_csv(f"results/q330_part_{key}_base.csv", index=False)
elif PART == "a":
    out = []
    for s, i, w in items0:
        if i: continue
        ML, g = scene2(lambda it, s=s: [x for x in it if x[0] == s]); P = ML[TOP]["P"]
        S = pd.Series({pd.Timestamp(p["d"]): float(p["fin"]) for p in P}).sort_index(); Mo = S.groupby(S.index.to_period("M")).sum() * 100
        for per, v in Mo.items(): out.append(dict(acct=nm, symbol=s, month=str(per), pct=round(v, 3)))
        pm = pd.Period(pd.Timestamp(PM), "M")
        for wn, sel in (("2021-08 以降", Mo.index >= pm), ("それ以前", Mo.index < pm)):
            x = Mo[sel]; print(f"{nm} {s} {wn}: 月数 {len(x)}・月の平均 {x.mean():+.3f}%・勝ち月 {(x > 0).mean()*100:.0f}%・最悪月 {x.min():+.2f}%・最良月 {x.max():+.2f}%", flush=True)
    pd.DataFrame(out).to_csv(f"results/q330_part_{key}_a.csv", index=False)
else:
    b = pd.read_csv(f"results/q330_part_{key}_base.csv").iloc[0].to_dict(); rows = []
    if PART == "b":
        for form, tf in (("B1 AUDJPY 外し・そのまま", drop_aud), ("B2 AUDJPY 外し・合計を保つ", drop_aud_keep)):
            ML, g = scene2(tf); r = evalrow(ML, g, NOW[key], target, pad, smin, 0.5, swm); rows.append(row(form, 1.0, 1, r, b)); print(rows[-1], flush=True)
    else:
        F = float(PART[1:]); ML, g = scene2(gbp(F)); r = evalrow(ML, g, NOW[key], target, pad, smin, 0.5, swm); rows.append(row(f"C GBPJPY だけ ×{F:g}", F, 1, r, b)); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q330_part_{key}_{PART}.csv", index=False)

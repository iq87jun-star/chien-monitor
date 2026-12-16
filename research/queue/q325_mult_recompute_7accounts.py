# -*- coding: utf-8 -*-
"""docs/244 Q325(2026-12-16 登録・ユーザー「登録」「実行」・セル 14): 動かしている 7 口座の月曜の円クロスの倍率を ×0.75 / ×1.0 / ×1.25 で、12/16 の残高から計算し直す。
口座ごとの模型はこれまでと同じ: FTMO 50k = Q310・FN 6201 = Q318(Q315 の ep2)・Fintokei 3 = Q308・Instant = Q246b / Q234。ほかの足の大きさは固定。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q325_mult_recompute_7accounts.py <part>   part = ftmo / fn / fin / inst / sum <累積セル数>
出力: results/q325_part_<part>.csv、sum で results/q325_mult_recompute_7accounts.csv"""
import os, sys, runpy
_ARGV = list(sys.argv); HERE = os.path.dirname(os.path.abspath(__file__)); PART = _ARGV[1]; sys.argv = sys.argv[:1]
FS = (0.75, 1.0, 1.25); K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
def verdict_ev(ev_ok, worse, b, r): return "改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")
if PART == "ftmo":
    M = runpy.run_path(os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"), run_name="q310mod"); pd = M["pd"]; scene, evalrow, ev_ok, worse, SC = (M[k] for k in ("scene", "evalrow", "ev_ok", "worse", "SC"))
    ref = pd.read_csv("results/q310_tsmom_gold_eval.csv"); NOW = {"521100397": 51964.29 / 5e4 - 1, "531407058": 50122.48 / 5e4 - 1}; rows = []
    for nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm in SC[:2]:
        res = {}
        for f in FS:
            ML, g = scene(key, mm * f, skew, tilt, smin, mode, fi)
            if f == 1.0:
                c = evalrow(ML, g, start0, target, pad, smin, 0.5, swm); y = ref[(ref.acct == nm) & (abs(ref["size"] - 0.5) < 1e-9)].iloc[0]
                assert all(abs(c[k] - y[k]) < 0.05 for k in K6), (nm, c, y.to_dict()); print("照合 OK", nm, tuple(c[k] for k in K6), flush=True)
            res[f] = evalrow(ML, g, NOW[key], target, pad, smin, 0.5, swm)
        for f in FS: rows.append(dict(acct=nm, mult=round(mm * f, 3), f=f, start_pct=round(NOW[key] * 100, 2), cells=0 if f == 1.0 else 1, verdict="基準(いま)" if f == 1.0 else verdict_ev(ev_ok, worse, res[1.0], res[f]), **{k: res[f][k] for k in (*K6, "score")}))
        print("done", nm, flush=True)
    pd.DataFrame(rows).to_csv("results/q325_part_ftmo.csv", index=False)
elif PART == "fn":
    M = runpy.run_path(os.path.join(HERE, "q315_tsmom_btc_added_to_ftmo50k.py"), run_name="q315mod"); pd = M["pd"]; evalrow, GOLD, BTC, ev_ok, worse, scene = (M[k] for k in ("evalrow", "GOLD", "BTC", "ev_ok", "worse", "scene"))
    ref = pd.read_csv("results/q318_tsmom_gold_fn6201.csv"); y = ref[(abs(ref.gold - 0.5) < 1e-9) & (ref.swap == 0.0)].iloc[0]; NOW = 98440.53 / 1e5 - 1; res = {}; rows = []
    for f in FS:
        ML, g = scene("521100397", 6.0 * f, False, True, 0.5, None, 1.0); legs = [(GOLD, 0.5, 0.0), (BTC, 0.0, 0.0)]
        if f == 1.0:
            c = evalrow(ML, g, 100556 / 1e5 - 1, 0.08, 0.01, 0.5, legs); assert all(abs(c[k] - y[k]) < 0.05 for k in K6), (c, y.to_dict()); print("照合 OK FN 6201", tuple(c[k] for k in K6), flush=True)
        res[f] = evalrow(ML, g, NOW, 0.08, 0.01, 0.5, legs)
    for f in FS: rows.append(dict(acct="FN 6201", mult=round(6.0 * f, 3), f=f, start_pct=round(NOW * 100, 2), cells=0 if f == 1.0 else 1, verdict="基準(いま)" if f == 1.0 else verdict_ev(ev_ok, worse, res[1.0], res[f]), **{k: res[f][k] for k in (*K6, "score")}))
    pd.DataFrame(rows).to_csv("results/q325_part_fn.csv", index=False); print("done FN 6201", flush=True)
elif PART == "fin":
    M = runpy.run_path(os.path.join(HERE, "q308_fintokei_after_second_warning_with_roll.py"), run_name="q308mod"); pd, np = M["pd"], M["np"]
    B, norm_items, make_fac, build_full, MODE, roll_week, runk, ev_ok, worse, NIGHT, PM, RW = (M[k] for k in ("B", "norm_items", "make_fac", "build_full", "MODE", "roll_week", "runk", "ev_ok", "worse", "NIGHT", "PM", "RW"))
    ref = pd.read_csv("results/q308_fintokei_after_second_warning_roll.csv"); NOW = {"トパーズ": 33808056 / 35e6 - 1, "ルビー": 9545060 / 1e7 - 1, "パール": 4831009 / 5e6 - 1}; rows = []
    for nm, key, stage, mm, start0, target, pad0, mode, night, gcur, fi in B:
        if stage != "いま": continue
        items, _, _ = norm_items(key); itx = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; its = itx + (NIGHT if night else []); fac = make_fac(items, True, 0.5); res = {}
        for f in FS:
            MODE["k"] = mode; T, dates = build_full(its, None, gcur, fac, mm * f); MODE["k"] = None
            add = roll_week(dates, RW, gcur); dd = pd.to_datetime(dates); w1 = np.array([x >= PM for x in dd]); y26 = np.array([x.year == 2026 for x in dd]); add = add * float(add[y26].mean() / add[w1].mean())
            if f == 1.0:
                c = runk(T, add, dates, start0, target, pad0); y = ref[(ref.acct == nm) & (ref.stage == "いま") & ref.type.str.startswith("T0")].iloc[0]
                assert all(abs(c[k] - y[k]) < 0.05 for k in K6), (nm, c, y.to_dict()); print("照合 OK", nm, tuple(c[k] for k in K6), flush=True)
            res[f] = runk(T, add, dates, NOW[nm], target, pad0)
        for f in FS: rows.append(dict(acct=nm, mult=round(mm * f, 3), f=f, start_pct=round(NOW[nm] * 100, 2), cells=0 if f == 1.0 else 1, verdict="基準(いま)" if f == 1.0 else verdict_ev(ev_ok, worse, res[1.0], res[f]), **{k: res[f][k] for k in (*K6, "score")}))
        print("done", nm, flush=True)
    pd.DataFrame(rows).to_csv("results/q325_part_fin.csv", index=False)
elif PART == "inst":
    _src = open(os.path.join(HERE, "q234_apply_all_summary.py"), encoding="utf-8").read().split("\nV = [(")[0]; n4 = {"__name__": "q234_head", "__file__": os.path.join(HERE, "q234_apply_all_summary.py")}; exec(compile(_src, "q234_head", "exec"), n4)
    np, pd = n4["np"], n4["pd"]; fxs, ixs, tot, MM, cap, g, SWAP, fac_state, sim, build, paths_fac, EXIT, P0, P1, PM, NP = (n4[k] for k in ("fxs", "ixs", "tot", "MM", "cap", "g", "SWAP", "fac_state", "sim", "build", "paths_fac", "EXIT", "P0", "P1", "PM", "NP"))
    ref = pd.read_csv("results/q246_index_ratio_instant.csv").iloc[0]; rows = []; res = {}
    for f in FS:
        it = [(s, False, w / tot * MM * f) for s, w in fxs] + [(SWAP[s], True, w / tot * MM) for s, w in ixs]; fac = {(s, False): fac_state(s, False, 0.5) for s, w in fxs}; fac.update({(s, True): fac_state(s, True, 0.5) for s, i, w in it if i})
        EXIT["fx"] = "E1"; EXIT["idx"] = True; T, dates = build(lambda lv: paths_fac([(sy, ix, w * lv) for sy, ix, w in it], cap, fac, P0, P1), g, None); EXIT["fx"] = EXIT["idx"] = False; dates = pd.DatetimeIndex(dates); call = np.arange(len(dates)); c2 = call[dates < PM]
        r = {}
        for tag in ("lo", "cl"):
            m = sim(T[tag], call, 0.5, 520, NP); m2 = sim(T[tag], c2, 0.5, 260, 10000); r.update({f"s1_{tag}": m[52][0], f"s5_{tag}": m[260][0], f"s10_{tag}": m[520][0], f"p5_{tag}": m[260][1], f"p10_{tag}": m[520][1], f"w2s5_{tag}": m2[260][0]})
        x = {c: round(min(r[f"{c}_lo"], r[f"{c}_cl"]), 1) for c in ("s1", "s5", "s10", "p5", "p10", "w2s5")}; res[f] = x
        if f == 1.0: assert all(abs(x[c] - ref[c]) < 0.05 for c in ("s1", "s5", "s10", "w2s5", "p5", "p10")), (x, ref.to_dict()); print("照合 OK Instant", x, flush=True)
        print("done Instant", f, flush=True)
    b = res[1.0]
    for f in FS:
        v = res[f]; ok = (v["s10"] >= b["s10"] + 3.0 and v["p10"] >= b["p10"]) or (v["p10"] >= b["p10"] + 3.0 and v["s10"] >= b["s10"] - 1.0 and v["w2s5"] >= b["w2s5"] - 1.0)
        rows.append(dict(acct="Instant", mult_f=f, cells=0 if f == 1.0 else 1, verdict="基準(いま)" if f == 1.0 else ("変更候補" if ok else "現行どおり"), **v))
    pd.DataFrame(rows).to_csv("results/q325_part_inst.csv", index=False)
elif PART == "sum":
    import pandas as pd
    cum = int(_ARGV[2]); E = pd.concat([pd.read_csv(f"results/q325_part_{p}.csv") for p in ("ftmo", "fn", "fin")], ignore_index=True); I = pd.read_csv("results/q325_part_inst.csv")
    E.to_csv("results/q325_mult_recompute_7accounts.csv", index=False); I.to_csv("results/q325_mult_recompute_instant.csv", index=False); N = int(E.cells.sum() + I.cells.sum()); assert N == 14, N
    pd.set_option("display.width", 300); print(f"== Q325(累積セル {cum} + {N} = {cum + N}・到達 % / 失格 % / 中央の週数・W1 = 2021-08〜・W2 = それ以前) =="); print(E[["acct", "mult", "f", "start_pct", *K6, "score", "verdict"]].to_string(index=False)); print(I.to_string(index=False))
    print("\n選び方(口座ごと・改善の型の中で score 最大):")
    for nm in E.acct.unique():
        x = E[(E.acct == nm) & (E.verdict == "改善")]; print(f"  {nm}: " + (f"×{float(x.sort_values('score').iloc[-1]['f'])}(score {float(x.score.max())}・いま {float(E[(E.acct == nm) & (E.f == 1.0)].score.iloc[0])})" if len(x) else "いまの倍率のまま(改善の型なし)"))
    xi = I[I.verdict == "変更候補"]; print("  Instant: " + (f"変更候補 {list(xi.mult_f)}" if len(xi) else "いまの倍率のまま"))
    print(f"セルの判定: 改善 {int((E.verdict == '改善').sum())}・影響なし {int((E.verdict == '影響なし').sum())}・悪化 {int((E.verdict == '悪化').sum())}・Instant 変更候補 {len(xi)} / {N}")

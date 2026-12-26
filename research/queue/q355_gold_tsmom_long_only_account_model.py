# -*- coding: utf-8 -*-
"""docs/244 Q355(セル 3・2026-12-23 登録): 金の順張り 0.5 倍を「買いの月だけ」にする形を口座の模型で確かめる(FTMO 0397・7058・FN 6201)。
②① = Q310(FTMO)・Q315 の ep2(FN 6201)の口座模型で、金の向きの表の売りの月を 0 にする。52 週と 104 週・いまの残高。
③ = 月曜の円クロス(Q344・347 と同じ簡易の週次)+ 金の順張り 0.5 倍の週次(data_dukascopy/XAUUSD_day.csv・月初に 5 bps)。
判定(104 週): ev_ok(②① とも 合格 ≥ 基準 − 1・失格 ≤ 基準 + 1、どちらかで 合格 +2 か 失格 −2)かつ ③ の失格 ≤ 基準。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q355_gold_tsmom_long_only_account_model.py ftmo <key> <52|104> | fn <52|104> | A | sum <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
NOW = {"521100397": 51964.29 / 5e4 - 1, "531407058": 50122.48 / 5e4 - 1}; NAME = {"521100397": "FTMO 0397", "531407058": "FTMO 7058"}; FN_NOW = 98411.66 / 1e5 - 1
FORMS = ("基準(買いと売り)", "LO 買いの月だけ", "金なし(参考)")
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def load310(H):
    p310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); src = open(p310, encoding="utf-8").read()
    assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", f"s + {H}").replace("s + 51", f"s + {H - 1}").replace("return 0, 52", f"return 0, {H}")
    M = {"__name__": "q310mod", "__file__": p310}; sys.argv = [p310]; exec(compile(src, p310, "exec"), M); return M
if PART == "ftmo":
    KEY, H = _ARGV[2], int(_ARGV[3]); M = load310(H); scene, evalrow, SC = M["scene"], M["evalrow"], M["SC"]; D0 = M["DIR"].copy()
    print(NAME[KEY], "H", H, "金の向きの週 × 日: 買い", int((D0 > 0).sum()), "売り", int((D0 < 0).sum()), "なし", int((D0 == 0).sum()), flush=True)
    nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == KEY][0]; ML, g = scene(key, mm, skew, tilt, smin, mode, fi); rows = []
    for form in FORMS:
        M["DIR"][:] = np.maximum(D0, 0.0) if form.startswith("LO") else D0; r = evalrow(ML, g, NOW[KEY], target, pad, smin, 0.0 if form.startswith("金なし") else 0.5, swm); M["DIR"][:] = D0
        rows.append(dict(acct=NAME[KEY], form=form, H=H, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q355_part_ftmo_{KEY}_{H}.csv", index=False)
elif PART == "fn":
    H = int(_ARGV[2]); M = load310(H); p315 = os.path.join(HERE, "q315_tsmom_btc_added_to_ftmo50k.py"); s5 = open(p315, encoding="utf-8").read(); LOAD = 'M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")'
    assert s5.count(LOAD) == 1 and s5.count("s + 52") == 1 and s5.count("return 0, 52") == 1
    s5 = s5.replace(LOAD, "M = __M310__").replace("s + 52", f"s + {H}").replace("return 0, 52", f"return 0, {H}")
    N = {"__name__": "q315mod", "__file__": p315, "__M310__": M}; sys.argv = [p315]; exec(compile(s5, p315, "exec"), N); evalrow, GOLD, BTC, scene = N["evalrow"], N["GOLD"], N["BTC"], N["scene"]; D0 = GOLD["DIR"].copy()
    ML, g = scene("521100397", 6.0, False, True, 0.5, None, 1.0); rows = []
    for form in FORMS:
        GOLD["DIR"][:] = np.maximum(D0, 0.0) if form.startswith("LO") else D0; r = evalrow(ML, g, FN_NOW, 0.08, 0.01, 0.5, [(GOLD, 0.0 if form.startswith("金なし") else 0.5, 0.0), (BTC, 0.0, 0.0)]); GOLD["DIR"][:] = D0
        rows.append(dict(acct="FN 6201", form=form, H=H, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q355_part_fn_{H}.csv", index=False)
elif PART == "A":
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
    def unit(skew):
        off = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s)) for s, w in WF.items()}).sort_index().fillna(0.0)
        if not skew: return off.sum(axis=1)
        on = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s, skew=True)) for s, w in WF.items()}).sort_index(); return on.reindex(off.index).fillna(0.0).sum(axis=1)
    g = pd.read_csv("data_dukascopy/XAUUSD_day.csv"); g["t"] = pd.to_datetime(g["timestamp"]); g = g[(g.volume > 0) & (g.t.dt.dayofweek <= 4)].set_index("t").sort_index()["close"]
    px = g.resample("ME").last().dropna(); pos = np.sign(sum(np.sign(px.pct_change(lb)) for lb in (1, 3, 6, 12))).shift(1); pos.index = pos.index.to_period("M")
    ret = g.pct_change().dropna(); mk = pd.PeriodIndex(ret.index, freq="M"); coef = pos.reindex(mk).fillna(0.0).values; first = ~pd.Series(mk).duplicated().values
    def gold_week(index, long_only):
        c = np.maximum(coef, 0.0) if long_only else coef; s = pd.Series(ret.values * c - np.where(first & (c != 0), 5e-4, 0.0), index=ret.index)
        key = np.searchsorted(index.values, s.index.values, side="right") - 1; ok = key >= 0; return pd.Series(s.values[ok]).groupby(index[key[ok]]).sum().reindex(index).fillna(0.0)
    def simple(v, index, a, b, start, H, target, mdd=0.10, pad=0.01, smin=1.0):
        idx = [i for i in np.where((index >= a) & (index <= b))[0] if (H <= 52 or i + H <= len(v))]; reach = fail = 0
        for i in idx:
            c = start; res = 0
            for j in range(i, min(i + H, len(v))):
                c += v[j] * min(max((c + mdd) / mdd, smin), 1.0)
                if c >= target: res = 1; break
                if c <= -mdd + pad: res = 2; break
            reach += res == 1; fail += res == 2
        n = len(idx); return dict(n=n, reach=round(reach / n * 100, 1), fail=round(fail / n * 100, 1), und=round((n - reach - fail) / n * 100, 1))
    rows = []
    for acct, skew, start, target, smin in (("FTMO 0397", False, NOW["521100397"], 0.10, 1.0), ("FTMO 7058", True, NOW["531407058"], 0.10, 1.0), ("FN 6201", False, FN_NOW, 0.08, 0.5)):
        U = unit(skew) * 6.0; GB = gold_week(U.index, False) * 0.5; GL = gold_week(U.index, True) * 0.5
        for form, v in zip(FORMS, (U + GB, U + GL, U)):
            for H in (52, 104):
                for k, a, b in WINS: rows.append(dict(acct=acct, form=form, H=H, win=k, **simple(v.values, U.index, a, b, start, H, target, smin=smin)))
        print(acct, "③ の金の週次の合計(0.5 倍): 買いと売り", round(float(GB[(GB.index >= WINS[0][1]) & (GB.index <= WINS[0][2])].sum()) * 100, 2), "% / 買いだけ", round(float(GL[(GL.index >= WINS[0][1]) & (GL.index <= WINS[0][2])].sum()) * 100, 2), "%", flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q355_part_A.csv", index=False)
    g3 = lambda ac, fm, h, col: float(D[(D.acct == ac) & (D.form == fm) & (D.H == h) & (D.win == "W3")][col].iloc[0])
    assert (g3("FTMO 0397", FORMS[2], 52, "reach"), g3("FTMO 0397", FORMS[2], 52, "fail"), g3("FTMO 0397", FORMS[2], 104, "reach"), g3("FTMO 0397", FORMS[2], 104, "fail")) == (24.3, 26.9, 39.3, 42.6); print("照合 OK(金なしの ③ = Q344 の 0397 の基準 24.3 / 26.9・39.3 / 42.6)")
    print(D[D.win == "W3"].to_string(index=False))
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q355_part_ftmo_{k}_{h}.csv") for k in NOW for h in (52, 104)] + [pd.read_csv(f"results/q355_part_fn_{h}.csv") for h in (52, 104)], ignore_index=True); A = pd.read_csv("results/q355_part_A.csv")
    b = lambda ac, fm, h: B[(B.acct == ac) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda ac, fm, h, col: float(A[(A.acct == ac) & (A.form == fm) & (A.H == h) & (A.win == "W3")][col].iloc[0])
    REF = {("FTMO 0397", 52): (95.7, 0.0, None, 81.6, 1.5, None), ("FTMO 7058", 52): (81.4, 0.0, None, 41.3, 1.5, None), ("FN 6201", 52): (82.9, 4.8, None, 71.4, 4.6, None), ("FTMO 0397", 104): (100.0, 0.0, 14, 97.9, 2.1, 24), ("FTMO 7058", 104): (100.0, 0.0, 27, 77.1, 2.1, 67), ("FN 6201", 104): (93.7, 6.3, 21, 92.4, 7.6, 38)}
    for (ac, h), v in REF.items():
        r = b(ac, FORMS[0], h); assert all(x is None or abs(r[k] - x) < 0.05 for k, x in zip(K6, v)), (ac, h, tuple(r[k] for k in K6), v)
    print("照合 OK(基準の 6 行が Q344・Q347 の行を再現)"); rows = []
    for ac in ("FTMO 0397", "FTMO 7058", "FN 6201"):
        for h in (104, 52):
            bs = b(ac, FORMS[0], h); f3b = a3(ac, FORMS[0], h, "fail")
            for fm in FORMS:
                r = b(ac, fm, h); f3 = a3(ac, fm, h, "fail"); isb = fm == FORMS[0]
                ev = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 1.0 and r[f"fail_{w}"] <= bs[f"fail_{w}"] + 1.0 for w in ("W1", "W2")) and any(r[f"reach_{w}"] >= bs[f"reach_{w}"] + 2.0 or r[f"fail_{w}"] <= bs[f"fail_{w}"] - 2.0 for w in ("W1", "W2"))
                wo = any(r[f"reach_{w}"] < bs[f"reach_{w}"] - 1.0 or r[f"fail_{w}"] > bs[f"fail_{w}"] + 1.0 for w in ("W1", "W2"))
                rows.append(dict(acct=ac, H=h, form=fm, cells=1 if (fm.startswith("LO") and h == 104) else 0, **{k: r[k] for k in K6}, reach_W3=a3(ac, fm, h, "reach"), fail_W3=f3, und_W3=a3(ac, fm, h, "und"), ev_ok=None if isb else bool(ev), worse=None if isb else bool(wo), w3_fail_not_higher=None if isb else bool(f3 <= f3b),
                                 verdict="基準" if isb else ("参考" if fm.startswith("金なし") else ("改善(買いの月だけにする案を提案)" if (ev and f3 <= f3b) else ("悪化" if wo else "いまのまま")))))
    D = pd.DataFrame(rows); D.to_csv("results/q355_gold_tsmom_long_only.csv", index=False); pd.set_option("display.width", 330); N = int(D.cells.sum()); assert N == 3
    print(D.drop(columns=["cells"]).to_string(index=False)); print("セル", N, "・累積", cum, "→", cum + N)

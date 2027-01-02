# -*- coding: utf-8 -*-
"""docs/244 Q361(セル 8・2026-12-25 登録・ユーザー「実行」): 月曜の円クロスを半分・0 にして金の順張り(買いの月だけ)を厚くする形(FTMO 50k の第 1 段階)。
場面 S1 = 開始 0、S2 = 0397 のいまの位置(52,839.90)。基準 = 月曜 4.5 倍 + 金 0.5 倍(買いの月だけ)。型 H1・H2・N1・N2。
②① = Q310 の 1 時間足の口座模型(52・104 週)。③ = Q358 と同じ簡易の週次。参考(セル 0)= GER40 のブレイクを簡易の週次に足す。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q361_mon_reduced_gold_long_only_thicker.py acct <52|104> | A | sum <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
NOW_NEW = 52839.90 / 5e4 - 1; NOW_OLD = 51964.29 / 5e4 - 1
SCENES = (("S1 開始 0", 0.0), ("S2 0397 のいま", NOW_NEW))
FORMS = (("基準(月曜 4.5 + 金 0.5)", 4.5, 0.5), ("H1 月曜 2.25 + 金 1.0", 2.25, 1.0), ("H2 月曜 2.25 + 金 1.5", 2.25, 1.5), ("N1 月曜 0 + 金 1.0", 0.0, 1.0), ("N2 月曜 0 + 金 1.5", 0.0, 1.5))
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
P310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py")
def load310(hz):
    src = open(P310, encoding="utf-8").read(); assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", f"s + {hz}").replace("s + 51", f"s + {hz - 1}").replace("return 0, 52", f"return 0, {hz}")
    M = {"__name__": "q310mod", "__file__": P310}; sys.argv = [P310]; exec(compile(src, P310, "exec"), M); return M
if PART == "acct":
    H = int(_ARGV[2]); M = load310(H); scene, evalrow, SC = M["scene"], M["evalrow"], M["SC"]; D0 = M["DIR"].copy(); M["DIR"][:] = np.maximum(D0, 0.0); rows = []       # 金は買いの月だけ
    nm, key, mm0, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == "521100397"][0]; assert (mm0, skew, tilt, smin, mode, fi, target, pad, swm) == (6.0, False, True, 0.5, None, 1.0, 0.10, 0.01, -52.0)
    cache = {}
    def sc(mm):
        if mm not in cache: cache[mm] = scene(key, mm, skew, tilt, smin, mode, fi)
        return cache[mm]
    ML, g = sc(4.5); r = evalrow(ML, g, NOW_OLD, target, pad, smin, 0.5, swm); rows.append(dict(scene="照合(残高 51,964.29)", form="基準(月曜 4.5 + 金 0.5)", H=H, **{k: r[k] for k in (*K6, "score", "fires_W1", "fires_W2")})); print(rows[-1], flush=True)
    for sn, start in SCENES:
        for form, mm, wg in FORMS:
            ML, g = sc(mm); r = evalrow(ML, g, start, target, pad, smin, wg, swm); rows.append(dict(scene=sn, form=form, H=H, **{k: r[k] for k in (*K6, "score", "fires_W1", "fires_W2")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q361_part_acct_{H}.csv", index=False)
elif PART == "A":
    import q_common as qc
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
    U0 = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s)) for s, w in WF.items()}).sort_index().fillna(0.0).sum(axis=1)
    g = pd.read_csv("data_dukascopy/XAUUSD_day.csv"); g["t"] = pd.to_datetime(g["timestamp"]); g = g[(g.volume > 0) & (g.t.dt.dayofweek <= 4)].set_index("t").sort_index()["close"]
    px = g.resample("ME").last().dropna(); pos = np.sign(sum(np.sign(px.pct_change(lb)) for lb in (1, 3, 6, 12))).shift(1); pos.index = pos.index.to_period("M")
    ret = g.pct_change().dropna(); mk = pd.PeriodIndex(ret.index, freq="M"); coef = np.maximum(pos.reindex(mk).fillna(0.0).values, 0.0); first = ~pd.Series(mk).duplicated().values
    gd = pd.Series(ret.values * coef - np.where(first & (coef != 0), 5e-4, 0.0), index=ret.index)                                   # 金・買いの月だけ・倍率 1
    def to_week(s, index):
        key = np.searchsorted(index.values, s.index.values, side="right") - 1; ok = key >= 0; return pd.Series(s.values[ok]).groupby(index[key[ok]]).sum().reindex(index).fillna(0.0)
    GL = to_week(gd, U0.index)
    src = open(os.path.join(HERE, "q52_donchian_vs_hold.py"), encoding="utf-8").read().split("cum = int(sys.argv[1])")[0]; P0 = qc.PRE0; qc.PRE0 = pd.Timestamp("2013-01-01"); n = {"__name__": "q52"}; exec(compile(src, "q52", "exec"), n)
    bk = n["donchian"]("GER40", 120, "trail"); qc.PRE0 = P0; bk = bk.groupby(bk.index.normalize()).sum(); print("GER40 のブレイク(日次): ", bk.index.min().date(), "〜", bk.index.max().date(), "合計 %", round(float(bk.sum()) * 100, 1), flush=True)
    BK = to_week(bk, U0.index)
    def simple(v, index, a, b, start, H, target, smin, mdd=0.10, pad=0.01):
        idx = [i for i in np.where((index >= a) & (index <= b))[0] if (H <= 52 or i + H <= len(v))]; reach = fail = 0; wk = []
        for i in idx:
            c = start; res = 0
            for j in range(i, min(i + H, len(v))):
                c += v[j] * min(max((c + mdd) / mdd, smin), 1.0)
                if c >= target: res = 1; wk.append(j - i + 1); break
                if c <= -mdd + pad: res = 2; break
            reach += res == 1; fail += res == 2
        nn = len(idx); return dict(n=nn, reach=round(reach / nn * 100, 1), fail=round(fail / nn * 100, 1), und=round((nn - reach - fail) / nn * 100, 1), weeks=int(np.median(wk)) if wk else 0)
    rows = []; W3B = ("W3b", pd.Timestamp("2013-10-01"), pd.Timestamp("2016-10-31"))
    for sn, start in (("照合(残高 51,964.29)", NOW_OLD),) + SCENES:
        for form, mm, wg in FORMS:
            if sn.startswith("照合") and not form.startswith("基準"): continue
            for bw in (0.0, 2.0, 4.0):
                v = U0 * mm + GL * wg + BK * bw
                for H in (52, 104):
                    for k, a, b in (WINS if bw == 0.0 else ()) + (W3B,) + (() if bw == 0.0 else WINS[1:]): rows.append(dict(scene=sn, form=form, brk=bw, H=H, win=k, **simple(v.values, U0.index, a, b, start, H, 0.10, 1.0)))
    D = pd.DataFrame(rows); D.to_csv("results/q361_part_A.csv", index=False)
    c = float(D[(D.scene == "照合(残高 51,964.29)") & (D.brk == 0.0) & (D.H == 104) & (D.win == "W3")].fail.iloc[0]); print("照合(Q358 の 0397 L+LO の ③ の失格 32.8):", c); assert c == 32.8
    pd.set_option("display.width", 250); print(D[(D.H == 104) & (D.brk == 0.0) & (D.win == "W3")].to_string(index=False))
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q361_part_acct_{h}.csv") for h in (52, 104)], ignore_index=True); A = pd.read_csv("results/q361_part_A.csv"); pd.set_option("display.width", 330)
    b = lambda sn, fm, h: B[(B.scene == sn) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda sn, fm, h, col, win="W3", bw=0.0: float(A[(A.scene == sn) & (A.form == fm) & (A.H == h) & (A.win == win) & (A.brk == bw)][col].iloc[0])
    r = b("照合(残高 51,964.29)", "基準(月曜 4.5 + 金 0.5)", 104); assert (r.reach_W1, r.fail_W1, r.reach_W2, r.fail_W2) == (100.0, 0.0, 97.9, 0.0), tuple(r[k] for k in K6); print("照合 OK(Q358 の 0397 L+LO: 104 週 100.0 / 0.0・97.9 / 0.0・③ の失格 32.8)")
    rows = []; pick = {}; BASE = FORMS[0][0]
    for sn, _ in SCENES:
        bs = b(sn, BASE, 104); f3b = a3(sn, BASE, 104, "fail"); r3b = a3(sn, BASE, 104, "reach")
        for fm, mm, wg in FORMS:
            r = b(sn, fm, 104); r52 = b(sn, fm, 52); f3 = a3(sn, fm, 104, "fail"); r3 = a3(sn, fm, 104, "reach"); isb = fm == BASE
            c1 = all(r[f"fail_{w}"] <= bs[f"fail_{w}"] for w in ("W1", "W2")); c2 = f3 <= f3b - 10.0; c3 = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 3.0 for w in ("W1", "W2"))
            rows.append(dict(scene=sn, form=fm, cells=0 if isb else 1, **{f"{k}_104": r[k] for k in K6}, reach_W3_104=r3, fail_W3_104=f3, und_W3_104=a3(sn, fm, 104, "und"), weeks_W3_104=int(a3(sn, fm, 104, "weeks")), fires_W1=r.fires_W1, fires_W2=r.fires_W2,
                             **{f"{k}_52": r52[k] for k in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")}, reach_W3_52=a3(sn, fm, 52, "reach"), fail_W3_52=a3(sn, fm, 52, "fail"),
                             c1=None if isb else bool(c1), c2=None if isb else bool(c2), c3=None if isb else bool(c3), w3_reach_plus10=None if isb else bool(r3 >= r3b + 10.0), fail_sum_104=round(r.fail_W1 + r.fail_W2 + f3, 1), reach52_sum=round(r52.reach_W1 + r52.reach_W2, 1), ok=(not isb) and bool(c1 and c2 and c3)))
        Q = pd.DataFrame([x for x in rows if x["scene"] == sn]); c = Q[Q.ok].sort_values(["fail_sum_104", "reach52_sum"], ascending=[True, False]); pick[sn] = c.iloc[0].form if len(c) else "満たす形なし(月曜の代わりにはならない)"
    Q = pd.DataFrame(rows); Q["pick"] = [pick[s] == f for s, f in zip(Q.scene, Q.form)]; print(Q.to_string(index=False)); print("Q361 場面ごとの結論:", pick); Q.to_csv("results/q361_mon_reduced_gold_thicker.csv", index=False)
    # 参考: GER40 のブレイク(簡易の週次・104 週・W3b / W2 / W1)
    rows = []
    for sn, _ in SCENES:
        for fm, mm, wg in FORMS:
            for bw in (0.0, 2.0, 4.0):
                d = {w: (a3(sn, fm, 104, "reach", w, bw), a3(sn, fm, 104, "fail", w, bw)) for w in ("W3b", "W2", "W1")}; z = {w: (a3(sn, fm, 104, "reach", w, 0.0), a3(sn, fm, 104, "fail", w, 0.0)) for w in ("W3b", "W2", "W1")}
                val = None if bw == 0.0 else bool(all(d[w][1] <= z[w][1] and d[w][0] >= z[w][0] for w in d) and any(d[w][1] < z[w][1] for w in d))
                rows.append(dict(scene=sn, form=fm, brk=bw, reach_W3b=d["W3b"][0], fail_W3b=d["W3b"][1], reach_W2=d["W2"][0], fail_W2=d["W2"][1], reach_W1=d["W1"][0], fail_W1=d["W1"][1], worth=val))
    G = pd.DataFrame(rows); print(G.to_string(index=False)); print("参考(GER40): 価値ありの行", int((G.worth == True).sum()), "/", int(G.worth.notna().sum())); G.to_csv("results/q361_ref_ger40_breakout_simple_weekly.csv", index=False)
    print("セル 8・累積", cum, "→", cum + 8)

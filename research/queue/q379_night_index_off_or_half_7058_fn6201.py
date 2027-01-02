# -*- coding: utf-8 -*-
"""docs/244 Q379(2026-12-28 登録・ユーザー「登録実行」・セル 4): 7058・FN 6201 の夜の指数を外す形・半分にする形の口座の計算。
型 = N1.5(いまの配備・基準)/ N0.75(半分)/ N0(外す)。
②① = 時間の順に進める口座模型(7058 = Q310 の ep・FN 6201 = Q315 の ep2)の月曜の経路に、夜の指数を Q286・Q301 と同じ置き方(q263b の night_table・VIX の帯で 2 項目)で足す。
③ = 簡易の週次(7058 = Q360 の A・FN 6201 = Q358 の A)に、HistData の足で計算した夜の指数(Q377 と同じ決まり)の週ごとの成績を足す。
判定(104 週・基準 = N1.5): (i) ②① の失格が基準以下 (ii) ③ の失格が 2 ポイント以上低い (iii) ②① の合格が基準 − 3 以上。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q379_night_index_off_or_half_7058_fn6201.py chk | p7058 <52|104> | fn <52|104> | A | sum <累積セル数>
出力: results/q379_part_*.csv・results/q379_night_index_off_or_half.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
NOW7 = 50122.48 / 5e4 - 1; FN_NOW = 100271.83 / 1e5 - 1; FN_Q358 = 98411.66 / 1e5 - 1; KS = ((1.0, "N1.5(いま)"), (0.5, "N0.75(半分)"), (0.0, "N0(外す)")); IDX = ("NAS100", "US500", "US30", "JP225", "UK100")
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
P310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); P315 = os.path.join(HERE, "q315_tsmom_btc_added_to_ftmo50k.py"); P263 = os.path.join(HERE, "q263b_monday_night_index_account_model.py")
LOAD = 'M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")'
def load310(hz):
    src = open(P310, encoding="utf-8").read(); assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", f"s + {hz}").replace("s + 51", f"s + {hz - 1}").replace("return 0, 52", f"return 0, {hz}")
    M = {"__name__": "q310mod", "__file__": P310}; sys.argv = [P310]; exec(compile(src, P310, "exec"), M); return M
def load315(M, hz):
    s5 = open(P315, encoding="utf-8").read(); assert s5.count(LOAD) == 1 and s5.count("s + 52") == 1 and s5.count("return 0, 52") == 1
    s5 = s5.replace(LOAD, "M = __M310__").replace("s + 52", f"s + {hz}").replace("return 0, 52", f"return 0, {hz}")
    N = {"__name__": "q315mod", "__file__": P315, "__M310__": M}; sys.argv = [P315]; exec(compile(s5, P315, "exec"), N); return N
def install_night(M):
    """Q286・Q301 と同じ: q263b の night_table を VIX の帯(L = 25〜30・H = 30 超)ごとに作り、経路を作る関数の表の入口に差し込む。"""
    n3 = M["n3"]; pf = M["paths_fac"]; tx = n3["table_x"]; VIX = n3["VIX"]; src = open(P263, encoding="utf-8").read()
    a = src.index("def night_table(sym):"); b = src.index('paths_fac.__globals__["table"] = lambda sym, idx: night_table')
    NS = dict(np=np, pd=pd, q=M["q"], K=pf.__globals__["K"], G=37, us_dst=M["us_dst"], hot=None, _N={}); exec(compile(src[a:b], "q263b_night_table", "exec"), NS)
    def _v(d): x = VIX.reindex([pd.Timestamp(d) - pd.Timedelta(days=3)], method="ffill").values[0]; return x if x == x else 0.0
    HOTF = {"L": lambda d: 25 < _v(d) <= 30, "H": lambda d: _v(d) > 30}; C = {}
    def band_table(sym, band):
        k = (sym, band)
        if k not in C: NS["hot"] = HOTF[band]; NS["_N"].pop(sym, None); C[k] = NS["night_table"](sym); NS["_N"].pop(sym, None)
        return C[k]
    pf.__globals__["table"] = lambda sym, idx: band_table(sym[:-2], sym[-1]) if sym[-2:] in ("@L", "@H") else tx(sym, idx)
def night_items(mm, k):
    """1 本あたりの名目 0.3(合計 1.5)を月曜の倍率 mm で割って項目の重みにする。VIX 30 超の帯は 2 倍。k = 大きさの係数(1 / 0.5 / 0)。"""
    return [] if k == 0 else [(s + "@L", True, 0.3 / mm * k) for s in IDX] + [(s + "@H", True, 0.6 / mm * k) for s in IDX]
def scene_n(M, key, mm, skew, tilt, smin, mode, fi, extra):
    """q310 の scene と同じ。月曜の経路に extra(夜の指数の項目)を足すところだけが違う。"""
    norm_items, make_fac, mon_levels, MODE, LV = (M[k] for k in ("norm_items", "make_fac", "mon_levels", "MODE", "LV")); TOP = len(LV) - 1
    items, cap, g = norm_items(key); items = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; fac = make_fac(items, skew, 0.5 if tilt else None); levels = list(range(len(LV))) if smin is not None else [TOP]
    MODE["k"] = mode; ML = mon_levels(items + list(extra), None, fac, mm, levels); MODE["k"] = None; return {li: ML[li if li in ML else TOP] for li in range(len(LV))}, g
def near(r, v): return all(x is None or abs(r[k] - x) < 0.05 for k, x in zip(K6, v))
if PART == "chk":
    M = load310(52); install_night(M); n3 = M["n3"]; build_full, sim_eval, make_fac, MON4, PM = (n3[k] for k in ("build_full", "sim_eval", "make_fac", "MON4", "PM"))
    NIGHT = [(s + "@L", True, 0.05) for s in IDX] + [(s + "@H", True, 0.10) for s in IDX]; fac = make_fac(MON4, False, 0.5); T, dates = build_full(list(MON4) + NIGHT, None, 0.04, fac, 6.0); r = {}
    for wn, sel in (("W1", np.array([d >= PM for d in dates])), ("W2", np.array([d < PM for d in dates]))):
        cols = np.arange(len(dates))[sel]; rr = [sim_eval(T[tag], cols, 0.0, 0.05, 0.10, 0.01, 0.5, False) for tag in ("lo", "cl")]; r[f"reach_{wn}"] = round(min(x[0] for x in rr), 1); r[f"fail_{wn}"] = round(max(x[1] for x in rr), 1); r[f"weeks_{wn}"] = max((x[2] or 0) for x in rr)
    got = tuple(r[k] for k in K6); print("照合 (a) 夜の指数の項目(Q301 の P2・N1 = 93.2 / 2.0 / 8・86.2 / 6.2 / 9):", got); assert got == (93.2, 2.0, 8, 86.2, 6.2, 9), got
    pd.DataFrame([dict(check="a", **r)]).to_csv("results/q379_part_chk.csv", index=False); print("照合 (a) OK")
elif PART == "p7058":
    H = int(_ARGV[2]); M = load310(H); install_night(M); evalrow, SC = M["evalrow"], M["SC"]; rows = []
    nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == "531407058"][0]; print(nm, "H", H, dict(mm=mm, skew=skew, tilt=tilt, smin=smin, target=target, pad=pad, swm=swm), flush=True)
    assert (mm, skew, tilt, smin, target, pad, swm) == (6.0, True, True, 0.5, 0.10, 0.01, -52.0)
    for k, form in KS:
        ML, g = scene_n(M, key, mm, skew, tilt, smin, mode, fi, night_items(mm, k)); r = evalrow(ML, g, NOW7, target, pad, smin, 0.5, swm)
        rows.append(dict(acct="FTMO 7058", form=form, k=k, H=H, **{c: r[c] for c in (*K6, "score", "fires_W1", "fires_W2")})); print(rows[-1], flush=True)
    b = rows[-1]; ref = (100.0, 0.0, 27, 77.1, 2.1, 67) if H == 104 else (81.4, 0.0, None, 41.3, 1.5, None); assert near(b, ref), ("照合 (b)", tuple(b[c] for c in K6), ref); print("照合 (b) OK(N0 = Q360 の基準)", flush=True)
    pd.DataFrame(rows).to_csv(f"results/q379_part_p7058_{H}.csv", index=False)
elif PART == "fn":
    H = int(_ARGV[2]); M = load310(H); N = load315(M, H); install_night(M); evalrow, GOLD, BTC = N["evalrow"], N["GOLD"], N["BTC"]; D0 = GOLD["DIR"].copy(); GOLD["DIR"][:] = np.maximum(D0, 0.0); legs = [(GOLD, 0.5, 0.0), (BTC, 0.0, 0.0)]; rows = []
    for k, form in KS:
        ML, g = scene_n(M, "521100397", 4.5, False, True, 0.5, None, 1.0, night_items(4.5, k)); r = evalrow(ML, g, FN_NOW, 0.08, 0.01, 0.5, legs)
        rows.append(dict(acct="FN 6201", form=form, k=k, H=H, **{c: r[c] for c in (*K6, "score")})); print(rows[-1], flush=True)
        if k == 0:
            c = evalrow(ML, g, FN_Q358, 0.08, 0.01, 0.5, legs); ref = (100.0, 0.0, 31, 97.2, 0.0, 46) if H == 104 else (90.5, 0.0, None, 70.4, 0.0, None); assert near(c, ref), ("照合 (c)", tuple(c[x] for x in K6), ref); print("照合 (c) OK(N0・Q358 の開始残高 = Q358 の L+LO)", flush=True)
    GOLD["DIR"][:] = D0; pd.DataFrame(rows).to_csv(f"results/q379_part_fn_{H}.csv", index=False)
elif PART == "A":
    P376 = os.path.join(HERE, "q376_q378_index_legs_unseen_2010_2013.py"); ns = {"__file__": P376, "__name__": "q376_head"}; exec(compile(open(P376, encoding="utf-8").read().split("HD = {s: hd(s) for s in MAP}")[0], "q376_head", "exec"), ns)
    q331, hd, night = ns["q331"], ns["hd"], ns["night"]; T = pd.Timestamp
    off = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s)) for s, w in WF.items()}).sort_index().fillna(0.0); U0 = off.sum(axis=1)
    on = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s, skew=True)) for s, w in WF.items()}).sort_index(); U1 = on.reindex(off.index).fillna(0.0).sum(axis=1); index = off.index
    g = pd.read_csv("data_dukascopy/XAUUSD_day.csv"); g["t"] = pd.to_datetime(g["timestamp"]); g = g[(g.volume > 0) & (g.t.dt.dayofweek <= 4)].set_index("t").sort_index()["close"]
    px = g.resample("ME").last().dropna(); pos = np.sign(sum(np.sign(px.pct_change(lb)) for lb in (1, 3, 6, 12))).shift(1); pos.index = pos.index.to_period("M")
    ret = g.pct_change().dropna(); mk = pd.PeriodIndex(ret.index, freq="M"); coef = pos.reindex(mk).fillna(0.0).values; first = ~pd.Series(mk).duplicated().values
    def gold_week(long_only):
        c = np.maximum(coef, 0.0) if long_only else coef; s = pd.Series(ret.values * c - np.where(first & (c != 0), 5e-4, 0.0), index=ret.index)
        key = np.searchsorted(index.values, s.index.values, side="right") - 1; ok = key >= 0; return pd.Series(s.values[ok]).groupby(index[key[ok]]).sum().reindex(index).fillna(0.0)
    def simple(v, a, b, start, H, target, smin, mdd=0.10, pad=0.01):
        idx = [i for i in np.where((index >= a) & (index <= b))[0] if (H <= 52 or i + H <= len(v))]; reach = fail = 0
        for i in idx:
            c = start; res = 0
            for j in range(i, min(i + H, len(v))):
                c += v[j] * min(max((c + mdd) / mdd, smin), 1.0)
                if c >= target: res = 1; break
                if c <= -mdd + pad: res = 2; break
            reach += res == 1; fail += res == 2
        n = len(idx); return dict(n=n, reach=round(reach / n * 100, 1), fail=round(fail / n * 100, 1), und=round((n - reach - fail) / n * 100, 1))
    GB = gold_week(False) * 0.5; GL = gold_week(True) * 0.5
    NT = {s: night(hd(s), s) for s in ("US500", "JP225", "UK100")}; NT["UK100"] = NT["UK100"][NT["UK100"].index.year != 2010]      # UK100 の 2010 年は Q376 の D1 を満たさない
    R = pd.DataFrame({s: NT[s].r.astype(float) for s in NT}).sort_index(); chk = R[(R.index >= T("2010-11-15")) & (R.index <= T("2012-05-14"))].fillna(0.0).sum(axis=1) * 0.2
    print("照合 (d) 夜の指数の系列(3 本 × 0.2・2010-11-15〜2012-05-14 の合計 = Q377 の −1.33%):", round(float(chk.sum()) * 100, 2), "・週", len(chk)); assert round(float(chk.sum()) * 100, 2) == -1.33 and len(chk) == 19
    def nweek(w):
        s = sum(R[c].fillna(0.0) * x for c, x in w.items()); miss = [d for d in s.index if d not in index and (index.min() <= d <= index.max())]; return s.reindex(index).fillna(0.0), miss
    NP_, miss = nweek({"US500": 0.9, "JP225": 0.3, "UK100": 0.3}); NA_, _ = nweek({"US500": 0.3, "JP225": 0.3, "UK100": 0.3}); print("月曜の円クロスの週に無い夜の指数の週(入らない):", [str(d.date()) for d in miss])
    tot = lambda s, a, b: round(float(s[(s.index >= a) & (s.index <= b)].sum()) * 100, 2); print("夜の指数だけの合計 %(③・合計 1.5 の置き方 / ある銘柄だけ 0.9):", tot(NP_, *WINS[0][1:]), "/", tot(NA_, *WINS[0][1:]), "・③ の中の週の数:", int((NP_[(NP_.index >= WINS[0][1]) & (NP_.index <= WINS[0][2])] != 0).sum()))
    yr = (NP_[(NP_.index >= WINS[0][1]) & (NP_.index <= WINS[0][2])].groupby(lambda d: d.year).sum() * 100).round(2); print("  年ごと(1.5 の置き方・%):", yr.to_dict())
    rows = []
    for acct, base, start, target, smin in (("FTMO 7058", U1 * 6.0 + GB, NOW7, 0.10, 1.0), ("FN 6201", U0 * 4.5 + GL, FN_NOW, 0.08, 0.5)):
        for wname, NW in (("主(US500 0.9・JP225 0.3・UK100 0.3)", NP_), ("併記(3 本 × 0.3)", NA_)):
            for k, form in KS:
                v = (base + NW * k).values
                for H in (52, 104): rows.append(dict(acct=acct, weights=wname, form=form, k=k, H=H, win="W3", **simple(v, *WINS[0][1:], start, H, target, smin)))
    D = pd.DataFrame(rows); g3 = lambda ac, fm, h, col: float(D[(D.acct == ac) & (D.form == fm) & (D.H == h) & D.weights.str.startswith("主")][col].iloc[0])
    assert (g3("FTMO 7058", "N0(外す)", 104, "fail"), g3("FTMO 7058", "N0(外す)", 52, "fail")) == (82.0, 58.0), (g3("FTMO 7058", "N0(外す)", 104, "fail"), g3("FTMO 7058", "N0(外す)", 52, "fail")); print("照合 (b) OK(7058 の ③ の N0 = Q360 の基準 82.0 / 58.0)")
    c = {H: simple((U0 * 4.5 + GL).values, *WINS[0][1:], FN_Q358, H, 0.08, 0.5) for H in (52, 104)}; assert (c[104]["reach"], c[104]["fail"], c[52]["fail"]) == (7.5, 46.6, 23.9), c; print("照合 (c) OK(FN 6201 の ③ の N0・Q358 の開始残高 = 7.5 / 46.6・52 週の失格 23.9)")
    D.to_csv("results/q379_part_A.csv", index=False); pd.set_option("display.width", 250); print(D.to_string(index=False))
    pd.DataFrame([dict(item="夜の指数だけの合計 %(③・1.5 の置き方)", value=tot(NP_, *WINS[0][1:])), dict(item="夜の指数だけの合計 %(③・ある銘柄だけ 0.9)", value=tot(NA_, *WINS[0][1:]))] + [dict(item=f"③ {y} 年(1.5 の置き方・%)", value=float(v)) for y, v in yr.items()]).to_csv("results/q379_part_A_night.csv", index=False)
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q379_part_{p}_{h}.csv") for p in ("p7058", "fn") for h in (52, 104)], ignore_index=True); A = pd.read_csv("results/q379_part_A.csv"); A = A[A.weights.str.startswith("主")]; A2 = pd.read_csv("results/q379_part_A.csv"); A2 = A2[A2.weights.str.startswith("併記")]
    b = lambda ac, fm, h: B[(B.acct == ac) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda X, ac, fm, h, col: float(X[(X.acct == ac) & (X.form == fm) & (X.H == h)][col].iloc[0]); rows = []; BASE = KS[0][1]
    for ac in ("FTMO 7058", "FN 6201"):
        bs = b(ac, BASE, 104); f3b = a3(A, ac, BASE, 104, "fail")
        for k, fm in KS:
            r = b(ac, fm, 104); r52 = b(ac, fm, 52); f3 = a3(A, ac, fm, 104, "fail"); isb = fm == BASE
            c1 = all(r[f"fail_{w}"] <= bs[f"fail_{w}"] for w in ("W1", "W2")); c2 = f3 <= f3b - 2.0; c3 = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 3.0 for w in ("W1", "W2"))
            rows.append(dict(acct=ac, form=fm, cells=0 if isb else 1, **{f"{c}_104": r[c] for c in K6}, reach_W3_104=a3(A, ac, fm, 104, "reach"), fail_W3_104=f3, und_W3_104=a3(A, ac, fm, 104, "und"), **{f"{c}_52": r52[c] for c in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")},
                             fail_W3_52=a3(A, ac, fm, 52, "fail"), fail_W3_104_alt=a3(A2, ac, fm, 104, "fail"), c1_fail_not_higher=None if isb else bool(c1), c2_w3_fail_minus2=None if isb else bool(c2), c3_reach_within3=None if isb else bool(c3),
                             fail_sum_104=round(r.fail_W1 + r.fail_W2 + f3, 1), reach52_sum=round(r52.reach_W1 + r52.reach_W2, 1), ok=(not isb) and bool(c1 and c2 and c3)))
    Q = pd.DataFrame(rows); picks = {}
    for ac in ("FTMO 7058", "FN 6201"):
        c = Q[(Q.acct == ac) & Q.ok].sort_values(["fail_sum_104", "reach52_sum"], ascending=[True, False]); picks[ac] = c.iloc[0].form if len(c) else "いまのまま"
    Q["pick"] = [picks[a] == f for a, f in zip(Q.acct, Q.form)]; Q.to_csv("results/q379_night_index_off_or_half.csv", index=False); pd.set_option("display.width", 330)
    print(Q[["acct", "form", "reach_W1_104", "fail_W1_104", "weeks_W1_104", "reach_W2_104", "fail_W2_104", "weeks_W2_104", "reach_W3_104", "fail_W3_104", "und_W3_104", "fail_sum_104", "c1_fail_not_higher", "c2_w3_fail_minus2", "c3_reach_within3", "ok"]].to_string(index=False))
    print(Q[["acct", "form", "reach_W1_52", "fail_W1_52", "reach_W2_52", "fail_W2_52", "fail_W3_52", "fail_W3_104_alt", "reach52_sum"]].to_string(index=False)); print("結論:", picks); N = int(Q.cells.sum()); assert N == 4; print("セル", N, "・累積", cum, "→", cum + N)

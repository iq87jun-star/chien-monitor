# -*- coding: utf-8 -*-
"""docs/244 Q356(I-43・診断)・Q357(I-44・セル 2)・Q358(I-45・セル 2)(2026-12-24 登録)。
Q356: いまの段階に合格した週から続けて次の段階を進める(FTMO 0397・7058・FN 6201・合わせて 156 週)。
Q357: 次の段階の版に金の順張り 0.5 倍を買いの月だけで足す(FTMO 50k・FN 6201)。
Q358: FTMO 0397・FN 6201 で「月曜 × 0.75」と「金は買いの月だけ」を両方入れた場合(③ に金を入れる)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q356_q358_gold_long_only_followups.py ftmo <52|104> | fn <52|104> | seq_ftmo | seq_fn | A | sum <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
NOW = {"521100397": 51964.29 / 5e4 - 1, "531407058": 50122.48 / 5e4 - 1}; NAME = {"521100397": "FTMO 0397", "531407058": "FTMO 7058"}; FN_NOW = 98411.66 / 1e5 - 1
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
P310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); P315 = os.path.join(HERE, "q315_tsmom_btc_added_to_ftmo50k.py"); LOAD = 'M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")'
def load310(hz):
    """hz が整数なら固定の長さ、"var" なら HZ[0](可変・初期値 156)。"""
    src = open(P310, encoding="utf-8").read(); assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    a, b = (f"s + {hz}", f"s + {hz - 1}") if hz != "var" else ("s + HZ[0]", "s + HZ[0] - 1"); src = src.replace("s + 52", a).replace("s + 51", b).replace("return 0, 52", f"return 0, {hz}" if hz != "var" else "return 0, HZ[0]")
    M = {"__name__": "q310mod", "__file__": P310, "HZ": [156]}; sys.argv = [P310]; exec(compile(src, P310, "exec"), M); return M
def load315(M, hz):
    s5 = open(P315, encoding="utf-8").read(); assert s5.count(LOAD) == 1 and s5.count("s + 52") == 1 and s5.count("return 0, 52") == 1
    s5 = s5.replace(LOAD, "M = __M310__").replace("s + 52", f"s + {hz}" if hz != "var" else 's + M["HZ"][0]').replace("return 0, 52", f"return 0, {hz}" if hz != "var" else 'return 0, M["HZ"][0]')
    N = {"__name__": "q315mod", "__file__": P315, "__M310__": M}; sys.argv = [P315]; exec(compile(s5, P315, "exec"), N); return N
if PART == "ftmo":
    H = int(_ARGV[2]); M = load310(H); scene, evalrow, SC = M["scene"], M["evalrow"], M["SC"]; D0 = M["DIR"].copy(); LOD = np.maximum(D0, 0.0); rows = []
    def ev(ML, g, start, target, pad, smin, wg, swm, lo):
        M["DIR"][:] = LOD if lo else D0; r = evalrow(ML, g, start, target, pad, smin, wg, swm); M["DIR"][:] = D0; return r
    # Q358: 0397 いまの段階
    nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == "521100397"][0]
    for form, f, lo in (("基準(いま)", 1.0, False), ("L 月曜 4.5 倍", 0.75, False), ("LO 金は買いの月だけ", 1.0, True), ("L+LO 両方", 0.75, True)):
        ML, g = scene(key, mm * f, skew, tilt, smin, mode, fi); r = ev(ML, g, NOW[key], target, pad, smin, 0.5, swm, lo); rows.append(dict(q="Q358", acct="FTMO 0397", form=form, H=H, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    # Q357: FTMO 50k 次の段階(Q311 の形: SKEW あり・開始 0・+5%)
    ML, g = scene("521100397", 6.0, True, True, 0.5, None, 1.0)
    for form, wg, lo in (("基準(金なし)", 0.0, False), ("参考: 金 0.5(買いと売り)", 0.5, False), ("G 金 0.5(買いの月だけ)", 0.5, True)):
        r = ev(ML, g, 0.0, 0.05, 0.01, 0.5, wg, -52.0, lo); rows.append(dict(q="Q357", acct="FTMO 50k 次", form=form, H=H, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q356_part_ftmo_{H}.csv", index=False)
elif PART == "fn":
    H = int(_ARGV[2]); M = load310(H); N = load315(M, H); evalrow, GOLD, BTC, scene = N["evalrow"], N["GOLD"], N["BTC"], N["scene"]; D0 = GOLD["DIR"].copy(); LOD = np.maximum(D0, 0.0); rows = []
    def ev(ML, g, start, target, wg, swm, lo):
        GOLD["DIR"][:] = LOD if lo else D0; r = evalrow(ML, g, start, target, 0.01, 0.5, [(GOLD, wg, swm), (BTC, 0.0, 0.0)]); GOLD["DIR"][:] = D0; return r
    for form, f, lo in (("基準(いま)", 1.0, False), ("L 月曜 4.5 倍", 0.75, False), ("LO 金は買いの月だけ", 1.0, True), ("L+LO 両方", 0.75, True)):
        ML, g = scene("521100397", 6.0 * f, False, True, 0.5, None, 1.0); r = ev(ML, g, FN_NOW, 0.08, 0.5, 0.0, lo); rows.append(dict(q="Q358", acct="FN 6201", form=form, H=H, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    ML, g = scene("521100397", 6.0, False, True, 0.5, None, 1.0)
    for form, wg, swm, lo in (("基準(金なし)", 0.0, 0.0, False), ("参考: 金 0.5(買いと売り)", 0.5, 0.0, False), ("G 金 0.5(買いの月だけ)", 0.5, 0.0, True), ("G・スワップ −52(参考)", 0.5, -52.0, True)):
        r = ev(ML, g, 0.0, 0.05, wg, swm, lo); rows.append(dict(q="Q357", acct="FN 6201 次", form=form, H=H, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q356_part_fn_{H}.csv", index=False)
elif PART in ("seq_ftmo", "seq_fn"):
    M = load310("var"); HZ = M["HZ"]; STARTS = M["STARTS"]; TOT = 156; rows = []; print("開始週の数(156 週ぶん):", {k: len(v) for k, v in STARTS.items()}, flush=True)
    def chain(ep1, ep2):
        out = {}
        for wn in ("W1", "W2"):
            per = {}
            for tag in ("lo", "cl"):
                fund = f1 = f2 = und = p1_104 = p1_156 = 0; wk = []
                for s in STARTS[wn]:
                    HZ[0] = 104; r104, _ = ep1(tag, s); HZ[0] = TOT; r1, w1 = ep1(tag, s); p1_104 += r104 == 1; p1_156 += r1 == 1
                    if r1 == 2: f1 += 1; continue
                    if r1 != 1 or w1 >= TOT: und += 1; continue
                    HZ[0] = TOT - w1; r2, w2 = ep2(tag, s + w1)
                    if r2 == 1: fund += 1; wk.append(w1 + w2)
                    elif r2 == 2: f2 += 1
                    else: und += 1
                n = len(STARTS[wn]); per[tag] = dict(funded=fund / n * 100, fail1=f1 / n * 100, fail2=f2 / n * 100, und=und / n * 100, weeks=int(np.median(wk)) if wk else 0, p1_104=p1_104 / n * 100, p1_156=p1_156 / n * 100, n=n)
            out[wn] = dict(funded=round(min(per[t]["funded"] for t in per), 1), fail_now=round(max(per[t]["fail1"] for t in per), 1), fail_next=round(max(per[t]["fail2"] for t in per), 1), und=round(max(per[t]["und"] for t in per), 1), weeks=max(per[t]["weeks"] for t in per),
                           stage1_104=round(min(per[t]["p1_104"] for t in per), 1), stage1_156=round(min(per[t]["p1_156"] for t in per), 1), n=per["lo"]["n"])
        HZ[0] = TOT; return out
    if PART == "seq_ftmo":
        ep, scene, SC = M["ep"], M["scene"], M["SC"]; MLn, gn = scene("521100397", 6.0, True, True, 0.5, None, 1.0)
        for KEY in ("521100397", "531407058"):
            nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == KEY][0]; ML, g = scene(key, mm, skew, tilt, smin, mode, fi)
            o = chain(lambda tag, s: ep(ML, tag, s, NOW[KEY], target, 0.10, pad, smin, g, 0.5, swm, dict(fires=[], weeks=0)), lambda tag, s: ep(MLn, tag, s, 0.0, 0.05, 0.10, 0.01, 0.5, gn, 0.0, -52.0, dict(fires=[], weeks=0)))
            for wn in o: rows.append(dict(acct=NAME[KEY], win=wn, **o[wn])); print(rows[-1], flush=True)
    else:
        N = load315(M, "var"); ep2, GOLD, BTC, scene = N["ep2"], N["GOLD"], N["BTC"], N["scene"]; ML, g = scene("521100397", 6.0, False, True, 0.5, None, 1.0)
        o = chain(lambda tag, s: ep2(ML, tag, s, FN_NOW, 0.08, 0.10, 0.01, 0.5, g, [(GOLD, 0.5, 0.0), (BTC, 0.0, 0.0)], dict(fires=[], weeks=0)), lambda tag, s: ep2(ML, tag, s, 0.0, 0.05, 0.10, 0.01, 0.5, g, [(GOLD, 0.0, 0.0), (BTC, 0.0, 0.0)], dict(fires=[], weeks=0)))
        for wn in o: rows.append(dict(acct="FN 6201", win=wn, **o[wn])); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q356_part_{PART}.csv", index=False)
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
    def simple(v, index, a, b, start, H, target, smin, mdd=0.10, pad=0.01):
        idx = [i for i in np.where((index >= a) & (index <= b))[0] if (H <= 52 or i + H <= len(v))]; reach = fail = 0
        for i in idx:
            c = start; res = 0
            for j in range(i, min(i + H, len(v))):
                c += v[j] * min(max((c + mdd) / mdd, smin), 1.0)
                if c >= target: res = 1; break
                if c <= -mdd + pad: res = 2; break
            reach += res == 1; fail += res == 2
        n = len(idx); return dict(n=n, reach=round(reach / n * 100, 1), fail=round(fail / n * 100, 1), und=round((n - reach - fail) / n * 100, 1))
    U0 = unit(False); U1 = unit(True); GB = gold_week(U0.index, False) * 0.5; GL = gold_week(U0.index, True) * 0.5; rows = []
    def add(q, acct, form, v, start, target, smin):
        for H in (52, 104):
            for k, a, b in WINS: rows.append(dict(q=q, acct=acct, form=form, H=H, win=k, **simple(v.values, U0.index, a, b, start, H, target, smin)))
    for acct, start, target, smin in (("FTMO 0397", NOW["521100397"], 0.10, 1.0), ("FN 6201", FN_NOW, 0.08, 0.5)):
        for form, f, gg in (("基準(いま)", 1.0, GB), ("L 月曜 4.5 倍", 0.75, GB), ("LO 金は買いの月だけ", 1.0, GL), ("L+LO 両方", 0.75, GL)): add("Q358", acct, form, U0 * 6.0 * f + gg, start, target, smin)
    for acct, U in (("FTMO 50k 次", U1), ("FN 6201 次", U0)):
        for form, gg in (("基準(金なし)", None), ("参考: 金 0.5(買いと売り)", GB), ("G 金 0.5(買いの月だけ)", GL)): add("Q357", acct, form, U * 6.0 + (gg if gg is not None else 0.0), 0.0, 0.05, 0.5)
    D = pd.DataFrame(rows); D.to_csv("results/q356_part_A.csv", index=False)
    g3 = lambda ac, fm, h, col: float(D[(D.acct == ac) & (D.form == fm) & (D.H == h) & (D.win == "W3")][col].iloc[0])
    assert (g3("FTMO 0397", "基準(いま)", 104, "fail"), g3("FTMO 0397", "LO 金は買いの月だけ", 104, "fail"), g3("FN 6201", "基準(いま)", 104, "fail"), g3("FN 6201", "LO 金は買いの月だけ", 104, "fail")) == (53.4, 49.5, 70.2, 56.1); print("照合 OK(Q355 の ③: 0397 53.4 / 49.5・FN 6201 70.2 / 56.1)")
    assert (g3("FTMO 50k 次", "基準(金なし)", 52, "reach"), g3("FTMO 50k 次", "基準(金なし)", 52, "fail"), g3("FTMO 50k 次", "基準(金なし)", 104, "reach"), g3("FTMO 50k 次", "基準(金なし)", 104, "fail")) == (21.0, 23.3, 24.3, 49.8) and (g3("FN 6201 次", "基準(金なし)", 104, "reach"), g3("FN 6201 次", "基準(金なし)", 104, "fail")) == (35.7, 45.2); print("照合 OK(Q349 の A の次の段階の ③)")
    print(D[D.win == "W3"].to_string(index=False))
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q356_part_{p}_{h}.csv") for p in ("ftmo", "fn") for h in (52, 104)], ignore_index=True); A = pd.read_csv("results/q356_part_A.csv"); S = pd.concat([pd.read_csv("results/q356_part_seq_ftmo.csv"), pd.read_csv("results/q356_part_seq_fn.csv")], ignore_index=True)
    b = lambda ac, fm, h: B[(B.acct == ac) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda ac, fm, h, col: float(A[(A.acct == ac) & (A.form == fm) & (A.H == h) & (A.win == "W3")][col].iloc[0])
    def chk(ac, fm, h, v):
        r = b(ac, fm, h); assert all(x is None or abs(r[k] - x) < 0.05 for k, x in zip(K6, v)), (ac, fm, h, tuple(r[k] for k in K6), v)
    for args in (("FTMO 0397", "基準(いま)", 104, (100.0, 0.0, 14, 97.9, 2.1, 24)), ("FTMO 0397", "L 月曜 4.5 倍", 104, (100.0, 0.0, 18, 97.9, 0.0, 33)), ("FTMO 0397", "LO 金は買いの月だけ", 104, (100.0, 0.0, 13, 100.0, 0.0, 24)), ("FN 6201", "基準(いま)", 104, (93.7, 6.3, 21, 92.4, 7.6, 38)), ("FN 6201", "L 月曜 4.5 倍", 104, (94.3, 5.7, 26, 97.2, 2.8, 46)), ("FN 6201", "LO 金は買いの月だけ", 104, (100.0, 0.0, 22, 97.2, 2.8, 40)),
                 ("FTMO 50k 次", "基準(金なし)", 52, (92.4, 0.0, 15, 65.3, 0.0, 20)), ("FTMO 50k 次", "参考: 金 0.5(買いと売り)", 52, (93.8, 1.4, 12, 70.4, 1.5, 14)), ("FN 6201 次", "基準(金なし)", 52, (91.4, 0.0, 11, 71.9, 4.6, 13)), ("FN 6201 次", "参考: 金 0.5(買いと売り)", 52, (97.6, 1.0, 10, 85.7, 2.0, 12)),
                 ("FTMO 50k 次", "基準(金なし)", 104, (100.0, 0.0, 16, 88.9, 0.0, 47)), ("FN 6201 次", "基準(金なし)", 104, (100.0, 0.0, 12, 96.5, 3.5, 25))): chk(*args)
    print("照合 OK(Q344・Q347・Q355・Q311・Q319・Q349 の 12 行を再現)"); pd.set_option("display.width", 330); rows = []
    evf = lambda r, bs: bool(all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 1.0 and r[f"fail_{w}"] <= bs[f"fail_{w}"] + 1.0 for w in ("W1", "W2")) and any(r[f"reach_{w}"] >= bs[f"reach_{w}"] + 2.0 or r[f"fail_{w}"] <= bs[f"fail_{w}"] - 2.0 for w in ("W1", "W2")))
    wof = lambda r, bs: bool(any(r[f"reach_{w}"] < bs[f"reach_{w}"] - 1.0 or r[f"fail_{w}"] > bs[f"fail_{w}"] + 1.0 for w in ("W1", "W2")))
    for ac in ("FTMO 50k 次", "FN 6201 次"):           # Q357
        for h in (104, 52):
            bs = b(ac, "基準(金なし)", h); f3b = a3(ac, "基準(金なし)", h, "fail")
            for fm in B[(B.acct == ac) & (B.H == h)].form:
                r = b(ac, fm, h); sw = "スワップ" in fm; fa = "G 金 0.5(買いの月だけ)" if sw else fm; f3 = a3(ac, fa, h, "fail"); isb = fm.startswith("基準")
                rows.append(dict(q="Q357", acct=ac, H=h, form=fm, **{k: r[k] for k in K6}, reach_W3=a3(ac, fa, h, "reach"), fail_W3=f3, ev_ok=None if isb else evf(r, bs), worse=None if isb else wof(r, bs), w3_fail_not_higher=None if isb else bool(f3 <= f3b)))
    Q7 = pd.DataFrame(rows); v7 = {}
    for ac in ("FTMO 50k 次", "FN 6201 次"):
        x = Q7[(Q7.acct == ac) & (Q7.H == 104) & (Q7.form == "G 金 0.5(買いの月だけ)")].iloc[0]; ok = bool(x.ev_ok and x.w3_fail_not_higher)
        if ac.startswith("FN"): ok = ok and not bool(Q7[(Q7.acct == ac) & (Q7.H == 104) & (Q7.form == "G・スワップ −52(参考)")].iloc[0].worse)
        v7[ac] = "改善(次の段階の版に足す案を提案)" if ok else "決めてある形(金なし)のまま"
    Q7["verdict"] = [v7[a] if (f == "G 金 0.5(買いの月だけ)" and h == 104) else "" for a, f, h in zip(Q7.acct, Q7.form, Q7.H)]; print(Q7.to_string(index=False)); rows = []
    for ac in ("FTMO 0397", "FN 6201"):             # Q358
        bs = b(ac, "基準(いま)", 104); f3b = a3(ac, "基準(いま)", 104, "fail")
        for fm in ("基準(いま)", "L 月曜 4.5 倍", "LO 金は買いの月だけ", "L+LO 両方"):
            r = b(ac, fm, 104); r52 = b(ac, fm, 52); f3 = a3(ac, fm, 104, "fail"); isb = fm.startswith("基準")
            c1 = all(r[f"fail_{w}"] <= bs[f"fail_{w}"] for w in ("W1", "W2")); c2 = f3 <= f3b - 10.0; c3 = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 3.0 for w in ("W1", "W2"))
            rows.append(dict(q="Q358", acct=ac, form=fm, **{f"{k}_104": r[k] for k in K6}, reach_W3_104=a3(ac, fm, 104, "reach"), fail_W3_104=f3, und_W3_104=a3(ac, fm, 104, "und"), **{f"{k}_52": r52[k] for k in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")}, fail_W3_52=a3(ac, fm, 52, "fail"),
                             c1=None if isb else bool(c1), c2=None if isb else bool(c2), c3=None if isb else bool(c3), fail_sum_104=round(r.fail_W1 + r.fail_W2 + f3, 1), reach52_sum=round(r52.reach_W1 + r52.reach_W2, 1), ok=(not isb) and bool(c1 and c2 and c3)))
    Q8 = pd.DataFrame(rows); pick = {}
    for ac in ("FTMO 0397", "FN 6201"):
        c = Q8[(Q8.acct == ac) & Q8.ok].sort_values(["fail_sum_104", "reach52_sum"], ascending=[True, False]); pick[ac] = c.iloc[0].form if len(c) else "条件を満たす形なし"
    Q8["pick"] = [(pick[a] == f) for a, f in zip(Q8.acct, Q8.form)]; print(Q8.to_string(index=False)); print("Q358 口座ごとのお勧め:", pick)
    Q7.to_csv("results/q357_next_stage_gold_long_only.csv", index=False); Q8.to_csv("results/q358_mult075_plus_gold_long_only.csv", index=False)
    assert bool((S.stage1_156 >= S.stage1_104).all()); print("照合 OK(Q356: いまの段階だけの合格は 156 週 ≥ 104 週)"); S.to_csv("results/q356_two_stage_sequential.csv", index=False); print(S.to_string(index=False)); print("セル 4(Q357 2・Q358 2)・累積", cum, "→", cum + 4)

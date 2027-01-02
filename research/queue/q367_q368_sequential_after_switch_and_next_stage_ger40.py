# -*- coding: utf-8 -*-
"""docs/244 Q367(I-48・診断・セル 0)・Q368(I-49・セル 2)(2026-12-26 登録)。
Q367: 切替の後の形で、いまの段階に合格した週から続けて次の段階を進める計算(Q356 と同じ作り・合わせて 156 週)を出し直す。
Q368: FTMO 50k の次の段階(開始 0・+5%)に GER40 のブレイクを 2.0 倍・1.0 倍で入れた形(Q362 の口座模型 ep3)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q367_q368_sequential_after_switch_and_next_stage_ger40.py seq_ftmo | seq_fn | next <52|104> | A | sum <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}; T = pd.Timestamp
P310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); P315 = os.path.join(HERE, "q315_tsmom_btc_added_to_ftmo50k.py"); P362 = os.path.join(HERE, "q362_ger40_breakout_in_account_model.py"); LOAD = 'M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")'
OLD = {"521100397": 51964.29 / 5e4 - 1, "531407058": 50122.48 / 5e4 - 1}; NEW = {"521100397": 52839.90 / 5e4 - 1, "531407058": 50122.48 / 5e4 - 1}; FN_OLD = 98411.66 / 1e5 - 1; FN_NEW = 100271.83 / 1e5 - 1
FORMS_NEXT = (("基準(GER40 なし)", 0.0), ("B1 GER40 1.0 倍", 1.0), ("B2 GER40 2.0 倍(雛形の形)", 2.0))
if PART in ("seq_ftmo", "seq_fn"):
    sys.argv = ["x", "none"]; src = open(P310, encoding="utf-8").read(); assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", "s + HZ[0]").replace("s + 51", "s + HZ[0] - 1").replace("return 0, 52", "return 0, HZ[0]"); M = {"__name__": "q310mod", "__file__": P310, "HZ": [156]}; sys.argv = [P310]; exec(compile(src, P310, "exec"), M)
    HZ = M["HZ"]; STARTS = M["STARTS"]; TOT = 156; rows = []; print("開始週の数(156 週ぶん):", {k: len(v) for k, v in STARTS.items()}, flush=True)
    def chain(ep1, ep2):
        out = {}
        for wn in ("W1", "W2"):
            per = {}
            for tag in ("lo", "cl"):
                fund = f1 = f2 = und = p104 = p156 = 0; wk = []
                for s in STARTS[wn]:
                    HZ[0] = 104; r104, _ = ep1(tag, s); HZ[0] = TOT; r1, w1 = ep1(tag, s); p104 += r104 == 1; p156 += r1 == 1
                    if r1 == 2: f1 += 1; continue
                    if r1 != 1 or w1 >= TOT: und += 1; continue
                    HZ[0] = TOT - w1; r2, w2 = ep2(tag, s + w1)
                    if r2 == 1: fund += 1; wk.append(w1 + w2)
                    elif r2 == 2: f2 += 1
                    else: und += 1
                n = len(STARTS[wn]); per[tag] = dict(funded=fund / n * 100, fail1=f1 / n * 100, fail2=f2 / n * 100, und=und / n * 100, weeks=int(np.median(wk)) if wk else 0, p104=p104 / n * 100, p156=p156 / n * 100, n=n)
            out[wn] = dict(funded=round(min(per[t]["funded"] for t in per), 1), fail_now=round(max(per[t]["fail1"] for t in per), 1), fail_next=round(max(per[t]["fail2"] for t in per), 1), und=round(max(per[t]["und"] for t in per), 1), weeks=max(per[t]["weeks"] for t in per),
                           stage1_104=round(min(per[t]["p104"] for t in per), 1), stage1_156=round(min(per[t]["p156"] for t in per), 1), n=per["lo"]["n"])
        HZ[0] = TOT; return out
    if PART == "seq_ftmo":
        ep, scene, SC = M["ep"], M["scene"], M["SC"]; D0 = M["DIR"].copy(); LOD = np.maximum(D0, 0.0); MLn, gn = scene("521100397", 6.0, True, True, 0.5, None, 1.0)
        def run(acct, key, f, lo, start, label):
            nm, k_, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == key][0]; ML, g = scene(key, mm * f, skew, tilt, smin, mode, fi)
            def e1(tag, s):
                M["DIR"][:] = LOD if lo else D0; r = ep(ML, tag, s, start, target, 0.10, pad, smin, g, 0.5, swm, dict(fires=[], weeks=0)); M["DIR"][:] = D0; return r
            o = chain(e1, lambda tag, s: ep(MLn, tag, s, 0.0, 0.05, 0.10, 0.01, 0.5, gn, 0.0, -52.0, dict(fires=[], weeks=0)))
            for wn in o: rows.append(dict(acct=acct, form=label, win=wn, **o[wn])); print(rows[-1], flush=True)
        run("FTMO 0397", "521100397", 1.0, False, OLD["521100397"], "照合: 替える前(月曜 6.0・金は買いと売り・残高 51,964.29)")
        run("FTMO 0397", "521100397", 0.75, True, NEW["521100397"], "いま(月曜 4.5・金は買いの月だけ・残高 52,839.90)")
        run("FTMO 7058", "531407058", 1.0, False, NEW["531407058"], "いま(月曜 6.0・金は買いと売り・残高 50,122.48)= 照合")
        run("FTMO 7058", "531407058", 0.75, True, NEW["531407058"], "候補(月曜 4.5・金は買いの月だけ)")
    else:
        s5 = open(P315, encoding="utf-8").read(); assert s5.count(LOAD) == 1 and s5.count("s + 52") == 1 and s5.count("return 0, 52") == 1
        s5 = s5.replace(LOAD, "M = __M310__").replace("s + 52", 's + M["HZ"][0]').replace("return 0, 52", 'return 0, M["HZ"][0]'); N = {"__name__": "q315mod", "__file__": P315, "__M310__": M}; sys.argv = [P315]; exec(compile(s5, P315, "exec"), N)
        ep2, GOLD, BTC, scene = N["ep2"], N["GOLD"], N["BTC"], N["scene"]; D0 = GOLD["DIR"].copy(); LOD = np.maximum(D0, 0.0); MLn, gn = scene("521100397", 6.0, False, True, 0.5, None, 1.0)
        def run(f, lo, start, label):
            ML, g = scene("521100397", 6.0 * f, False, True, 0.5, None, 1.0)
            def e1(tag, s):
                GOLD["DIR"][:] = LOD if lo else D0; r = ep2(ML, tag, s, start, 0.08, 0.10, 0.01, 0.5, g, [(GOLD, 0.5, 0.0), (BTC, 0.0, 0.0)], dict(fires=[], weeks=0)); GOLD["DIR"][:] = D0; return r
            o = chain(e1, lambda tag, s: ep2(MLn, tag, s, 0.0, 0.05, 0.10, 0.01, 0.5, gn, [(GOLD, 0.0, 0.0), (BTC, 0.0, 0.0)], dict(fires=[], weeks=0)))
            for wn in o: rows.append(dict(acct="FN 6201", form=label, win=wn, **o[wn])); print(rows[-1], flush=True)
        run(1.0, False, FN_OLD, "照合: 替える前(月曜 6.0・金は買いと売り・残高 98,411.66)"); run(0.75, True, FN_NEW, "いま(月曜 4.5・金は買いの月だけ・残高 100,271.83)")
    pd.DataFrame(rows).to_csv(f"results/q367_part_{PART}.csv", index=False)
elif PART == "next":
    H = int(_ARGV[2]); src = open(P362, encoding="utf-8").read(); cut = "    nm, key, mm0, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC"; assert src.count(cut) == 1
    N = {"__name__": "q362mod", "__file__": P362}; sys.argv = [P362, "acct", str(H)]; exec(compile(src.split(cut)[0], P362, "exec"), N); evalrow3, scene = N["evalrow3"], N["scene"]
    ML, g = scene("521100397", 6.0, True, True, 0.5, None, 1.0); rows = []
    for form, wb in FORMS_NEXT:
        r = evalrow3(ML, g, 0.0, 0.05, 0.01, 0.5, 0.0, -52.0, wb); rows.append(dict(acct="FTMO 50k 次の段階", form=form, H=H, **{k: r[k] for k in (*K6, "score", "fires_W1", "fires_W2")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q368_part_next_{H}.csv", index=False)
elif PART == "A":
    sys.argv = ["x", "none"]; import q_common as qc
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
    off = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s)) for s, w in WF.items()}).sort_index().fillna(0.0); on = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s, skew=True)) for s, w in WF.items()}).sort_index(); U1 = on.reindex(off.index).fillna(0.0).sum(axis=1)
    src = open(os.path.join(HERE, "q52_donchian_vs_hold.py"), encoding="utf-8").read().split("cum = int(sys.argv[1])")[0]; P0 = qc.PRE0; qc.PRE0 = T("2013-01-01"); n = {"__name__": "q52"}; exec(compile(src, "q52", "exec"), n); bk = n["donchian"]("GER40", 120, "trail"); qc.PRE0 = P0; bk = bk.groupby(bk.index.normalize()).sum()
    key = np.searchsorted(U1.index.values, bk.index.values, side="right") - 1; ok = key >= 0; BK = pd.Series(bk.values[ok]).groupby(U1.index[key[ok]]).sum().reindex(U1.index).fillna(0.0)
    def simple(v, index, a, b, start, H, target, smin, mdd=0.10, pad=0.01):
        idx = [i for i in np.where((index >= a) & (index <= b))[0] if (H <= 52 or i + H <= len(v))]; reach = fail = 0
        for i in idx:
            c = start; res = 0
            for j in range(i, min(i + H, len(v))):
                c += v[j] * min(max((c + mdd) / mdd, smin), 1.0)
                if c >= target: res = 1; break
                if c <= -mdd + pad: res = 2; break
            reach += res == 1; fail += res == 2
        nn = len(idx); return dict(n=nn, reach=round(reach / nn * 100, 1), fail=round(fail / nn * 100, 1), und=round((nn - reach - fail) / nn * 100, 1))
    rows = []
    for form, wb in FORMS_NEXT:
        v = U1 * 6.0 + BK * wb
        for H in (52, 104):
            for k, a, b in (("W3b", T("2013-10-01"), T("2016-10-31")), ("W3", T("2011-01-01"), T("2016-10-31"))): rows.append(dict(form=form, H=H, win=k, **simple(v.values, U1.index, a, b, 0.0, H, 0.05, 0.5)))
    D = pd.DataFrame(rows); D.to_csv("results/q368_part_A.csv", index=False); x = D[(D.form == "基準(GER40 なし)") & (D.win == "W3")].set_index("H")
    assert (x.reach[52], x.fail[52], x.reach[104], x.fail[104]) == (21.0, 23.3, 24.3, 49.8), x; print("照合 OK(Q349 の A: FTMO 50k 次の段階の ③ 21.0 / 23.3・24.3 / 49.8)"); print(D.to_string(index=False))
else:
    cum = int(_ARGV[2]); pd.set_option("display.width", 300); S = pd.concat([pd.read_csv("results/q367_part_seq_ftmo.csv"), pd.read_csv("results/q367_part_seq_fn.csv")], ignore_index=True); R = pd.read_csv("results/q356_two_stage_sequential.csv")
    for ac, lab in (("FTMO 0397", "照合: 替える前"), ("FTMO 7058", "いま("), ("FN 6201", "照合: 替える前")):
        for wn in ("W1", "W2"):
            x = S[(S.acct == ac) & S.form.str.startswith(lab) & (S.win == wn)].iloc[0]; y = R[(R.acct == ac) & (R.win == wn)].iloc[0]; assert (x.funded, x.fail_now, x.fail_next, x.weeks) == (y.funded, y.fail_now, y.fail_next, y.weeks), (ac, wn, dict(x), dict(y))
    print("照合 OK(替える前の行が Q356 を再現)"); rows = []
    for ac, lab in (("FTMO 0397", "いま("), ("FTMO 7058", "候補("), ("FN 6201", "いま(")):
        for wn in ("W1", "W2"):
            x = S[(S.acct == ac) & S.form.str.startswith(lab) & (S.win == wn)].iloc[0]; y = R[(R.acct == ac) & (R.win == wn)].iloc[0]; rows.append(dict(acct=ac, form=x.form, win=wn, funded=x.funded, fail_now=x.fail_now, fail_next=x.fail_next, und=x.und, weeks=int(x.weeks), q356_funded=y.funded, q356_weeks=int(y.weeks), diff=round(x.funded - y.funded, 1), restate=bool(abs(x.funded - y.funded) >= 5.0)))
    Q7 = pd.DataFrame(rows); Q7.to_csv("results/q367_two_stage_sequential_after_switch.csv", index=False); print(Q7.to_string(index=False))
    B = pd.concat([pd.read_csv(f"results/q368_part_next_{h}.csv") for h in (52, 104)], ignore_index=True); A = pd.read_csv("results/q368_part_A.csv"); b = lambda fm, h: B[(B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda fm, h, col: float(A[(A.form == fm) & (A.H == h) & (A.win == "W3b")][col].iloc[0])
    for h, v in ((104, (100.0, 0.0, 16, 88.9, 0.0, 47)), (52, (92.4, 0.0, 15, 65.3, 0.0, 20))):
        r = b("基準(GER40 なし)", h); assert all(abs(float(r[k]) - x) < 0.05 for k, x in zip(K6, v)), (h, tuple(r[k] for k in K6))
    print("照合 OK(GER40 の重み 0 が Q349・Q357 の基準を再現)"); bs = b("基準(GER40 なし)", 104); f3b = a3("基準(GER40 なし)", 104, "fail"); rows = []
    for fm, wb in FORMS_NEXT:
        r = b(fm, 104); r52 = b(fm, 52); isb = wb == 0.0; f3 = a3(fm, 104, "fail")
        ev = bool(all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 1.0 and r[f"fail_{w}"] <= bs[f"fail_{w}"] + 1.0 for w in ("W1", "W2")) and any(r[f"reach_{w}"] >= bs[f"reach_{w}"] + 2.0 or r[f"fail_{w}"] <= bs[f"fail_{w}"] - 2.0 for w in ("W1", "W2")))
        rows.append(dict(form=fm, cells=0 if isb else 1, **{f"{k}_104": r[k] for k in K6}, score_104=r.score, fires_W1=r.fires_W1, fires_W2=r.fires_W2, reach_W3b_104=a3(fm, 104, "reach"), fail_W3b_104=f3, **{f"{k}_52": r52[k] for k in K6}, fail_W3b_52=a3(fm, 52, "fail"), ev_ok=None if isb else ev, w3b_fail_not_higher=None if isb else bool(f3 <= f3b), ok=(not isb) and ev and bool(f3 <= f3b)))
    Q8 = pd.DataFrame(rows); c = Q8[Q8.ok].sort_values("score_104", ascending=False); pick = c.iloc[0].form if len(c) else "満たす型なし → 次の段階の版は GER40 のブレイクを外す(提案)"; Q8["pick"] = [pick == f for f in Q8.form]; Q8.to_csv("results/q368_ftmo50k_next_stage_ger40.csv", index=False); print(Q8.to_string(index=False)); print("Q368:", pick); print("セル 2・累積", cum, "→", cum + 2)

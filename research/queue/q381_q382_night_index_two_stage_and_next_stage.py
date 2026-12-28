# -*- coding: utf-8 -*-
"""docs/244 Q381(I-52・診断・セル 0)・Q382(I-53・セル 2)(2026-12-29 登録)。
Q381: 7058・FN 6201 の「いまの段階 → 次の段階」を続けて進める計算(Q367 と同じ作り・156 週)を、夜の指数 1.5 つきで出し直す。
Q382: 次の段階(開始 0・+5%)に夜の指数 1.5 を足す形(FTMO 50k・FN)。夜の指数の置き方・③ の部品は Q379 のスクリプトを使う。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q381_q382_night_index_two_stage_and_next_stage.py seq <7058|fn> | next <ftmo|fn> <52|104> | A | sum <累積セル数>"""
import os, sys, io, contextlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd
_ARGV = list(sys.argv); PART = _ARGV[1]; P379 = os.path.join(HERE, "q379_night_index_off_or_half_7058_fn6201.py"); K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
def head():
    sys.argv = [P379, "head"]; ns = {"__file__": P379, "__name__": "q379_head"}; exec(compile(open(P379, encoding="utf-8").read().split('if PART == "chk":')[0], "q379_head", "exec"), ns); return ns
def load_var(ns, fn):
    """Q367 と同じ: 進める長さを HZ[0] で変えられる形で口座模型を読む。"""
    src = open(ns["P310"], encoding="utf-8").read(); assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", "s + HZ[0]").replace("s + 51", "s + HZ[0] - 1").replace("return 0, 52", "return 0, HZ[0]"); M = {"__name__": "q310mod", "__file__": ns["P310"], "HZ": [156]}; sys.argv = [ns["P310"]]; exec(compile(src, ns["P310"], "exec"), M); N = None
    if fn:
        s5 = open(ns["P315"], encoding="utf-8").read(); assert s5.count(ns["LOAD"]) == 1 and s5.count("s + 52") == 1 and s5.count("return 0, 52") == 1
        s5 = s5.replace(ns["LOAD"], "M = __M310__").replace("s + 52", 's + M["HZ"][0]').replace("return 0, 52", 'return 0, M["HZ"][0]'); N = {"__name__": "q315mod", "__file__": ns["P315"], "__M310__": M}; sys.argv = [ns["P315"]]; exec(compile(s5, ns["P315"], "exec"), N)
    ns["install_night"](M); return M, N
st = lambda: dict(fires=[], weeks=0)
if PART == "seq":
    WHO = _ARGV[2]; ns = head(); M, N = load_var(ns, WHO == "fn"); HZ, STARTS, TOT = M["HZ"], M["STARTS"], 156; ni = ns["night_items"]; sc = lambda key, mm, skew, k: ns["scene_n"](M, key, mm, skew, True, 0.5, None, 1.0, ni(mm, k)); rows = []
    if WHO == "7058":
        ep = M["ep"]; ML = {k: sc("531407058", 6.0, True, k) for k in (1.0, 0.0)}; MN = {k: sc("521100397", 6.0, True, k) for k in (1.0, 0.0)}
        e1 = lambda k: (lambda tag, s: ep(ML[k][0], tag, s, ns["NOW7"], 0.10, 0.10, 0.01, 0.5, ML[k][1], 0.5, -52.0, st())); e2 = lambda k: (lambda tag, s: ep(MN[k][0], tag, s, 0.0, 0.05, 0.10, 0.01, 0.5, MN[k][1], 0.0, -52.0, st()))
    else:
        ep2, GOLD, BTC = N["ep2"], N["GOLD"], N["BTC"]; GOLD["DIR"][:] = np.maximum(GOLD["DIR"], 0.0); ML = {k: sc("521100397", 4.5, False, k) for k in (1.0, 0.0)}; MN = {k: sc("521100397", 6.0, False, k) for k in (1.0, 0.0)}
        e1 = lambda k: (lambda tag, s: ep2(ML[k][0], tag, s, ns["FN_NOW"], 0.08, 0.10, 0.01, 0.5, ML[k][1], [(GOLD, 0.5, 0.0), (BTC, 0.0, 0.0)], st())); e2 = lambda k: (lambda tag, s: ep2(MN[k][0], tag, s, 0.0, 0.05, 0.10, 0.01, 0.5, MN[k][1], [(GOLD, 0.0, 0.0), (BTC, 0.0, 0.0)], st()))
    for lab, k1, k2 in (("照合: 夜の指数なし(Q367)", 0.0, 0.0), ("いまの段階だけ夜の指数つき(主)", 1.0, 0.0), ("両方の段階に夜の指数(併記)", 1.0, 1.0)):
        E1, E2 = e1(k1), e2(k2)
        for wn in ("W1", "W2"):
            per = {}
            for tag in ("lo", "cl"):
                c = dict(funded=0, fail1=0, fail2=0, und=0); wk = []
                for s in STARTS[wn]:
                    HZ[0] = TOT; r1, w1 = E1(tag, s)
                    if r1 == 2: c["fail1"] += 1; continue
                    if r1 != 1 or w1 >= TOT: c["und"] += 1; continue
                    HZ[0] = TOT - w1; r2, w2 = E2(tag, s + w1); c["funded" if r2 == 1 else ("fail2" if r2 == 2 else "und")] += 1
                    if r2 == 1: wk.append(w1 + w2)
                n = len(STARTS[wn]); per[tag] = {k: v / n * 100 for k, v in c.items()} | dict(weeks=int(np.median(wk)) if wk else 0, n=n)
            g = lambda f, k: f(per[t][k] for t in per); rows.append(dict(acct="FTMO 7058" if WHO == "7058" else "FN 6201", form=lab, win=wn, funded=round(g(min, "funded"), 1), fail_now=round(g(max, "fail1"), 1), fail_next=round(g(max, "fail2"), 1), und=round(g(max, "und"), 1), weeks=g(max, "weeks"), n=per["lo"]["n"])); print(rows[-1], flush=True)
    D = pd.DataFrame(rows); R = pd.read_csv(f"results/q367_part_seq_{'ftmo' if WHO == '7058' else 'fn'}.csv"); R = R[(R.acct == D.acct[0]) & R.form.str.startswith("いま(")]
    for wn in ("W1", "W2"): x = D[D.form.str.startswith("照合") & (D.win == wn)].iloc[0]; y = R[R.win == wn].iloc[0]; assert (x.funded, x.fail_now, x.fail_next, x.weeks) == (y.funded, y.fail_now, y.fail_next, y.weeks), (wn, dict(x), dict(y))
    print("照合 OK(夜の指数なし = Q367)"); D.to_csv(f"results/q381_part_seq_{WHO}.csv", index=False)
elif PART == "next":
    WHO, H = _ARGV[2], int(_ARGV[3]); ns = head(); M = ns["load310"](H); N = ns["load315"](M, H) if WHO == "fn" else None; ns["install_night"](M); rows = []
    for k, form in ((0.0, "基準(夜の指数なし)"), (1.0, "夜の指数 1.5 を足す")):
        ML, g = ns["scene_n"](M, "521100397", 6.0, WHO == "ftmo", True, 0.5, None, 1.0, ns["night_items"](6.0, k))
        r = M["evalrow"](ML, g, 0.0, 0.05, 0.01, 0.5, 0.0, -52.0) if WHO == "ftmo" else N["evalrow"](ML, g, 0.0, 0.05, 0.01, 0.5, [(N["GOLD"], 0.0, 0.0), (N["BTC"], 0.0, 0.0)])
        rows.append(dict(acct="FTMO 50k 次" if WHO == "ftmo" else "FN 6201 次", form=form, H=H, **{c: r[c] for c in (*K6, "score")})); print(rows[-1], flush=True)
    y = pd.read_csv(f"results/q356_part_{WHO}_{H}.csv"); y = y[(y.q == "Q357") & (y.form == "基準(金なし)")].iloc[0]; assert all(abs(rows[0][c] - y[c]) < 0.05 for c in K6), (rows[0], dict(y)); print("照合 OK(基準 = Q357)")
    pd.DataFrame(rows).to_csv(f"results/q382_part_next_{WHO}_{H}.csv", index=False)
elif PART == "A":
    sys.argv = [P379, "A"]; ns = {"__file__": P379, "__name__": "q379_A"}
    with contextlib.redirect_stdout(io.StringIO()): exec(compile(open(P379, encoding="utf-8").read(), "q379_A", "exec"), ns)
    a, b = ns["WINS"][0][1:]; R = pd.read_csv("results/q356_part_A.csv"); rows = []
    for acct, U in (("FTMO 50k 次", ns["U1"]), ("FN 6201 次", ns["U0"])):
        for form, k in (("基準(夜の指数なし)", 0.0), ("夜の指数 1.5 を足す", 1.0)):
            for H in (52, 104): rows.append(dict(acct=acct, form=form, H=H, **ns["simple"]((U * 6.0 + ns["NP_"] * k).values, a, b, 0.0, H, 0.05, 0.5)))
            if k == 0:
                for H in (52, 104): x = [r for r in rows if r["acct"] == acct and r["H"] == H][0]; y = R[(R.acct == acct) & (R.form == "基準(金なし)") & (R.H == H) & (R.win == "W3")].iloc[0]; assert (x["reach"], x["fail"]) == (y.reach, y.fail)
    D = pd.DataFrame(rows); D.to_csv("results/q382_part_A.csv", index=False); print("照合 OK(③ の基準 = Q357 の A)"); print(D.to_string(index=False))
else:
    cum = int(_ARGV[2]); pd.set_option("display.width", 300); S = pd.concat([pd.read_csv(f"results/q381_part_seq_{w}.csv") for w in ("7058", "fn")]); S.to_csv("results/q381_two_stage_with_night_index.csv", index=False); print(S.to_string(index=False))
    B = pd.concat([pd.read_csv(f"results/q382_part_next_{w}_{h}.csv") for w in ("ftmo", "fn") for h in (52, 104)]); A = pd.read_csv("results/q382_part_A.csv"); rows = []
    for ac in B.acct.unique():
        f = lambda X, fm, h: X[(X.acct == ac) & (X.form == fm) & (X.H == h)].iloc[0]; b0, v0 = B[B.acct == ac].form.unique(); b, v = f(B, b0, 104), f(B, v0, 104); fb, fv = f(A, b0, 104).fail, f(A, v0, 104).fail
        ev = all(v[f"reach_{w}"] >= b[f"reach_{w}"] - 1 and v[f"fail_{w}"] <= b[f"fail_{w}"] + 1 for w in ("W1", "W2")) and any(v[f"reach_{w}"] >= b[f"reach_{w}"] + 2 or v[f"fail_{w}"] <= b[f"fail_{w}"] - 2 for w in ("W1", "W2"))
        for fm in (b0, v0):
            r, r5, a4, a5 = f(B, fm, 104), f(B, fm, 52), f(A, fm, 104), f(A, fm, 52); isb = fm == b0
            rows.append(dict(acct=ac, form=fm, cells=0 if isb else 1, **{f"{c}_104": r[c] for c in K6}, reach_W3_104=a4.reach, fail_W3_104=a4.fail, **{f"{c}_52": r5[c] for c in K6}, fail_W3_52=a5.fail, ev_ok=None if isb else bool(ev), w3_ok=None if isb else bool(fv <= fb), verdict="基準" if isb else ("入れる(提案)" if ev and fv <= fb else "入れない")))
    Q = pd.DataFrame(rows); Q.to_csv("results/q382_next_stage_night_index.csv", index=False); print(Q.T.to_string()); print("累積", cum, "→", cum + int(Q.cells.sum()))

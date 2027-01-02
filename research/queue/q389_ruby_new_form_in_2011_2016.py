# -*- coding: utf-8 -*-
"""docs/244 Q389(セル 1)(2027-01-02 登録・ユーザー「取り直して実行」): ルビーの新しい形(円クロス 4 本・6.26 倍・逆張りなし)で、2011〜16 年型(③)の失格が減るか。
①② と同じ時間の順の口座模型(Q386・Q388)を、取り直した 1 時間足(data_hist15・Q331 の継ぎ足し)で 2011-01 から動かす。Q310・Q386 のファイルは変更しない(文字列の置き換え)。
逆張りの合図 = Dukascopy の日足(Yahoo のこの時期の日足は、名乗りを変えない接続では 429 で断られた)。水曜ロール = Q332 の系列(政策金利の表を 2010 年まで延ばしたもの)。
指数の足と夜の指数は、この時期の 1 時間足が無いので入れない(ルビーは持っていない。トパーズ・パールの行は参考)。
データ: cd research && python3 fetch_hist15.py && python3 -W ignore queue/q331_fx_hist15.py build(記録済みの results/q331_check.csv は元に戻す)
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q389_ruby_new_form_in_2011_2016.py chk <52|104> | roll | simple | w3 <ルビー|トパーズ|パール> <52|104> | sum <累積セル数>   出力: results/q389_*.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, q_common as q
_A = list(sys.argv); PART = _A[1]; YEN = ("GBPJPY", "EURJPY", "AUDJPY", "USDJPY"); _ld0 = q.load
def load15(sym):                                                              # 円クロス 4 本だけ、2010 年からの継いだ 1 時間足に替える(2016 年以降の中身は元と同じ)
    if sym not in YEN: return _ld0(sym)
    d = pd.read_csv(f"data_hist15/{sym}_h1_spliced.csv.gz", parse_dates=["t"]).set_index("t"); return d[(d.high > d.low) | (d.volume > 0)]
q.load = load15
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); W3A, W3B = pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31"); P386 = os.path.join(HERE, "q386_q387_fintokei_all_legs_and_four_crosses.py")
FORMS = {"ルビー": {"基準(替える前: 2 本 8.35 + 逆張り 3.65)": (1.0, 1.0, False), "D4LV(いまの形: 4 本 6.26・逆張りなし)": (0.75, 0.0, True), "参考: 替える前から逆張りだけ外す": (1.0, 0.0, False), "参考: LV 2 本 × 0.75・逆張りなし": (0.75, 0.0, False),
                  "参考: D4V 4 本 × 1.0・逆張りなし": (1.0, 0.0, True), "参考: HV 2 本 × 0.5・逆張りなし": (0.5, 0.0, False), "参考: D4HV 4 本 × 0.5・逆張りなし": (0.5, 0.0, True)},
         "トパーズ": {"参考: 替える前(4 本 8.0)": (1.0, 0.0, False), "参考: いまの形(4 本 6.0)": (0.75, 0.0, False)},
         "パール": {"参考: 替える前(2 本 5.57 + 逆張り 2.43)": (1.0, 1.0, False), "参考: いまの形(2 本 4.18・逆張りなし)": (0.75, 0.0, False)}}
def head(H, w3, v4src):
    """Q386 の前半を読み込み、口座模型(Q310 + 逆張り + ロール)を返す。w3 なら週の並びを 2011-01〜2018-10 にする(③ の最後の開始週から 104 週ぶん)。"""
    os.environ["Q386_V4SRC"] = v4src; sys.argv = [P386, "p", "ルビー", str(H)]; s = open(P386, encoding="utf-8").read().split('if PART == "chk":')[0]
    if w3:
        a = 'M = {"__name__": "q310mod", "__file__": P, "VW": 0.0, "RW": 0.0}'; m = "MONS = pd.date_range(P0 +"; assert s.count(a) == 1
        s = s.replace(a, f'assert src.count("{m}") == 1; src = src.replace("{m}", "P0, P1 = pd.Timestamp(\'2011-01-01\'), pd.Timestamp(\'2018-10-31\'); {m}"); ' + a)
    N = {"__name__": "q386_head", "__file__": P386}; exec(compile(s, "q386_head", "exec"), N); M, T, _ = N["load"](H); return N, M, T
def scene(N, M, acct, f, four, fxonly):
    key, now, gd, mm, fi, v4, _ = N["ACC"][acct]; _, _, mm0, skew, tilt, smin, mode, fi0, s0, tg, pad, sw = [x for x in M["SC"] if x[1] == key][0]; assert (mm0, fi0) == (mm, fi)
    it = [(s, False, w) for s, w in N["WF"].items()] if four else [(s, i, w) for s, i, w in M["norm_items"](key)[0] if not (fxonly and i)]; LV = M["LV"]
    M["MODE"]["k"] = mode; ML = M["mon_levels"](it, None, M["make_fac"](it, skew, 0.5 if tilt else None), mm * f, list(range(len(LV)))); M["MODE"]["k"] = None
    return {li: ML[li] for li in range(len(LV))}, dict(g=gd, start=now, target=tg, pad=pad, smin=smin, swm=sw), v4
def roll15():
    """Q332 の水曜ロール(5 本・金利差の門 2.0・1 倍あたり)。index = 水曜。"""
    P = os.path.join(HERE, "q332_roll5_hist15.py"); s = open(P, encoding="utf-8").read(); k = "# 照合 (ii)"; assert s.count(k) == 1; sys.argv = ["x", "none"]; n = {"__name__": "q332_head", "__file__": P}; ld = q.load; q.load = _ld0
    try: exec(compile(s.split(k)[0], "q332_head", "exec"), n)
    finally: q.load = ld
    return n["roll"]
if PART == "chk":                                                             # 照合 (b): 読み込みを替えても、Q388 の ①② の行がそのまま出るか
    H = int(_A[2]); N, M, _ = head(H, False, "yahoo"); R = pd.read_csv(f"results/q388_part_{H}.csv")
    for form, key, (f, vx, four) in (("基準(いま・逆張りあり)", 0, (1.0, 1.0, False)), ("D4LV 4 本 × 0.75・逆張りなし", 0, (0.75, 0.0, True))):
        ML, kw, v4 = scene(N, M, "ルビー", f, four, False); M["VW"], M["RW"] = v4 * vx, N["ROLL_X"]; r = M["evalrow"](ML, kw["g"], kw["start"], kw["target"], kw["pad"], kw["smin"], 0.0, kw["swm"]); M["VW"] = M["RW"] = 0.0
        b = R[R.form == form].iloc[0]; assert all(abs(r[k] - b[k]) < 0.05 for k in K6), (form, {k: r[k] for k in K6}, b.to_dict()); print("照合 (b) OK", H, form, tuple(r[k] for k in K6), flush=True)
elif PART == "roll":                                                          # 照合 (c): ロールの系列が Q332 の記録と、いまの模型(Q307)と合うか
    r = roll15(); x = r[(r.index >= W3A) & (r.index <= W3B)]; b = pd.read_csv("results/q332_roll5_hist15.csv").iloc[0]; print(f"照合 (c) ③ のロール: {len(x)} 週・平均 {x.mean() * 1e4:.2f} bps・合計 {x.sum() * 100:.2f}%(Q332: {b.weeks}・{b.mean_bps}・{b.total_pct})")
    assert len(x) == b.weeks and round(x.mean() * 1e4, 2) == b.mean_bps and round(x.sum() * 100, 2) == b.total_pct; r.rename("roll").rename_axis("d").to_csv("data_hist15/roll5_gate2.csv")
elif PART == "simple":                                                        # 照合 (a) と判定の (C): これまで ③ に使ってきた簡易の週次(Q348・月曜の足だけ)
    P7 = os.path.join(HERE, "q347_no_deadline_fn6201_and_fintokei.py"); N, M, _ = head(52, False, "yahoo"); sys.argv = [P7, "head"]; n7 = {"__file__": P7, "__name__": "q347_head"}; exec(compile(open(P7, encoding="utf-8").read().split('if PART == "fnA":')[0], "q347_head", "exec"), n7)
    q331 = n7["load_q331"](); key, now, g, mm, *_ = N["ACC"]["ルビー"]; two = {s: w for s, i, w in M["norm_items"](key)[0] if not i}; U = {k: n7["unit_frame"](q331, w, skew=True).sum(axis=1) for k, w in (("two", two), ("four", N["WF"]))}; a, b = n7["WINS"][0][1:]; rows = []
    for form, k, f in (("基準(2 本 8.35・月曜だけ)", "two", 1.0), ("照合: 2 本 × 0.75・月曜だけ", "two", 0.75), ("D4LV(4 本 6.26・月曜だけ)", "four", 0.75), ("参考: 4 本 × 1.0・月曜だけ", "four", 1.0), ("参考: 2 本 × 0.5・月曜だけ", "two", 0.5), ("参考: 4 本 × 0.5・月曜だけ", "four", 0.5)):
        for H in (52, 104): rows.append(dict(form=form, H=H, **n7["simple"](U[k].values * mm * f, U[k].index, a, b, now, H, target=0.08, pad=0.01, g=g)))
        if form.startswith("照合"): t = lambda i: (rows[i]["reach"], rows[i]["fail"]); assert [t(0), t(1), t(2), t(3)] == [(11.1, 64.3), (11.5, 86.9), (8.2, 50.5), (9.2, 77.7)], rows; print("照合 (a) OK(Q348 のルビーの ③: 52 週 11.1 / 64.3・8.2 / 50.5、104 週 11.5 / 86.9・9.2 / 77.7)", flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q389_part_simple.csv", index=False); print(D.to_string(index=False))
elif PART == "w3":
    nm, H = _A[2], int(_A[3]); N, M, T = head(H, True, "duka"); MONS, W = M["MONS"], M["W"]; rl = pd.read_csv("data_hist15/roll5_gate2.csv", parse_dates=["d"]).set_index("d")["roll"]
    M["RDA"] = np.array([float(rl.get(pd.Timestamp(d) + pd.Timedelta(days=i), 0.0)) for d in MONS for i in range(5)]); wk3 = np.array([d <= W3B for d in MONS])
    S3 = {"in": [s for s in range(W) if s + H <= W and MONS[s + H - 1] <= W3B], "all": [s for s in range(W) if MONS[s] <= W3B and s + H <= W]}; rows = []; yr = []
    print(f"{nm} H{H}: 週 {W}({MONS[0].date()}〜{MONS[-1].date()})・開始週 収まる {len(S3['in'])} / 全部 {len(S3['all'])}・③ のロール 1 倍 {M['RDA'].reshape(W, 5)[wk3].sum() * 100:+.2f}%・③ の逆張り 1 倍 {M['VC'].reshape(W, 5)[wk3].sum() * 100:+.2f}%({int(M['FIRST'].reshape(W, 5)[wk3].sum())} 回)", flush=True)
    for form, (f, vx, four) in FORMS[nm].items():
        ML, kw, v4 = scene(N, M, nm, f, four, True); M["VW"], M["RW"] = v4 * vx, N["ROLL_X"]; row = dict(acct=nm, form=form, H=H, mult=round(N["ACC"][nm][3] * f, 3), v4=round(v4 * vx, 3), roll=N["ROLL_X"])
        for wn, starts in S3.items():
            o = {}
            for tag in ("lo", "cl"):
                st = dict(fires=[], weeks=0); res = [M["ep"](ML, tag, s, st=st, mdd=0.10, wg=0.0, **kw) for s in starts]; o[tag] = (np.array([x[0] for x in res]), np.array([x[1] for x in res]), len(st["fires"]) / max(st["weeks"], 1) * 52)
            p = lambda t, k: float((o[t][0] == k).mean()) * 100; w = max(o, key=lambda t: p(t, 2)); med = lambda t, k: int(np.median(o[t][1][o[t][0] == k])) if (o[t][0] == k).any() else 0
            row.update({f"n_{wn}": len(starts), f"reach_{wn}": round(min(p(t, 1) for t in o), 1), f"fail_{wn}": round(max(p(t, 2) for t in o), 1), f"wk_reach_{wn}": max(med(t, 1) for t in o), f"wk_fail_{wn}": med(w, 2), f"fires_{wn}": round(max(o[t][2] for t in o), 2)})
            if wn == "in":
                y = np.array([MONS[s].year for s in starts])
                for k in sorted(set(y)): yr.append(dict(acct=nm, form=form, H=H, start_year=int(k), n=int((y == k).sum()), reach=round(float((o[w][0][y == k] == 1).mean()) * 100, 1), fail=round(float((o[w][0][y == k] == 2).mean()) * 100, 1)))
        M["VW"] = M["RW"] = 0.0; rows.append(row); print({k: row[k] for k in row if k not in ("acct", "H", "roll")}, flush=True)
    pd.DataFrame(rows).to_csv(f"results/q389_part_w3_{N['ACC'][nm][0]}_{H}.csv", index=False); pd.DataFrame(yr).to_csv(f"results/q389_part_w3_year_{N['ACC'][nm][0]}_{H}.csv", index=False)
else:
    cum = int(_A[2]); ids = ("6104736", "6104739", "6071612"); B = pd.concat([pd.read_csv(f"results/q389_part_w3_{i}_{h}.csv") for i in ids for h in (52, 104)], ignore_index=True); Y = pd.concat([pd.read_csv(f"results/q389_part_w3_year_{i}_{h}.csv") for i in ids for h in (52, 104)], ignore_index=True); C = pd.read_csv("results/q389_part_simple.csv")
    R = B[(B.acct == "ルビー") & (B.H == 104)].set_index("form"); b, d = R.iloc[0], R.iloc[1]; c = C[C.H == 104].set_index("form").fail; cb, cd = c.iloc[0], c[[x for x in c.index if x.startswith("D4LV")][0]]
    ca, cc = bool(d.fail_in <= b.fail_in - 10), bool(cd <= cb - 10); B["cells"] = [(1 if (r.acct == "ルビー" and r.form.startswith("D4LV") and r.H == 104) else 0) for r in B.itertuples()]
    B.to_csv("results/q389_ruby_w3.csv", index=False); Y.to_csv("results/q389_ruby_w3_by_start_year.csv", index=False); C.to_csv("results/q389_simple_w3.csv", index=False)
    pd.set_option("display.width", 330); pd.set_option("display.max_columns", 40); print(B.to_string(index=False)); print(Y[(Y.acct == "ルビー") & (Y.H == 104)].to_string(index=False)); print(C.to_string(index=False))
    print(f"(A) 時間の順: {b.fail_in} → {d.fail_in}(差 {round(d.fail_in - b.fail_in, 1)}){'○' if ca else '×'} / (C) 簡易の週次: {cb} → {cd}(差 {round(cd - cb, 1)}){'○' if cc else '×'} → (ii) {'満たす' if ca and cc else '満たさない'}・③ の失格 50% 超: {'はい' if d.fail_in > 50 else 'いいえ'}"); print("累積", cum, "→", cum + int(B.cells.sum()))

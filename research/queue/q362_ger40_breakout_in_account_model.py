# -*- coding: utf-8 -*-
"""docs/244 Q362(2026-12-25 登録・ユーザー「登録して実行」): Q362a(診断)= Q310 の 1 時間足の口座模型に GER40 のブレイクを入れて 0397 の配備を再現。
Q362b(セル 8)= 月曜を下げた分を GER40 のブレイクで埋める形(場面 S1 開始 0・S2 0397 のいま × 型 G1〜G4)。
GER40 のブレイク = 1 時間足・直前 120 本の高値を終値で上抜き → 次の足の始値で買い・建て時 ATR24 × 2.0 を最高終値から戻したら次の足の始値で決済・最長 240 本(q52 の donchian と同じ)。
日次ガードの指標 = 月曜の当日損益 + 金の含み損益 + GER40 の含み損益(建値から・悪い側は安値)+ GER40 の当日の決済損益。発動で GER40 も決済し、その取引は元の決済時刻まで建て直さない。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q362_ger40_breakout_in_account_model.py acct <52|104> | A | sum <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
import q_common as qc
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
NOW_NEW = 52839.90 / 5e4 - 1; SCENES = (("S1 開始 0", 0.0), ("S2 0397 のいま", NOW_NEW)); WG = 0.5
REF = "参考: GER40 なし(月曜 4.5 + 金 0.5)"; BASE = "基準(月曜 4.5 + 金 0.5 + GER40 2.0)"
FORMS = ((REF, 4.5, 0.0), (BASE, 4.5, 2.0), ("G1 月曜 2.25 + GER40 3.0", 2.25, 3.0), ("G2 月曜 2.25 + GER40 4.0", 2.25, 4.0), ("G3 月曜 0 + GER40 3.0", 0.0, 3.0), ("G4 月曜 0 + GER40 4.0", 0.0, 4.0))
W3B = ("W3b", pd.Timestamp("2013-10-01"), pd.Timestamp("2016-10-31")); WINS = (W3B, ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
P310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py")
def load310():
    M = {"__name__": "q310mod", "__file__": P310}; sys.argv = [P310]; exec(compile(open(P310, encoding="utf-8").read(), P310, "exec"), M); return M
def q52_series():
    src = open(os.path.join(HERE, "q52_donchian_vs_hold.py"), encoding="utf-8").read().split("cum = int(sys.argv[1])")[0]; P0 = qc.PRE0; qc.PRE0 = pd.Timestamp("2013-01-01"); n = {"__name__": "q52"}; exec(compile(src, "q52", "exec"), n)
    r = n["donchian"]("GER40", 120, "trail"); qc.PRE0 = P0; return r
def brk_trades():
    """q52 の donchian と同じ取引の一覧(建ての足 e・決済の足 x・建値・決済値・費用)。"""
    P0 = qc.PRE0; qc.PRE0 = pd.Timestamp("2013-01-01"); df = qc.load("GER40"); qc.PRE0 = P0
    o = df["open"].values; c = df["close"].values; l = df["low"].values; h = df["high"]; a = qc.atr24(df).values; n = len(df); hh = h.rolling(120).max().shift(1).values; trig = (c > hh) & ~np.isnan(a); out = []; i = 0
    for j in np.flatnonzero(trig):
        if j + 1 >= n or j + 1 < i: continue
        e = j + 1; atr = a[j]; ext = c[e]; x = None
        for k in range(e, min(e + 240, n - 1)):
            ext = max(ext, c[k])
            if c[k] < ext - 2 * atr: x = k + 1; break
        if x is None: x = min(e + 240, n - 1)
        out.append((e, x, o[e], o[x], float(qc.cost("GER40", np.array([o[e]]))[0]))); i = x
    return df, c, l, out
if PART == "acct":
    H = int(_ARGV[2]); M = load310(); GA, MONS, W, MK, LV, TOP, Z24, us_dst, STARTS0, scene, SC, PM, PH = (M[k] for k in ("GA", "MONS", "W", "MK", "LV", "TOP", "Z24", "us_dst", "STARTS", "scene", "SC", "PM", "PH"))
    D0 = M["DIR"].copy(); DIR = np.maximum(D0, 0.0)                                                                   # 金は買いの月だけ
    okA = ~np.isnan(GA["A"][2]); idx = np.arange(W); STARTS = {"W1": [s for s in idx if MONS[s] >= PM and s + H <= W and okA[s]], "W2": [s for s in idx if MONS[s] < PM and s + H <= W and MONS[s + H - 1] < PM and okA[s]]}
    print("開始週の数:", {k: len(v) for k, v in STARTS.items()}, flush=True)
    # ---------- GER40 のブレイク: 取引 → 絶対時刻の 1 時間の列 → 週 × 120 時間 ----------
    df, c, l, TR = brk_trades(); r52 = q52_series(); tot = sum(po / pi - 1 - cs for _, _, pi, po, cs in TR); print("GER40 の取引", len(TR), "本・合計 %", round(tot * 100, 2), "/ q52 の系列", len(r52), "本・合計 %", round(float(r52.sum()) * 100, 2), flush=True)
    assert len(TR) == len(r52) and abs(tot - float(r52.sum())) < 1e-9
    T0 = df.index[0].floor("h"); T1 = MONS[-1] + pd.Timedelta(days=7); NH = int((T1 - T0) / pd.Timedelta(hours=1)) + 1; slot = ((df.index - T0) / pd.Timedelta(hours=1)).astype(int).values
    week_s0 = np.array([int(((d - pd.Timedelta(days=1) + pd.Timedelta(hours=21 if us_dst(d) else 22)) - T0) / pd.Timedelta(hours=1)) for d in MONS]); ingrid = np.zeros(NH, bool)
    for s0 in week_s0: ingrid[s0:s0 + 120] = True
    gridpos = np.flatnonzero(ingrid); tid = np.full(NH, -1, int); fc = np.zeros(NH); fl = np.zeros(NH); rz = np.zeros(NH); rzt = np.full(NH, -1, int)
    for n_, (e, x, pi, po, cs) in enumerate(TR):
        sx = int(slot[x])
        if sx < NH and week_s0[0] <= sx and not ingrid[sx]:                                                          # 週の枠の外(週末)の決済は次の週の最初の時間に計上
            j = np.searchsorted(gridpos, sx); sx = int(gridpos[j]) if j < len(gridpos) else sx
        if sx >= NH: sx = NH - 1
        for k in range(e, x):
            a0 = int(slot[k]); a1 = int(slot[k + 1]) if k + 1 < x else sx
            if a0 >= NH: break
            a1 = min(max(a1, a0 + 1), NH) if k + 1 < x else min(max(sx, a0), NH)
            v = c[k] / pi - 1 - cs; tid[a0:a1] = n_; fc[a0:a1] = v; fl[a0:a1] = v
            if a0 < a1: fl[a0] = min(l[k] / pi - 1 - cs, v)
        rz[sx] += po / pi - 1 - cs; rzt[sx] = n_
        if tid[sx] == n_: tid[sx] = -1; fc[sx] = 0.0; fl[sx] = 0.0
    BT = np.stack([tid[s0:s0 + 120] for s0 in week_s0]); BFc = np.stack([fc[s0:s0 + 120] for s0 in week_s0]); BFl = np.stack([fl[s0:s0 + 120] for s0 in week_s0]); BR = np.stack([rz[s0:s0 + 120] for s0 in week_s0]); BRt = np.stack([rzt[s0:s0 + 120] for s0 in week_s0])
    BT0 = tid[week_s0 - 1]; BF0 = fc[week_s0 - 1]; HASB = np.array([[(BT[w, 24 * i:24 * i + 24].max() >= 0) or (BRt[w, 24 * i:24 * i + 24].max() >= 0) for i in range(5)] for w in range(W)])
    inper = [n_ for n_, (e, x, pi, po, cs) in enumerate(TR) if week_s0[0] <= slot[e] and slot[x] < week_s0[-1] + 120]; chk = float(BR.sum()); ref = sum(TR[n_][3] / TR[n_][2] - 1 - TR[n_][4] for n_ in range(len(TR)) if week_s0[0] <= (lambda sx: sx)(int(slot[TR[n_][1]])) < week_s0[-1] + 120)
    print("模型の期間の決済の合計 %(週の枠に入れた分 / 取引の一覧):", round(chk * 100, 2), "/", round(ref * 100, 2), "・期間内の取引", len(inper), "本", flush=True)
    def ep3(ML, tag, s, start, target, mdd, pad, smin, g, wg, swm, wb, st):
        pc, pl, pp = GA["A"]; cacc = float(start); e = None; d = 0.0; sw = 0.0; mkey = None; mf = 0; tmon = None; kill = set(); BFw = BFl if tag == "lo" else BFc
        for w in range(s, s + H):
            if w >= W or np.isnan(pp[w]) or np.isnan(pc[w, -1]): return 0, 0
            floor = -mdd; li = TOP if smin is None else int(np.abs(LV - min(max((cacc - floor) / mdd, smin), 1.0)).argmin()); Mx = ML[li]; has = bool(Mx["has"][w]); met, tot_, totc = Mx["met"][tag][w], Mx["tot"][tag][w], Mx["tot"]["cl"][w]
            prev = pp[w]; f0 = (wg * d * (prev / e - 1) + sw) if e is not None else 0.0; real = 0.0; mon_closed = False; skip = not has; mon_val = float(totc[-1]) if has else 0.0; peakv = 0.0; fired_wk = False
            t0 = int(BT0[w]); fb0 = wb * float(BF0[w]) if (wb > 0 and t0 >= 0 and t0 not in kill) else 0.0; realb = 0.0
            for i in range(5):
                if MK[w, i] != mkey: mkey = MK[w, i]; mf = 0
                halted = mf >= 2; a = 24 * i
                if i == 0 and halted: skip = True; mon_val = 0.0
                if MK[w, i] != tmon:
                    tmon = MK[w, i]
                    if e is not None: real += wg * d * (prev / e - 1) + sw; e = None; sw = 0.0
                    d = DIR[w, i]
                if e is None and not halted and wg > 0 and d != 0: e = prev * (1 + 5e-4 * d); sw = 0.0
                if e is not None:
                    sw += wg * swm / 1e4 / 21.0; worst = (pl if d > 0 else PH)[w, a:a + 24] if tag == "lo" else pc[w, a:a + 24]
                    fl_ = wg * d * (worst / e - 1) + sw; flc = wg * d * (pc[w, a:a + 24] / e - 1) + sw
                else: fl_ = Z24; flc = Z24
                hb = wb > 0 and HASB[w, i]
                if hb:
                    tids = BT[w, a:a + 24]; rt = BRt[w, a:a + 24]
                    if halted:                                                                                    # 停止中は新しく建てない
                        car = int(BT[w, a - 1]) if a > 0 else t0
                        for t in np.unique(tids):
                            if t >= 0 and t != car: kill.add(int(t))
                    if kill: kl = np.fromiter(kill, int); valid = (tids >= 0) & ~np.isin(tids, kl); rv = np.where((rt >= 0) & ~np.isin(rt, kl), BR[w, a:a + 24], 0.0)
                    else: valid = tids >= 0; rv = BR[w, a:a + 24]
                    flb = wb * np.where(valid, BFw[w, a:a + 24], 0.0); flbc = wb * np.where(valid, BFc[w, a:a + 24], 0.0); rzc = wb * np.cumsum(rv)
                else: flb = Z24; flbc = Z24; rzc = Z24
                mm = Z24 if (mon_closed or skip or i > 1) else met[a:a + 24]; metric = mm + fl_ + flb + rzc; hit = np.flatnonzero(metric <= -g)
                gcum = (flc if e is not None else 0.0) - f0 + real; bcum = flbc - fb0 + realb + rzc; mpath = mon_val if (mon_closed or skip) else totc[a:a + 24]
                if len(hit):
                    k = int(hit[0]); adj = -1.1 * g - float(metric[k]); mf += 1; mmk = float(mm[k]); st["fires"].append((i, mmk <= -g, mmk < 0.0))
                    if not fired_wk and k > 0: peakv = max(peakv, float(np.max((mpath + gcum + bcum)[:k])))
                    fired_wk = True
                    if not mon_closed and not skip and i <= 1: mon_val = float(tot_[a + k]); mon_closed = True
                    if e is not None: real += float(fl_[k]) + adj; e = None; sw = 0.0
                    else: mon_val += adj
                    if hb:
                        realb += float(rzc[k]) + float(flb[k])
                        for t in np.unique(tids[k:]):
                            if t >= 0: kill.add(int(t))
                else:
                    if not fired_wk: peakv = max(peakv, float(np.max(mpath + gcum + bcum)))
                    if hb: realb += float(rzc[-1])
                prev = pc[w, a + 23]
            te = int(BT[w, 119]); fendb = wb * float(BFc[w, 119]) if (wb > 0 and te >= 0 and te not in kill) else 0.0
            fend = (wg * d * (prev / e - 1) + sw) if e is not None else 0.0; x = mon_val + (fend - f0 + real) + (fendb - fb0 + realb); st["weeks"] += 1
            if cacc + peakv >= target or cacc + x >= target: return 1, w - s + 1
            cacc += x
            if cacc <= floor + pad: return 2, w - s + 1
        return 0, H
    def evalrow3(ML, g, start, target, pad, smin, wg, swm, wb):
        r = {}
        for wn in ("W1", "W2"):
            o = {}
            for tag in ("lo", "cl"):
                st = dict(fires=[], weeks=0); res = [ep3(ML, tag, s, start, target, 0.10, pad, smin, g, wg, swm, wb, st) for s in STARTS[wn]]; rr = np.array([x[0] for x in res]); wk = np.array([x[1] for x in res])
                o[tag] = dict(reach=float((rr == 1).mean()) * 100, fail=float((rr == 2).mean()) * 100, weeks=(int(np.median(wk[rr == 1])) if (rr == 1).any() else 0), fires=len(st["fires"]) / max(st["weeks"], 1) * 52)
            r[f"reach_{wn}"] = round(min(o[t]["reach"] for t in o), 1); r[f"fail_{wn}"] = round(max(o[t]["fail"] for t in o), 1); r[f"weeks_{wn}"] = max(o[t]["weeks"] for t in o); r[f"fires_{wn}"] = round(max(o[t]["fires"] for t in o), 2)
        r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
    nm, key, mm0, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == "521100397"][0]; assert (mm0, skew, tilt, smin, mode, fi, target, pad, swm) == (6.0, False, True, 0.5, None, 1.0, 0.10, 0.01, -52.0)
    cache = {}; rows = []
    def sc(mm):
        if mm not in cache: cache[mm] = scene(key, mm, skew, tilt, smin, mode, fi)
        return cache[mm]
    for sn, start in SCENES:
        for form, mm, wb in FORMS:
            ML, g = sc(mm); r = evalrow3(ML, g, start, target, pad, smin, WG, swm, wb); rows.append(dict(scene=sn, form=form, H=H, **{k: r[k] for k in (*K6, "score", "fires_W1", "fires_W2")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q362_part_acct_{H}.csv", index=False)
elif PART == "A":
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
    U0 = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s)) for s, w in WF.items()}).sort_index().fillna(0.0).sum(axis=1)
    g = pd.read_csv("data_dukascopy/XAUUSD_day.csv"); g["t"] = pd.to_datetime(g["timestamp"]); g = g[(g.volume > 0) & (g.t.dt.dayofweek <= 4)].set_index("t").sort_index()["close"]
    px = g.resample("ME").last().dropna(); pos = np.sign(sum(np.sign(px.pct_change(lb)) for lb in (1, 3, 6, 12))).shift(1); pos.index = pos.index.to_period("M")
    ret = g.pct_change().dropna(); mk = pd.PeriodIndex(ret.index, freq="M"); coef = np.maximum(pos.reindex(mk).fillna(0.0).values, 0.0); first = ~pd.Series(mk).duplicated().values
    gd = pd.Series(ret.values * coef - np.where(first & (coef != 0), 5e-4, 0.0), index=ret.index)
    def to_week(s, index):
        key = np.searchsorted(index.values, s.index.values, side="right") - 1; ok = key >= 0; return pd.Series(s.values[ok]).groupby(index[key[ok]]).sum().reindex(index).fillna(0.0)
    GL = to_week(gd, U0.index); bk = q52_series(); bk = bk.groupby(bk.index.normalize()).sum(); BK = to_week(bk, U0.index)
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
    rows = []
    for sn, start in SCENES:
        for form, mm, wb in FORMS:
            v = U0 * mm + GL * WG + BK * wb
            for H in (52, 104):
                for k, a, b in WINS: rows.append(dict(scene=sn, form=form, H=H, win=k, **simple(v.values, U0.index, a, b, start, H, 0.10, 1.0)))
    D = pd.DataFrame(rows); D.to_csv("results/q362_part_A.csv", index=False); R = pd.read_csv("results/q361_ref_ger40_breakout_simple_weekly.csv")
    for sn, _ in SCENES:                                                    # 照合: Q361 の参考(基準 + GER40 0 / 2.0)と同じ数字
        for fm, bw in ((REF, 0.0), (BASE, 2.0)):
            x = D[(D.scene == sn) & (D.form == fm) & (D.H == 104) & (D.win == "W3b")].iloc[0]; y = R[(R.scene == sn) & (R.form == "基準(月曜 4.5 + 金 0.5)") & (R.brk == bw)].iloc[0]; assert (x.reach, x.fail) == (y.reach_W3b, y.fail_W3b), (sn, fm, x.reach, x.fail, y.reach_W3b, y.fail_W3b)
    print("照合 OK(Q361 の参考の ③b の 4 行)"); pd.set_option("display.width", 250); print(D[(D.H == 104)].to_string(index=False))
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q362_part_acct_{h}.csv") for h in (52, 104)], ignore_index=True); A = pd.read_csv("results/q362_part_A.csv"); Q1 = pd.read_csv("results/q361_mon_reduced_gold_thicker.csv"); pd.set_option("display.width", 330)
    b = lambda sn, fm, h: B[(B.scene == sn) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda sn, fm, h, col, win="W3b": float(A[(A.scene == sn) & (A.form == fm) & (A.H == h) & (A.win == win)][col].iloc[0])
    for sn, _ in SCENES:                                                    # 照合 (1): GER40 の重み 0 = Q361 の基準の行
        r = b(sn, REF, 104); y = Q1[(Q1.scene == sn) & (Q1.form == "基準(月曜 4.5 + 金 0.5)")].iloc[0]; got = tuple(r[k] for k in K6); exp = tuple(y[f"{k}_104"] for k in K6); assert all(abs(float(u) - float(v)) < 0.05 for u, v in zip(got, exp)), (sn, got, exp)
        r = b(sn, REF, 52); got = (r.reach_W1, r.fail_W1, r.reach_W2, r.fail_W2); exp = (y.reach_W1_52, y.fail_W1_52, y.reach_W2_52, y.fail_W2_52); assert all(abs(float(u) - float(v)) < 0.05 for u, v in zip(got, exp)), (sn, got, exp)
    print("照合 OK(GER40 の重み 0 の行が Q361 の基準の行を再現: 104 週と 52 週)")
    # Q362a: GER40 2.0 倍を入れた行と入れない行の差
    rows = []; reread = False
    for sn, _ in SCENES:
        for h in (104, 52):
            r0 = b(sn, REF, h); r1 = b(sn, BASE, h); dd = {k: round(float(r1[k]) - float(r0[k]), 1) for k in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")}; big = any(abs(v) >= 5.0 for v in dd.values()); reread = reread or big
            rows.append(dict(scene=sn, H=h, **{f"{k}_noG": r0[k] for k in K6}, **{f"{k}_G2": r1[k] for k in K6}, **{f"d_{k}": v for k, v in dd.items()}, fires_W1_noG=r0.fires_W1, fires_W1_G2=r1.fires_W1, fires_W2_noG=r0.fires_W2, fires_W2_G2=r1.fires_W2, diff_ge5=big))
    Qa = pd.DataFrame(rows); print(Qa.to_string(index=False)); print("Q362a:", "0397 の口座模型の数字は GER40 を入れて読み直す" if reread else "差は 5 ポイント未満(これまでの数字をそのまま使う)"); Qa.to_csv("results/q362a_ger40_in_account_model.csv", index=False)
    # Q362b
    rows = []; pick = {}
    for sn, _ in SCENES:
        bs = b(sn, BASE, 104); f3b = a3(sn, BASE, 104, "fail"); r3b = a3(sn, BASE, 104, "reach")
        for fm, mm, wb in FORMS[1:]:
            r = b(sn, fm, 104); r52 = b(sn, fm, 52); f3 = a3(sn, fm, 104, "fail"); r3 = a3(sn, fm, 104, "reach"); isb = fm == BASE
            c1 = all(r[f"fail_{w}"] <= bs[f"fail_{w}"] for w in ("W1", "W2")); c2 = f3 <= f3b - 10.0; c3 = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 3.0 for w in ("W1", "W2"))
            rows.append(dict(scene=sn, form=fm, cells=0 if isb else 1, **{f"{k}_104": r[k] for k in K6}, reach_W3b_104=r3, fail_W3b_104=f3, und_W3b_104=a3(sn, fm, 104, "und"), fires_W1=r.fires_W1, fires_W2=r.fires_W2,
                             **{f"{k}_52": r52[k] for k in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")}, reach_W3b_52=a3(sn, fm, 52, "reach"), fail_W3b_52=a3(sn, fm, 52, "fail"),
                             c1=None if isb else bool(c1), c2=None if isb else bool(c2), c3=None if isb else bool(c3), w3b_reach_plus10=None if isb else bool(r3 >= r3b + 10.0), fail_sum_104=round(r.fail_W1 + r.fail_W2 + f3, 1), reach52_sum=round(r52.reach_W1 + r52.reach_W2, 1), ok=(not isb) and bool(c1 and c2 and c3)))
        Q = pd.DataFrame([x for x in rows if x["scene"] == sn]); c = Q[Q.ok].sort_values(["fail_sum_104", "reach52_sum"], ascending=[True, False]); pick[sn] = c.iloc[0].form if len(c) else "満たす形なし(GER40 でも月曜の代わりにはならない)"
    Q = pd.DataFrame(rows); Q["pick"] = [pick[s] == f for s, f in zip(Q.scene, Q.form)]; print(Q.to_string(index=False)); print("Q362b 場面ごとの結論:", pick); Q.to_csv("results/q362b_mon_reduced_ger40_thicker.csv", index=False)
    print("簡易の週次(104 週・②・① の参考):"); print(A[(A.H == 104) & (A.win != "W3b")].pivot_table(index=["scene", "form"], columns="win", values=["reach", "fail"], sort=False).to_string()); print("セル 8・累積", cum, "→", cum + 8)

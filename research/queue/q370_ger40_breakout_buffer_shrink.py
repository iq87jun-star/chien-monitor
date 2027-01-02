# -*- coding: utf-8 -*-
"""docs/244 Q370(I-50・セル 2・2026-12-27 登録): GER40 のブレイクにも「損失枠の残りに応じた縮小」(下限 0.5・建てる時点の係数)を掛ける。
場面 N = 0397 の次の段階(開始 0・+5%・SKEW あり・金なし)、S1 = いまの段階を開始 0 から(+10%・月曜 4.5 倍 + 金 0.5 倍・買いの月だけ)。基準 = GER40 なし。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q370_ger40_breakout_buffer_shrink.py acct <52|104> | A | sum <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; T = pd.Timestamp
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
P362 = os.path.join(HERE, "q362_ger40_breakout_in_account_model.py")
FORMS = (("基準(GER40 なし)", 0.0, False), ("参考: GER40 2.0 倍・縮小なし", 2.0, False), ("GS GER40 2.0 倍・縮小つき", 2.0, True))
if PART == "acct":
    H = int(_ARGV[2]); src = open(P362, encoding="utf-8").read(); cut = "    nm, key, mm0, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC"; assert src.count(cut) == 1
    N = {"__name__": "q362mod", "__file__": P362}; sys.argv = [P362, "acct", str(H)]; exec(compile(src.split(cut)[0], P362, "exec"), N)
    GA, W, MK, LV, TOP, Z24, DIR, PH, STARTS, scene = (N[k] for k in ("GA", "W", "MK", "LV", "TOP", "Z24", "DIR", "PH", "STARTS", "scene")); BT, BFc, BFl, BR, BRt, BT0, BF0, HASB = (N[k] for k in ("BT", "BFc", "BFl", "BR", "BRt", "BT0", "BF0", "HASB"))
    def ep4(ML, tag, s, start, target, mdd, pad, smin, g, wg, swm, wb, shrink, st):
        """ep3 と同じ。違いは GER40 の取引ごとの大きさ sz(建てた週の縮小の係数。shrink=False なら 1.0)。"""
        pc, pl, pp = GA["A"]; cacc = float(start); e = None; d = 0.0; sw = 0.0; mkey = None; mf = 0; tmon = None; kill = set(); BFw = BFl if tag == "lo" else BFc; sz = {}
        for w in range(s, s + H):
            if w >= W or np.isnan(pp[w]) or np.isnan(pc[w, -1]): return 0, 0
            floor = -mdd; lvl = min(max((cacc - floor) / mdd, smin), 1.0) if smin is not None else 1.0; li = TOP if smin is None else int(np.abs(LV - lvl).argmin()); Mx = ML[li]; has = bool(Mx["has"][w]); met, tot_, totc = Mx["met"][tag][w], Mx["tot"][tag][w], Mx["tot"]["cl"][w]
            shr = float(LV[li]) if (shrink and smin is not None) else 1.0
            prev = pp[w]; f0 = (wg * d * (prev / e - 1) + sw) if e is not None else 0.0; real = 0.0; mon_closed = False; skip = not has; mon_val = float(totc[-1]) if has else 0.0; peakv = 0.0; fired_wk = False
            t0 = int(BT0[w]); fb0 = wb * sz.setdefault(t0, shr) * float(BF0[w]) if (wb > 0 and t0 >= 0 and t0 not in kill) else 0.0; realb = 0.0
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
                    if halted:
                        car = int(BT[w, a - 1]) if a > 0 else t0
                        for t in np.unique(tids):
                            if t >= 0 and t != car: kill.add(int(t))
                    sv = np.array([sz.setdefault(int(t), shr) if t >= 0 else 0.0 for t in tids]); rs = np.array([sz.setdefault(int(t), shr) if t >= 0 else 0.0 for t in rt])
                    if kill: kl = np.fromiter(kill, int); valid = (tids >= 0) & ~np.isin(tids, kl); rv = np.where((rt >= 0) & ~np.isin(rt, kl), BR[w, a:a + 24], 0.0)
                    else: valid = tids >= 0; rv = BR[w, a:a + 24]
                    flb = wb * sv * np.where(valid, BFw[w, a:a + 24], 0.0); flbc = wb * sv * np.where(valid, BFc[w, a:a + 24], 0.0); rzc = wb * np.cumsum(rv * rs)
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
            te = int(BT[w, 119]); fendb = wb * sz.setdefault(te, shr) * float(BFc[w, 119]) if (wb > 0 and te >= 0 and te not in kill) else 0.0
            fend = (wg * d * (prev / e - 1) + sw) if e is not None else 0.0; x = mon_val + (fend - f0 + real) + (fendb - fb0 + realb); st["weeks"] += 1
            if cacc + peakv >= target or cacc + x >= target: return 1, w - s + 1
            cacc += x
            if cacc <= floor + pad: return 2, w - s + 1
        return 0, H
    def evalrow4(ML, g, start, target, pad, smin, wg, swm, wb, shrink):
        r = {}
        for wn in ("W1", "W2"):
            o = {}
            for tag in ("lo", "cl"):
                st = dict(fires=[], weeks=0); res = [ep4(ML, tag, s, start, target, 0.10, pad, smin, g, wg, swm, wb, shrink, st) for s in STARTS[wn]]; rr = np.array([x[0] for x in res]); wk = np.array([x[1] for x in res])
                o[tag] = dict(reach=float((rr == 1).mean()) * 100, fail=float((rr == 2).mean()) * 100, weeks=(int(np.median(wk[rr == 1])) if (rr == 1).any() else 0), fires=len(st["fires"]) / max(st["weeks"], 1) * 52)
            r[f"reach_{wn}"] = round(min(o[t]["reach"] for t in o), 1); r[f"fail_{wn}"] = round(max(o[t]["fail"] for t in o), 1); r[f"weeks_{wn}"] = max(o[t]["weeks"] for t in o); r[f"fires_{wn}"] = round(max(o[t]["fires"] for t in o), 2)
        r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
    rows = []
    for sn, (mm, skew, start, target, wg) in (("N 次の段階(開始 0・+5%)", (6.0, True, 0.0, 0.05, 0.0)), ("S1 いまの段階を 0 から(+10%)", (4.5, False, 0.0, 0.10, 0.5))):
        ML, g = scene("521100397", mm, skew, True, 0.5, None, 1.0)
        for form, wb, shrink in FORMS:
            r = evalrow4(ML, g, start, target, 0.01, 0.5, wg, -52.0, wb, shrink); rows.append(dict(scene=sn, form=form, H=H, **{k: r[k] for k in (*K6, "score", "fires_W1", "fires_W2")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q370_part_acct_{H}.csv", index=False)
elif PART == "A":
    sys.argv = ["x", "none"]; import q_common as qc
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
    off = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s)) for s, w in WF.items()}).sort_index().fillna(0.0); U0 = off.sum(axis=1); on = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s, skew=True)) for s, w in WF.items()}).sort_index(); U1 = on.reindex(off.index).fillna(0.0).sum(axis=1)
    g = pd.read_csv("data_dukascopy/XAUUSD_day.csv"); g["t"] = pd.to_datetime(g["timestamp"]); g = g[(g.volume > 0) & (g.t.dt.dayofweek <= 4)].set_index("t").sort_index()["close"]
    px = g.resample("ME").last().dropna(); pos = np.sign(sum(np.sign(px.pct_change(lb)) for lb in (1, 3, 6, 12))).shift(1); pos.index = pos.index.to_period("M"); ret = g.pct_change().dropna(); mk = pd.PeriodIndex(ret.index, freq="M"); coef = np.maximum(pos.reindex(mk).fillna(0.0).values, 0.0); first = ~pd.Series(mk).duplicated().values
    gd = pd.Series(ret.values * coef - np.where(first & (coef != 0), 5e-4, 0.0), index=ret.index)
    def to_week(s):
        key = np.searchsorted(U0.index.values, s.index.values, side="right") - 1; ok = key >= 0; return pd.Series(s.values[ok]).groupby(U0.index[key[ok]]).sum().reindex(U0.index).fillna(0.0)
    GL = to_week(gd); src = open(os.path.join(HERE, "q52_donchian_vs_hold.py"), encoding="utf-8").read().split("cum = int(sys.argv[1])")[0]; P0 = qc.PRE0; qc.PRE0 = T("2013-01-01"); n = {"__name__": "q52"}; exec(compile(src, "q52", "exec"), n); bk = n["donchian"]("GER40", 120, "trail"); qc.PRE0 = P0; BK = to_week(bk.groupby(bk.index.normalize()).sum())
    def simple2(a_, b_, sa, sb, index, a, b, start, H, target, mdd=0.10, pad=0.01):
        """a_ = 月曜(+金)の週次(縮小の下限 sa)、b_ = GER40 の週次(縮小の下限 sb)。"""
        idx = [i for i in np.where((index >= a) & (index <= b))[0] if (H <= 52 or i + H <= len(a_))]; reach = fail = 0
        for i in idx:
            c = start; res = 0
            for j in range(i, min(i + H, len(a_))):
                lv = (c + mdd) / mdd; c += a_[j] * min(max(lv, sa), 1.0) + b_[j] * min(max(lv, sb), 1.0)
                if c >= target: res = 1; break
                if c <= -mdd + pad: res = 2; break
            reach += res == 1; fail += res == 2
        nn = len(idx); return dict(n=nn, reach=round(reach / nn * 100, 1), fail=round(fail / nn * 100, 1), und=round((nn - reach - fail) / nn * 100, 1))
    rows = []; a, b = T("2013-10-01"), T("2016-10-31")
    for sn, mon, sa, target in (("N 次の段階(開始 0・+5%)", U1 * 6.0, 0.5, 0.05), ("S1 いまの段階を 0 から(+10%)", U0 * 4.5 + GL * 0.5, 1.0, 0.10)):
        for form, wb, shrink in FORMS:
            sb = 0.5 if (shrink or sa < 1.0) else 1.0
            for H in (52, 104): rows.append(dict(scene=sn, form=form, H=H, win="W3b", **simple2(mon.values, (BK * wb).values, sa, sb, U0.index, a, b, 0.0, H, target)))
    D = pd.DataFrame(rows); D.to_csv("results/q370_part_A.csv", index=False); x = D[(D.H == 104)].set_index(["scene", "form"])
    assert (x.loc[("N 次の段階(開始 0・+5%)", "基準(GER40 なし)"), "reach"], x.loc[("N 次の段階(開始 0・+5%)", "基準(GER40 なし)"), "fail"]) == (46.0, 36.0) and (x.loc[("N 次の段階(開始 0・+5%)", "参考: GER40 2.0 倍・縮小なし"), "reach"], x.loc[("N 次の段階(開始 0・+5%)", "参考: GER40 2.0 倍・縮小なし"), "fail"]) == (67.7, 32.3)
    assert (x.loc[("S1 いまの段階を 0 から(+10%)", "基準(GER40 なし)"), "reach"], x.loc[("S1 いまの段階を 0 から(+10%)", "基準(GER40 なし)"), "fail"]) == (27.3, 53.4) and (x.loc[("S1 いまの段階を 0 から(+10%)", "参考: GER40 2.0 倍・縮小なし"), "reach"], x.loc[("S1 いまの段階を 0 から(+10%)", "参考: GER40 2.0 倍・縮小なし"), "fail"]) == (55.3, 44.7)
    print("照合 OK(Q368 の A・Q362 の A の ③b の 4 行)"); print(D.to_string(index=False))
else:
    cum = int(_ARGV[2]); pd.set_option("display.width", 300); B = pd.concat([pd.read_csv(f"results/q370_part_acct_{h}.csv") for h in (52, 104)], ignore_index=True); A = pd.read_csv("results/q370_part_A.csv")
    b = lambda sn, fm, h: B[(B.scene == sn) & (B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda sn, fm, h, col: float(A[(A.scene == sn) & (A.form == fm) & (A.H == h)][col].iloc[0]); SN = list(dict.fromkeys(B.scene))
    for sn, fm, v in ((SN[0], "基準(GER40 なし)", (100.0, 0.0, 16, 88.9, 0.0, 47)), (SN[0], "参考: GER40 2.0 倍・縮小なし", (98.1, 1.9, 6, 73.6, 26.4, 10)), (SN[1], "基準(GER40 なし)", (100.0, 0.0, 33, 90.3, 0.0, 50)), (SN[1], "参考: GER40 2.0 倍・縮小なし", (96.8, 3.2, 17, 91.0, 6.2, 39))):
        r = b(sn, fm, 104); assert all(abs(float(r[k]) - x) < 0.05 for k, x in zip(K6, v)), (sn, fm, tuple(r[k] for k in K6))
    print("照合 OK(縮小を切った行が Q368・Q362a・Q349・Q361 を再現)"); rows = []
    for sn in SN:
        bs = b(sn, "基準(GER40 なし)", 104); f3b = a3(sn, "基準(GER40 なし)", 104, "fail")
        for fm, wb, shrink in FORMS:
            r = b(sn, fm, 104); r52 = b(sn, fm, 52); isb = wb == 0.0; f3 = a3(sn, fm, 104, "fail")
            ev = bool(all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 1.0 and r[f"fail_{w}"] <= bs[f"fail_{w}"] + 1.0 for w in ("W1", "W2")) and any(r[f"reach_{w}"] >= bs[f"reach_{w}"] + 2.0 or r[f"fail_{w}"] <= bs[f"fail_{w}"] - 2.0 for w in ("W1", "W2")))
            rows.append(dict(scene=sn, form=fm, cells=1 if shrink else 0, **{f"{k}_104": r[k] for k in K6}, score_104=r.score, fires_W1=r.fires_W1, fires_W2=r.fires_W2, reach_W3b_104=a3(sn, fm, 104, "reach"), fail_W3b_104=f3, **{f"{k}_52": r52[k] for k in K6}, ev_ok=None if isb else ev, w3b_fail_not_higher=None if isb else bool(f3 <= f3b), ok=(not isb) and ev and bool(f3 <= f3b)))
    Q = pd.DataFrame(rows); Q.to_csv("results/q370_ger40_breakout_buffer_shrink.csv", index=False); print(Q.to_string(index=False))
    for sn in SN: print(sn, "→", "縮小つきで残す(提案)" if bool(Q[(Q.scene == sn) & (Q.form.str.startswith("GS"))].ok.iloc[0]) else "満たさない(GER40 は外すまま)")
    print("セル 2・累積", cum, "→", cum + 2)

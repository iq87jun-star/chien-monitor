# -*- coding: utf-8 -*-
"""Q315(docs/244 2026-12-06 登録・ユーザー「1 番を登録して実行」・セル 6): FTMO 50k の 2 口座(いまの段階)に BTC の順張り(TSMOM BTCUSD)を 0.0625 / 0.125 / 0.25 倍で足す。
基準 = いまの配備(月曜の円クロス + 金の順張り 0.5 倍 = Q310 の 0.5 倍の行)。Q310 の模型(ep)を、持ち越すレグ 2 本(金・BTC)・7 日の週に広げた ep2 を使う。
月〜金: 月曜レグ + 金 + BTC。土日: BTC だけが動く(金は金曜の終値のまま・スワップなし)。全決済ガード = 月曜レグの当日損益 + 各レグの含み損益(建値から)≤ −g。
使い方: cd research && python3 -W ignore queue/q315_tsmom_btc_added_to_ftmo50k.py <累積セル数>   出力: results/q315_tsmom_btc_ftmo50k.csv"""
import sys, runpy
_ARGV = list(sys.argv)
M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")
np, pd = M["np"], M["pd"]; W, MONS, GA, PH, STARTS, LV, TOP, POSG = (M[k] for k in ("W", "MONS", "GA", "PH", "STARTS", "LV", "TOP", "POS")); scene, ev_ok, worse = M["scene"], M["ev_ok"], M["worse"]
Z24 = np.zeros(24)
MK7 = np.array([[(d + pd.Timedelta(days=i)).year * 100 + (d + pd.Timedelta(days=i)).month for i in range(7)] for d in MONS])
def dirs(POS): return np.array([[(lambda v: 0.0 if (v is None or np.isnan(v)) else float(v))(POS.get(pd.Period(f"{k // 100}-{k % 100:02d}", "M"), np.nan)) for k in row] for row in MK7])
def pad7(a): return np.concatenate([a, np.repeat(a[:, -1:], 48, axis=1)], axis=1)                       # 土日 = 金曜の終値のまま
GOLD = dict(pc=pad7(GA["A"][0]), lo=pad7(GA["A"][1]), hi=pad7(PH), pp=GA["A"][2], DIR=dirs(POSG), cost=5e-4, wk_only=True)
DB = pd.read_csv("data_live/BTCUSD_rf.csv"); DB["d"] = pd.to_datetime(DB["timestamp"]).dt.normalize(); DB = DB.drop_duplicates("d", keep="last").set_index("d").sort_index()
def btc_arrays():
    pc = np.full((W, 168), np.nan); lo = np.full((W, 168), np.nan); hi = np.full((W, 168), np.nan); pp = np.full(W, np.nan)
    for w, d in enumerate(MONS):
        prev = DB["close"][:d - pd.Timedelta(days=1)]
        if len(prev) == 0: continue
        last = float(prev.iloc[-1]); pp[w] = last
        for i in range(7):
            dd = d + pd.Timedelta(days=i); sl = slice(24 * i, 24 * i + 24); pc[w, sl] = last; lo[w, sl] = last; hi[w, sl] = last
            if dd in DB.index: c = float(DB.close[dd]); pc[w, 24 * i + 23] = c; lo[w, 24 * i + 23] = min(float(DB.low[dd]), c); hi[w, 24 * i + 23] = max(float(DB.high[dd]), c); last = c
    return pc, lo, hi, pp
_b = btc_arrays(); mb = DB["close"].resample("ME").last().dropna(); sgb = sum(np.sign(mb.pct_change(lb)) for lb in (1, 3, 6, 12)); POSB = np.sign(sgb).shift(1); POSB.index = POSB.index.to_period("M")
BTC = dict(pc=_b[0], lo=_b[1], hi=_b[2], pp=_b[3], DIR=dirs(POSB), cost=1e-3, wk_only=False)
def ep2(ML, tag, s, start, target, mdd, pad, smin, g, legs, st):
    """legs = [(レグの配列, 大きさ wg, スワップ bps/月)]。Q310 の ep と同じ約束を 2 本のレグ・7 日に広げたもの。"""
    c = float(start); n = len(legs); e = [None] * n; d = [0.0] * n; sw = [0.0] * n; tmon = [None] * n; mkey = None; mf = 0
    for w in range(s, s + 52):
        if w >= W or any(np.isnan(L["pp"][w]) or np.isnan(L["pc"][w, -1]) for L, wg, _ in legs if wg > 0): return 0, 0
        floor = -mdd; li = TOP if smin is None else int(np.abs(LV - min(max((c - floor) / mdd, smin), 1.0)).argmin()); Mx = ML[li]; has = bool(Mx["has"][w]); met, tot, totc = Mx["met"][tag][w], Mx["tot"][tag][w], Mx["tot"]["cl"][w]
        prev = [float(L["pp"][w]) for L, _, _ in legs]; f0 = sum((wg * d[j] * (prev[j] / e[j] - 1) + sw[j]) if e[j] is not None else 0.0 for j, (L, wg, _) in enumerate(legs)); real = 0.0
        mon_closed = False; skip = not has; mon_val = float(totc[-1]) if has else 0.0; peakv = 0.0; fired_wk = False
        for i in range(7):
            if MK7[w, i] != mkey: mkey = MK7[w, i]; mf = 0
            halted = mf >= 2; a = 24 * i
            if i == 0 and halted: skip = True; mon_val = 0.0
            fl = np.zeros(24); flc = np.zeros(24); fls = [None] * n
            for j, (L, wg, swm) in enumerate(legs):
                if MK7[w, i] != tmon[j]:
                    tmon[j] = MK7[w, i]
                    if e[j] is not None: real += wg * d[j] * (prev[j] / e[j] - 1) + sw[j]; e[j] = None; sw[j] = 0.0
                    d[j] = float(L["DIR"][w, i])
                if e[j] is None and not halted and wg > 0 and d[j] != 0: e[j] = prev[j] * (1 + L["cost"] * d[j]); sw[j] = 0.0
                if e[j] is not None:
                    if L["wk_only"]: sw[j] += (wg * swm / 1e4 / 21.0) if i < 5 else 0.0
                    else: sw[j] += wg * swm / 1e4 / 30.0
                    worst = (L["lo"] if d[j] > 0 else L["hi"])[w, a:a + 24] if tag == "lo" else L["pc"][w, a:a + 24]
                    fls[j] = wg * d[j] * (worst / e[j] - 1) + sw[j]; fl = fl + fls[j]; flc = flc + wg * d[j] * (L["pc"][w, a:a + 24] / e[j] - 1) + sw[j]
            mm = Z24 if (mon_closed or skip or i > 1) else met[a:a + 24]; metric = mm + fl; hit = np.flatnonzero(metric <= -g)
            gcum = flc - f0 + real; mpath = mon_val if (mon_closed or skip) else (totc[a:a + 24] if i < 5 else float(totc[-1]))
            if len(hit):
                k = int(hit[0]); adj = -1.1 * g - float(metric[k]); mf += 1; mmk = float(mm[k]); st["fires"].append((i, mmk <= -g, mmk < 0.0))
                if not fired_wk and k > 0: peakv = max(peakv, float(np.max((mpath + gcum)[:k])))
                fired_wk = True
                if not mon_closed and not skip and i <= 1: mon_val = float(tot[a + k]); mon_closed = True
                if any(x is not None for x in e):
                    real += float(fl[k]) + adj
                    for j in range(n): e[j] = None; sw[j] = 0.0
                else: mon_val += adj
            elif not fired_wk: peakv = max(peakv, float(np.max(mpath + gcum)))
            prev = [float(L["pc"][w, a + 23]) for L, _, _ in legs]
        fend = sum((wg * d[j] * (prev[j] / e[j] - 1) + sw[j]) if e[j] is not None else 0.0 for j, (L, wg, _) in enumerate(legs)); x = mon_val + (fend - f0 + real); st["weeks"] += 1
        if c + peakv >= target or c + x >= target: return 1, w - s + 1
        c += x
        if c <= floor + pad: return 2, w - s + 1
    return 0, 52
def evalrow(ML, g, start, target, pad, smin, legs):
    r = {}
    for wn in ("W1", "W2"):
        o = {}
        for tag in ("lo", "cl"):
            st = dict(fires=[], weeks=0); res = [ep2(ML, tag, s, start, target, 0.10, pad, smin, g, legs, st) for s in STARTS[wn]]; rr = np.array([x[0] for x in res]); wk = np.array([x[1] for x in res])
            o[tag] = dict(reach=float((rr == 1).mean()) * 100, fail=float((rr == 2).mean()) * 100, weeks=(int(np.median(wk[rr == 1])) if (rr == 1).any() else 0), fires=len(st["fires"]) / max(st["weeks"], 1) * 52, wkend=sum(1 for f in st["fires"] if f[0] >= 5) / max(st["weeks"], 1) * 52)
        r[f"reach_{wn}"] = round(min(o[t]["reach"] for t in o), 1); r[f"fail_{wn}"] = round(max(o[t]["fail"] for t in o), 1); r[f"weeks_{wn}"] = max(o[t]["weeks"] for t in o)
        r[f"fires_{wn}"] = round(max(o[t]["fires"] for t in o), 2); r[f"wkend_fires_{wn}"] = round(max(o[t]["wkend"] for t in o), 2)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
SC = [("FTMO 0397", "521100397", 6.0, False, True, 0.5, None, 1.0, 53260 / 5e4 - 1, 0.10, 0.01), ("FTMO 7058", "531407058", 6.0, True, True, 0.5, None, 1.0, 50919 / 5e4 - 1, 0.10, 0.01)]
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 6; rows = []; Q = pd.read_csv("results/q310_tsmom_gold_eval.csv")
    print("BTC の向き(月): 買い", int((POSB > 0).sum()), "売り", int((POSB < 0).sum()), "なし", int((POSB == 0).sum()), flush=True)
    for nm, key, mm, skew, tilt, smin, mode, fi, start, target, pad in SC:
        ML, g = scene(key, mm, skew, tilt, smin, mode, fi)
        b = evalrow(ML, g, start, target, pad, smin, [(GOLD, 0.5, -52.0), (BTC, 0.0, -150.0)])
        q = Q[(Q.acct == nm) & (Q["size"] == 0.5)].iloc[0]; chk = all(abs(b[k] - float(q[k])) < 0.05 for k in ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"))
        print(f"照合 {nm}(BTC 0 = Q310 の 0.5 倍の行): {'一致' if chk else '不一致'}", {k: b[k] for k in ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")}, flush=True); assert chk, (b, dict(q))
        rows.append(dict(acct=nm, btc=0.0, swap=-150.0, cells=0, verdict="基準(BTC なし)", **b))
        for swm, main in ((-150.0, True), (0.0, False), (-300.0, False)):
            for wb in (0.0625, 0.125, 0.25):
                r = evalrow(ML, g, start, target, pad, smin, [(GOLD, 0.5, -52.0), (BTC, wb, swm)])
                rows.append(dict(acct=nm, btc=wb, swap=swm, cells=1 if main else 0, verdict=("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")) + ("" if main else "(参考)"), **r))
            print("done", nm, swm, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q315_tsmom_btc_ftmo50k.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200)
    print(f"\n== Q315(累積セル {cum} + {N} = {cum + N}) =="); print(D[["acct", "btc", "swap", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "verdict", "fires_W1", "wkend_fires_W1", "fires_W2", "wkend_fires_W2"]].to_string(index=False))
    print("\n選び方(口座ごと・主のスワップで改善の型の中で score 最大。提案は −300 でも悪化でないこと):")
    for nm in D.acct.unique():
        x = D[(D.acct == nm) & (D.swap == -150.0) & (D.verdict == "改善")]
        if not len(x): print(f"  {nm}: 足さない(改善の型なし)"); continue
        best = x.sort_values("score").iloc[-1]; ref = D[(D.acct == nm) & (D.swap == -300.0) & (D.btc == best.btc)].iloc[0]
        print(f"  {nm}: {best.btc} 倍(score {best.score})・−300 の参考 = {ref.verdict} → {'提案' if not ref.verdict.startswith('悪化') else '提案しない'}")

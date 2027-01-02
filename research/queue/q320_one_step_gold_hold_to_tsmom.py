# -*- coding: utf-8 -*-
"""Q320(I-26・docs/244 2026-12-09 登録・セル 1): 1-Step(FTMO 100k)の金の買い持ちを、同じ大きさ(0.36 倍)の金の順張りに替える。
基準 = Q253 の episode(買い持ち: いまの建玉 0.34 倍・含み益 +1.151%・建て直し 0.36 倍)。型 = Q310 の ep に追随型の失格線を足した ep_t。
使い方: cd research && python3 -W ignore queue/q320_one_step_gold_hold_to_tsmom.py <累積セル数>   出力: results/q320_one_step_gold_tsmom.csv"""
import sys, runpy
_ARGV = list(sys.argv)
M = runpy.run_path("queue/q310_tsmom_gold_added_to_eval_accounts.py", run_name="q310mod")
np, pd = M["np"], M["pd"]; GA, PH, DIR, MK, LV, TOP, Z24, W, STARTS = (M[k] for k in ("GA", "PH", "DIR", "MK", "LV", "TOP", "Z24", "W", "STARTS"))
norm_items, account_items, acct, make_fac, mon_levels, MODE, run253, ev_ok, worse = (M[k] for k in ("norm_items", "account_items", "acct", "make_fac", "mon_levels", "MODE", "run", "ev_ok", "worse"))
def ep_t(ML, tag, s, start, target, mdd, pad, smin, trail, g, wg, swm, always_long, st):
    pc, pl, pp = GA["A"]; c = float(start); hwm = max(c, 0.0); e = None; d = 1.0 if always_long else 0.0; sw = 0.0; mkey = None; mf = 0; tmon = None
    for w in range(s, s + 52):
        if w >= W or np.isnan(pp[w]) or np.isnan(pc[w, -1]): return 0, 0
        floor = (min(hwm, 0.10) - mdd) if trail else -mdd; li = TOP if smin is None else int(np.abs(LV - min(max((c - floor) / mdd, smin), 1.0)).argmin()); Mx = ML[li]; has = bool(Mx["has"][w]); met, tot, totc = Mx["met"][tag][w], Mx["tot"][tag][w], Mx["tot"]["cl"][w]
        prev = pp[w]; f0 = (wg * d * (prev / e - 1) + sw) if e is not None else 0.0; real = 0.0; mon_closed = False; skip = not has; mon_val = float(totc[-1]) if has else 0.0; peakv = 0.0; fired_wk = False
        for i in range(5):
            if MK[w, i] != mkey: mkey = MK[w, i]; mf = 0
            halted = mf >= 2; a = 24 * i
            if i == 0 and halted: skip = True; mon_val = 0.0
            if not always_long and MK[w, i] != tmon:
                tmon = MK[w, i]
                if e is not None: real += wg * d * (prev / e - 1) + sw; e = None; sw = 0.0
                d = DIR[w, i]
            if e is None and not halted and wg > 0 and d != 0: e = prev * (1 + 5e-4 * d); sw = 0.0
            if e is not None:
                sw += wg * swm / 1e4 / 21.0; worst = (pl if d > 0 else PH)[w, a:a + 24] if tag == "lo" else pc[w, a:a + 24]
                fl = wg * d * (worst / e - 1) + sw; flc = wg * d * (pc[w, a:a + 24] / e - 1) + sw
            else: fl = Z24; flc = Z24
            mm = Z24 if (mon_closed or skip or i > 1) else met[a:a + 24]; metric = mm + fl; hit = np.flatnonzero(metric <= -g)
            gcum = (flc if e is not None else 0.0) - f0 + real; mpath = mon_val if (mon_closed or skip) else totc[a:a + 24]
            if len(hit):
                k = int(hit[0]); adj = -1.1 * g - float(metric[k]); mf += 1; st["fires"] += 1
                if not fired_wk and k > 0: peakv = max(peakv, float(np.max((mpath + gcum)[:k] if np.ndim(mpath + gcum) else mpath + gcum)))
                fired_wk = True
                if not mon_closed and not skip and i <= 1: mon_val = float(tot[a + k]); mon_closed = True
                if e is not None: real += float(fl[k]) + adj; e = None; sw = 0.0
                else: mon_val += adj
            elif not fired_wk: peakv = max(peakv, float(np.max(mpath + gcum)))
            prev = pc[w, a + 23]
        fend = (wg * d * (prev / e - 1) + sw) if e is not None else 0.0; x = mon_val + (fend - f0 + real); st["weeks"] += 1
        if c + peakv >= target or c + x >= target: return 1, w - s + 1
        c += x
        if c <= floor + pad: return 2, w - s + 1
        hwm = max(hwm, c)
    return 0, 52
def row_t(ML, g, start, wg, always_long):
    r = {}
    for wn in ("W1", "W2"):
        o = {}
        for tag in ("lo", "cl"):
            st = dict(fires=0, weeks=0); res = [ep_t(ML, tag, s, start, 0.10, 0.10, 0.01, None, True, g, wg, -52.0, always_long, st) for s in STARTS[wn]]; rr = np.array([x[0] for x in res]); wk = np.array([x[1] for x in res])
            o[tag] = dict(reach=float((rr == 1).mean()) * 100, fail=float((rr == 2).mean()) * 100, weeks=(int(np.median(wk[rr == 1])) if (rr == 1).any() else 0), fires=st["fires"] / max(st["weeks"], 1) * 52)
        r[f"reach_{wn}"] = round(min(o[t]["reach"] for t in o), 1); r[f"fail_{wn}"] = round(max(o[t]["fail"] for t in o), 1); r[f"weeks_{wn}"] = max(o[t]["weeks"] for t in o); r[f"fires_{wn}"] = round(max(o[t]["fires"] for t in o), 2)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
def row_253(ML, g, start, wg0, carry0, wg_re):
    r = {}
    for wn in ("W1", "W2"):
        o = run253(ML, STARTS[wn], "A", start=start, target=0.10, mdd=0.10, pad=0.01, smin=None, trail=True, g=g, swm=-52.0, wg0=wg0, carry0=carry0, wg_re=wg_re, integ=True)
        r[f"reach_{wn}"] = round(min(o[t]["reach"] for t in o), 1); r[f"fail_{wn}"] = round(max(o[t]["fail"] for t in o), 1); r[f"weeks_{wn}"] = max(o[t]["weeks"] for t in o); r[f"fires_{wn}"] = round(max(o[t]["fires_per52"] for t in o), 2)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 1; k6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
    key = "531466484"; items, cap, g = norm_items(key); _, it0, _, _ = account_items(acct(key)); mm = sum(w for s, i, w in it0 if not i)
    fac = make_fac(items, True, None); MODE["k"] = None; ML = mon_levels(items, cap, fac, mm, [TOP]); ML = {li: ML[TOP] for li in range(len(LV))}
    print(f"1-Step: ガード {g * 100:.1f}%・円クロス {mm:.2f} 倍・cap {cap}", flush=True)
    s0 = 100225.64 / 1e5 - 1; a = row_253(ML, g, s0, 0.36, 0.0, 0.36); b_ = row_t(ML, g, s0, 0.36, True)
    print("照合 (a) Q253 の関数・元の入力(100.0 / 0.0 / 21・36.2 / 30.1 / 21):", tuple(a[k] for k in k6)); print("照合 (b) 新しい関数・常に買い:", tuple(b_[k] for k in k6), flush=True)
    assert tuple(a[k] for k in k6) == (100.0, 0.0, 21, 36.2, 30.1, 21) and tuple(b_[k] for k in k6) == tuple(a[k] for k in k6)
    start = 97115 / 1e5 - 1
    base = row_253(ML, g, start, 0.34, 0.01151, 0.36); v = row_t(ML, g, start, 0.36, False); n0 = row_t(ML, g, start, 0.0, False)
    rows = [dict(form="いまの形(金の買い持ち 0.34 → 0.36)", cells=0, verdict="基準", **base), dict(form="金の順張り 0.36 倍に替える", cells=1, verdict="改善" if ev_ok(base, v) else ("悪化" if worse(base, v) else "影響なし"), **v),
            dict(form="参考: 金なし", cells=0, verdict=("改善" if ev_ok(base, n0) else ("悪化" if worse(base, n0) else "影響なし")) + "(参考)", **n0)]
    D = pd.DataFrame(rows); D.to_csv("results/q320_one_step_gold_tsmom.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 300); print(f"\n== Q320(累積セル {cum} + {N} = {cum + N}・開始 {start * 100:+.3f}%) =="); print(D[["form", *k6, "score", "verdict", "fires_W1", "fires_W2"]].to_string(index=False))

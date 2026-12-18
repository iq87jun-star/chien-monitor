# -*- coding: utf-8 -*-
"""Q316(I-23・docs/244 2026-12-06 登録・セル 1): FTMO 50k の次の段階(開始 0・目標 +5%)で、金の順張り 0.5 倍を「週の初めの累計損益が +2% 以上の週だけ持つ」形にする。
下回っていて金を持っていれば週の初めに決済し、次の月の初日まで休む。模型は Q315 の ep2(7 日の週・金だけなら Q310 / Q311 と同じ値)に門を足した ep3。
使い方: cd research && python3 -W ignore queue/q316_tsmom_gold_next_stage_balance_gate.py <累積セル数>   出力: results/q316_tsmom_gold_next_gate.csv"""
import sys, runpy
_ARGV = list(sys.argv)
M = runpy.run_path("queue/q315_tsmom_btc_added_to_ftmo50k.py", run_name="q315mod")
np, pd = M["np"], M["pd"]; W, STARTS, LV, TOP, MK7, GOLD, Z24 = (M[k] for k in ("W", "STARTS", "LV", "TOP", "MK7", "GOLD", "Z24")); scene, ev_ok, worse = M["scene"], M["ev_ok"], M["worse"]
def ep3(ML, tag, s, start, target, mdd, pad, smin, g, L, wg, swm, gate, st):
    c = float(start); e = None; d = 0.0; sw = 0.0; tmon = None; mkey = None; mf = 0; rest = False
    for w in range(s, s + 52):
        if w >= W or (wg > 0 and (np.isnan(L["pp"][w]) or np.isnan(L["pc"][w, -1]))): return 0, 0
        floor = -mdd; li = TOP if smin is None else int(np.abs(LV - min(max((c - floor) / mdd, smin), 1.0)).argmin()); Mx = ML[li]; has = bool(Mx["has"][w]); met, tot, totc = Mx["met"][tag][w], Mx["tot"][tag][w], Mx["tot"]["cl"][w]
        prev = float(L["pp"][w]) if wg > 0 else 1.0; f0 = (wg * d * (prev / e - 1) + sw) if e is not None else 0.0; real = 0.0
        gate_ok = (gate is None) or (c >= gate)
        if not gate_ok and e is not None: real += wg * d * (prev / e - 1) + sw; e = None; sw = 0.0; rest = True; st["gate_close"] += 1   # 週の初めに +2% を下回る → 決済して次の月初まで休む
        mon_closed = False; skip = not has; mon_val = float(totc[-1]) if has else 0.0; peakv = 0.0; fired_wk = False
        for i in range(7):
            if MK7[w, i] != mkey: mkey = MK7[w, i]; mf = 0
            halted = mf >= 2; a = 24 * i
            if i == 0 and halted: skip = True; mon_val = 0.0
            if MK7[w, i] != tmon:
                tmon = MK7[w, i]; rest = False
                if e is not None: real += wg * d * (prev / e - 1) + sw; e = None; sw = 0.0
                d = float(L["DIR"][w, i])
            if e is None and not halted and wg > 0 and d != 0 and gate_ok and not rest: e = prev * (1 + L["cost"] * d); sw = 0.0
            if e is not None:
                sw += (wg * swm / 1e4 / 21.0) if i < 5 else 0.0
                worst = (L["lo"] if d > 0 else L["hi"])[w, a:a + 24] if tag == "lo" else L["pc"][w, a:a + 24]
                fl = wg * d * (worst / e - 1) + sw; flc = wg * d * (L["pc"][w, a:a + 24] / e - 1) + sw; st["held"] += 1
            else: fl = Z24; flc = Z24
            st["days"] += 1
            mm = Z24 if (mon_closed or skip or i > 1) else met[a:a + 24]; metric = mm + fl; hit = np.flatnonzero(metric <= -g)
            gcum = flc - f0 + real; mpath = mon_val if (mon_closed or skip) else (totc[a:a + 24] if i < 5 else float(totc[-1]))
            if len(hit):
                k = int(hit[0]); adj = -1.1 * g - float(metric[k]); mf += 1; st["fires"] += 1
                if not fired_wk and k > 0: peakv = max(peakv, float(np.max((mpath + gcum)[:k])))
                fired_wk = True
                if not mon_closed and not skip and i <= 1: mon_val = float(tot[a + k]); mon_closed = True
                if e is not None: real += float(fl[k]) + adj; e = None; sw = 0.0
                else: mon_val += adj
            elif not fired_wk: peakv = max(peakv, float(np.max(mpath + gcum)))
            if wg > 0: prev = float(L["pc"][w, a + 23])
        fend = (wg * d * (prev / e - 1) + sw) if e is not None else 0.0; x = mon_val + (fend - f0 + real); st["weeks"] += 1
        if c + peakv >= target or c + x >= target: return 1, w - s + 1
        c += x
        if c <= floor + pad: return 2, w - s + 1
    return 0, 52
def evalrow(ML, g, wg, gate):
    r = {}
    for wn in ("W1", "W2"):
        o = {}
        for tag in ("lo", "cl"):
            st = dict(fires=0, weeks=0, held=0, days=0, gate_close=0); res = [ep3(ML, tag, s, 0.0, 0.05, 0.10, 0.01, 0.5, g, GOLD, wg, -52.0, gate, st) for s in STARTS[wn]]; rr = np.array([x[0] for x in res]); wk = np.array([x[1] for x in res])
            o[tag] = dict(reach=float((rr == 1).mean()) * 100, fail=float((rr == 2).mean()) * 100, weeks=(int(np.median(wk[rr == 1])) if (rr == 1).any() else 0), fires=st["fires"] / max(st["weeks"], 1) * 52, held=st["held"] / max(st["days"], 1) * 100, gate_close=st["gate_close"] / max(st["weeks"], 1) * 52)
        r[f"reach_{wn}"] = round(min(o[t]["reach"] for t in o), 1); r[f"fail_{wn}"] = round(max(o[t]["fail"] for t in o), 1); r[f"weeks_{wn}"] = max(o[t]["weeks"] for t in o)
        r[f"fires_{wn}"] = round(max(o[t]["fires"] for t in o), 2); r[f"held_pct_{wn}"] = round(max(o[t]["held"] for t in o), 1); r[f"gate_close_{wn}"] = round(max(o[t]["gate_close"] for t in o), 2)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 1
    ML, g = scene("521100397", 6.0, True, True, 0.5, None, 1.0)
    b = evalrow(ML, g, 0.0, None); a = evalrow(ML, g, 0.5, None)
    k6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
    print("照合(Q311 金なし 92.4 / 0.0 / 15・65.3 / 0.0 / 20):", [b[k] for k in k6]); print("照合(Q311 金 0.5 倍 93.8 / 1.4 / 12・70.4 / 1.5 / 14):", [a[k] for k in k6], flush=True)
    assert [b[k] for k in k6] == [92.4, 0.0, 15, 65.3, 0.0, 20] and [a[k] for k in k6] == [93.8, 1.4, 12, 70.4, 1.5, 14]
    v = evalrow(ML, g, 0.5, 0.02)
    rows = [dict(form="金なし(基準)", cells=0, verdict="基準", **b), dict(form="金 0.5 倍・門なし(Q311)", cells=0, verdict="悪化(Q311 の行)", **a),
            dict(form="金 0.5 倍・残高 +2% 以上の週だけ", cells=1, verdict="改善" if ev_ok(b, v) else ("悪化" if worse(b, v) else "影響なし"), **v)]
    D = pd.DataFrame(rows); D.to_csv("results/q316_tsmom_gold_next_gate.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 300); print(f"\n== Q316(累積セル {cum} + {N} = {cum + N}) =="); print(D.to_string(index=False))

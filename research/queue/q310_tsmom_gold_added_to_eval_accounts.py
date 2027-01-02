# -*- coding: utf-8 -*-
"""[Q310 の前半は Q253 と同じ(金の日足だけ data_live に変えた)]
docs/244 Q253(2026-11-17 登録「登録して実行」・セル +11): 金の保有の含み損の持ち越しを、日次ガードの余地から引いた口座モデル。
きっかけ: 2026-11-16 の 1-Step のガード発動は、月曜のレグ −1.06% に金の含み損 −1.24%(先週からの持ち越し)が乗って −2.4% に届いた(docs/349 §9h)。
EA のガードは「現在の equity ≤ 当日開始時点の balance × (1 − g)」。balance に含み損益は入らないので、金の含み損はその日の余地を最初から削る(含み益は逆に余地を広げる)。
従来のモデル(Q188 系 run_guard)は月曜のレグだけを g と比べ、金の保有は入れていない(Q233 の評価中の表)か、日次系列として独立に足すだけ(Q190 / Q208)。
対象 = 金の保有を持つ評価中の 3 口座: 1-Step(金 0.36 倍・g 2.4%)/ 宝くじ(金 0.9 倍・g 4%・決済は採用済みの E1)/ FN 14074882(金 0.4 倍・g 4%)。
方法: 金の建値は経路に依存するので、週の無作為抽出ではなく「評価の開始週をずらして、実際の週の並びで 52 週まで進める」。開始週ごとに到達 / 失格 / 未決を数える。
  週 = 月曜のサーバー日の開始から 120 時間(5 日)。日ごとに「月曜レグの当日損益(既存の met)+ 金の含み損益(建値から・スワップ込み)」≤ −g を時間順に判定。
  発動 = 全決済(当日損益 −g × 1.1・従来と同じ約束)・その日は建てない・金は翌サーバー日の開始で建て直す(建値がリセット)。暦の月内 2 回の発動で月末まで新規停止(月曜も金も)。災害 SL(建値 −15%)。
  数量の段階(縮小の下限がある口座)は週の初めの累計から選ぶ。目標は週の途中の最高値(発動より前)でも判定(従来と同じ)。
  金の値動き: (A) 日足(data/XAUUSD_rf.csv・2016〜2026。日中は前日終値のまま・その日の最後に終値 / 安値を反映)= 全期間。(E) 1 時間足(2021-01〜2025-12)= 照合用。
型: 現状(いまの建玉と含み損から始め、建て直しは設計どおりの大きさ)/ 金なし / 建て直しを半分に / 建て直しをいまの大きさに / 参考: 金を独立に足す(従来の扱い)。
候補(セル 11): 1-Step 2・宝くじ いま 3 / 次 2・FN いま 2 / 次 2。判定は Q233 の ev_ok(基準 = 現状)。開始週は重なり合うので、割合は独立な試行の数ではない。
使い方: cd research && python3 -W ignore queue/q253_gold_hold_carry_vs_daily_guard.py   出力: results/q253_gold_carry_*.csv"""
import os, sys
_ARGV = list(sys.argv)
HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, "q233_exit_switch_line_vs_vix_account_model.py"), encoding="utf-8").read().split("\n# ---------------- (A) 本口座後")[0]; n3 = {"__name__": "q233_head", "__file__": os.path.join(HERE, "q233_exit_switch_line_vs_vix_account_model.py")}; exec(compile(_src, "q233_head", "exec"), n3)
np, pd, q = n3["np"], n3["pd"], n3["q"]; norm_items, account_items, acct, make_fac, sim_eval, MODE, PM, LV, NP = (n3[k] for k in ("norm_items", "account_items", "acct", "make_fac", "sim_eval", "MODE", "PM", "LV", "NP"))
paths_fac, scaled, run_guard, P0, P1 = (n3[k] for k in ("paths_fac", "scaled", "run_guard", "P0", "P1")); us_dst = paths_fac.__globals__["us_dst"]; G = 37; COST = 5e-4; SLP = 0.15
# ---------- 金の価格 ----------
DG = pd.read_csv("data_live/XAUUSD_rf.csv"); DG["d"] = pd.to_datetime(DG["timestamp"]).dt.normalize(); DG = DG.drop_duplicates("d", keep="last").set_index("d").sort_index()
H1 = q.load("XAUUSD"); HR = pd.date_range(H1.index[0], H1.index[-1], freq="h"); HC = H1["close"].reindex(HR).ffill(); HL = H1["low"].reindex(HR).fillna(HC)
MONS = pd.date_range(P0 + pd.Timedelta(days=(7 - P0.dayofweek) % 7), P1, freq="7D"); W = len(MONS)
def gold_arrays(kind):
    """週ごとの金の時間別 終値 / 安値 [W, 120] と、週の直前の終値 [W]。kind = 'A'(日足)/ 'E'(1 時間足・範囲外の週は NaN)。"""
    pc = np.full((W, 120), np.nan); pl = np.full((W, 120), np.nan); pp = np.full(W, np.nan)
    for w, d in enumerate(MONS):
        if kind == "E":
            t0 = d - pd.Timedelta(days=1) + pd.Timedelta(hours=21 if us_dst(d) else 22); hrs = pd.date_range(t0, periods=120, freq="h")
            if t0 - pd.Timedelta(hours=1) < HR[0] or hrs[-1] > HR[-1]: continue
            pc[w] = HC.reindex(hrs).values; pl[w] = HL.reindex(hrs).values; pp[w] = float(HC[t0 - pd.Timedelta(hours=1)])
        else:
            prev = DG["close"][:d - pd.Timedelta(days=1)]
            if len(prev) == 0: continue
            last = float(prev.iloc[-1]); pp[w] = last
            for i in range(5):
                dd = d + pd.Timedelta(days=i); sl = slice(24 * i, 24 * i + 24); pc[w, sl] = last; pl[w, sl] = last
                if dd in DG.index: c = float(DG.close[dd]); pc[w, 24 * i + 23] = c; pl[w, 24 * i + 23] = min(float(DG.low[dd]), c); last = c
    return pc, pl, pp
GA = {k: gold_arrays(k) for k in ("A", "E")}
# ---------- 月曜レグ(段階別・暦の週にそろえる) ----------
def mon_levels(items, cap, fac, mult, levels):
    PA = paths_fac(items, None, fac, P0, P1) if cap is None else None; out = {}
    for li in levels:
        lv = LV[li]; P = scaled(PA, lv * mult) if PA is not None else paths_fac([(sy, ix, w * lv * mult) for sy, ix, w in items], cap, fac, P0, P1); D = {pd.Timestamp(p["d"]): p for p in P}
        met = {t: np.zeros((W, 120)) for t in ("lo", "cl")}; tot = {t: np.zeros((W, 120)) for t in ("lo", "cl")}; has = np.zeros(W, bool); off = np.zeros(W, int)
        for w, d in enumerate(MONS):
            o = 7 if us_dst(d) else 6; off[w] = o
            if d not in D: continue
            p = D[d]; has[w] = True
            for t in ("lo", "cl"):
                met[t][w, o:o + G] = p["met"][t]; met[t][w, o + G:48] = p["met"][t][-1]; tot[t][w, o:o + G] = p["tot"][t]; tot[t][w, o + G:] = p["fin"]
        out[li] = dict(met=met, tot=tot, has=has, off=off, P=P)
    return out
MK = np.array([[(d + pd.Timedelta(days=i)).year * 100 + (d + pd.Timedelta(days=i)).month for i in range(5)] for d in MONS]); TOP = len(LV) - 1; Z24 = np.zeros(24)
def episode(ML, tag, s, start, target, mdd, pad, smin, trail, g, swm, wg0, carry0, wg_re, integ, kind, st):
    """開始週 s から 52 週。戻り値: (1 到達 / 2 失格 / 0 未決, 週数)。st に月曜の開始時点の余地の使用率と発動の内訳をためる。"""
    pc, pl, pp = GA[kind]; px = pl if tag == "lo" else pc; c = float(start); hwm = max(c, 0.0); e = None; sw = 0.0; wg = 0.0; mkey = None; mf = 0; fresh = True
    for w in range(s, s + 52):
        if w >= W or np.isnan(pp[w]) or np.isnan(pc[w, -1]): return 0, 0
        floor = (min(hwm, 0.10) - mdd) if trail else -mdd; li = TOP if smin is None else int(np.abs(LV - min(max((c - floor) / mdd, smin), 1.0)).argmin()); M = ML[li]; has = bool(M["has"][w]); met, tot, totc = M["met"][tag][w], M["tot"][tag][w], M["tot"]["cl"][w]
        prev = pp[w]; f0 = (wg * (prev / e - 1) + sw) if e is not None else 0.0; real = 0.0; mon_closed = False; skip = not has; mon_val = float(totc[-1]) if has else 0.0; peakv = 0.0; fired_wk = False
        for i in range(5):
            if MK[w, i] != mkey: mkey = MK[w, i]; mf = 0
            halted = mf >= 2; a = 24 * i
            if i == 0 and halted: skip = True; mon_val = 0.0
            if e is None and not halted:
                wn = wg0 if fresh else wg_re
                if wn > 0:
                    wg = wn; sw = 0.0
                    if fresh and carry0: e = prev / (1 + carry0 / wg); f0 = carry0          # いまの建玉の含み損は開始時点の equity に入っている(二重に引かない)
                    else: e = prev * (1 + COST)
                fresh = False
            if e is not None: sw += wg * swm / 1e4 / 21.0; fl = wg * (px[w, a:a + 24] / e - 1) + sw; flc = wg * (pc[w, a:a + 24] / e - 1) + sw
            else: fl = Z24; flc = Z24
            mm = Z24 if (mon_closed or skip or i > 1) else met[a:a + 24]; today = 0.0; h0 = 0
            if i == 0 and e is not None and integ: st["room"].append(-(wg * (prev / e - 1) + sw) / g)
            while e is not None and integ:                                    # 災害 SL(建値 −15%): 確定して同じ時間に建て直す
                sl = np.flatnonzero(pl[w, a + h0:a + 24] <= e * (1 - SLP))
                if not len(sl): break
                hh = np.flatnonzero((mm + fl + today)[h0:] <= -g)
                if len(hh) and hh[0] <= sl[0]: break
                k = h0 + int(sl[0]); loss = -SLP * wg + sw; real += loss; today += loss; wg = wg_re if wg_re > 0 else wg; e = pc[w, a + k] * (1 + COST); sw = 0.0; h0 = k + 1; st["sl"] += 1
                fl = fl.copy(); flc = flc.copy(); fl[:k + 1] = 0.0; flc[:k + 1] = 0.0; fl[k + 1:] = wg * (px[w, a + k + 1:a + 24] / e - 1); flc[k + 1:] = wg * (pc[w, a + k + 1:a + 24] / e - 1)
                if h0 >= 24: break
            metric = mm + ((fl + today) if integ else 0.0); hit = np.flatnonzero(metric[h0:] <= -g) if h0 < 24 else []
            gcum = ((flc if e is not None else 0.0) - f0 + real) if True else 0.0; mpath = mon_val if (mon_closed or skip) else totc[a:a + 24]
            if len(hit):
                k = h0 + int(hit[0]); adj = -1.1 * g - float(metric[k]); mf += 1; mmk = float(mm[k]); glk = float(fl[k] + today) if integ else 0.0
                st["fires"].append((i, mmk <= -g, mmk < 0.0, glk)); 
                if not fired_wk and k > 0: peakv = max(peakv, float(np.max((mpath + gcum)[:k] if np.ndim(mpath + gcum) else mpath + gcum)))
                fired_wk = True
                if not mon_closed and not skip and i <= 1: mon_val = float(tot[a + k]); mon_closed = True
                if integ and e is not None: real += float(fl[k]) + adj; e = None; sw = 0.0
                else: mon_val += adj
            elif not fired_wk: peakv = max(peakv, float(np.max(mpath + gcum)))
            prev = pc[w, a + 23]
        fend = (wg * (prev / e - 1) + sw) if e is not None else 0.0; x = mon_val + (fend - f0 + real); st["weeks"] += 1
        if c + peakv >= target or c + x >= target: return 1, w - s + 1
        c += x
        if c <= floor + pad: return 2, w - s + 1
        hwm = max(hwm, c)
    return 0, 52
def run(ML, starts, kind, **kw):
    out = {}
    for tag in ("lo", "cl"):
        st = dict(room=[], fires=[], weeks=0, sl=0); res = [episode(ML, tag, s, kind=kind, st=st, **kw) for s in starts]; r = np.array([x[0] for x in res]); wk = np.array([x[1] for x in res])
        rm = np.array(st["room"]) if st["room"] else np.zeros(1); fr = st["fires"]; n = max(st["weeks"], 1)
        out[tag] = dict(reach=float((r == 1).mean()) * 100, fail=float((r == 2).mean()) * 100, weeks=(int(np.median(wk[r == 1])) if (r == 1).any() else 0), n=len(starts), fires_per52=len(fr) / n * 52, mon_alone=sum(1 for f in fr if f[0] <= 1 and f[1]) / n * 52,
                        mon_with_gold=sum(1 for f in fr if f[0] <= 1 and not f[1] and f[2]) / n * 52, gold_only=sum(1 for f in fr if not (f[0] <= 1 and f[2])) / n * 52, room25=float((rm >= 0.25).mean()) * 100, room50=float((rm >= 0.5).mean()) * 100, room75=float((rm >= 0.75).mean()) * 100, sl=st["sl"])
    return out
# ---------------- Q310 ----------------
# docs/244 Q310(2026-12-04 登録・ユーザー「登録実行」・セル 10): 評価中の 5 口座に金の順張り(TSMOM XAUUSD)を 0.25 / 0.5 倍で足す。Q253 の模型を向きつき・月ごとの建て直しに一般化。
# 使い方: cd research && python3 -W ignore queue/q310_tsmom_gold_added_to_eval_accounts.py <累積セル数>   出力: results/q310_tsmom_gold_eval.csv
PH = np.full((W, 120), np.nan)
for w, d in enumerate(MONS):                                                  # 日足の高値(売りの時の最悪値)
    prev = DG["close"][:d - pd.Timedelta(days=1)]
    if len(prev) == 0: continue
    last = float(prev.iloc[-1])
    for i in range(5):
        dd = d + pd.Timedelta(days=i); PH[w, 24 * i:24 * i + 24] = last
        if dd in DG.index: c = float(DG.close[dd]); PH[w, 24 * i + 23] = max(float(DG.high[dd]), c); last = c
okA = ~np.isnan(GA["A"][2]); idx = np.arange(W)
STARTS = {"W1": [s for s in idx if MONS[s] >= PM and s + 52 <= W and okA[s]], "W2": [s for s in idx if MONS[s] < PM and s + 52 <= W and MONS[s + 51] < PM and okA[s]]}   # Q253 と同じ
mpx = DG["close"].resample("ME").last().dropna(); sig = sum(np.sign(mpx.pct_change(lb)) for lb in (1, 3, 6, 12)); POS = np.sign(sig).shift(1); POS.index = POS.index.to_period("M")   # tsmom_cell と同じ
DIR = np.array([[float(POS.get(pd.Period(f"{k // 100}-{k % 100:02d}", "M"), 0.0)) if not np.isnan(POS.get(pd.Period(f"{k // 100}-{k % 100:02d}", "M"), np.nan)) else 0.0 for k in row] for row in MK])
def ep(ML, tag, s, start, target, mdd, pad, smin, g, wg, swm, st):
    pc, pl, pp = GA["A"]; c = float(start); hwm = max(c, 0.0); e = None; d = 0.0; sw = 0.0; mkey = None; mf = 0; tmon = None
    for w in range(s, s + 52):
        if w >= W or np.isnan(pp[w]) or np.isnan(pc[w, -1]): return 0, 0
        floor = -mdd; li = TOP if smin is None else int(np.abs(LV - min(max((c - floor) / mdd, smin), 1.0)).argmin()); M = ML[li]; has = bool(M["has"][w]); met, tot, totc = M["met"][tag][w], M["tot"][tag][w], M["tot"]["cl"][w]
        prev = pp[w]; f0 = (wg * d * (prev / e - 1) + sw) if e is not None else 0.0; real = 0.0; mon_closed = False; skip = not has; mon_val = float(totc[-1]) if has else 0.0; peakv = 0.0; fired_wk = False
        for i in range(5):
            if MK[w, i] != mkey: mkey = MK[w, i]; mf = 0
            halted = mf >= 2; a = 24 * i
            if i == 0 and halted: skip = True; mon_val = 0.0
            if MK[w, i] != tmon:                                              # 月の初日: 決済して向きを決め直す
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
                k = int(hit[0]); adj = -1.1 * g - float(metric[k]); mf += 1; mmk = float(mm[k]); st["fires"].append((i, mmk <= -g, mmk < 0.0))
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
def runx(ML, starts, **kw):
    out = {}
    for tag in ("lo", "cl"):
        st = dict(fires=[], weeks=0); res = [ep(ML, tag, s, st=st, **kw) for s in starts]; r = np.array([x[0] for x in res]); wk = np.array([x[1] for x in res]); n = max(st["weeks"], 1); fr = st["fires"]
        out[tag] = dict(reach=float((r == 1).mean()) * 100, fail=float((r == 2).mean()) * 100, weeks=(int(np.median(wk[r == 1])) if (r == 1).any() else 0), fires=len(fr) / n * 52,
                        mon_alone=sum(1 for f in fr if f[0] <= 1 and f[1]) / n * 52, with_gold=sum(1 for f in fr if f[0] <= 1 and not f[1] and f[2]) / n * 52, gold_only=sum(1 for f in fr if not (f[0] <= 1 and f[2])) / n * 52)
    return out
def worse(b, v): return bool(any(v[f"reach_{w}"] < b[f"reach_{w}"] - 1.0 or v[f"fail_{w}"] > b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")))
def ev_ok(b, v): return bool(all(v[f"reach_{w}"] >= b[f"reach_{w}"] - 1.0 and v[f"fail_{w}"] <= b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")) and any(v[f"reach_{w}"] >= b[f"reach_{w}"] + 2.0 or v[f"fail_{w}"] <= b[f"fail_{w}"] - 2.0 for w in ("W1", "W2")))
def scene(key, mm, skew, tilt, smin, mode, fi):
    items, cap, g = norm_items(key); items = [(s_, i, (w * fi if i else w)) for s_, i, w in items]; fac = make_fac(items, skew, 0.5 if tilt else None); levels = list(range(len(LV))) if smin is not None else [TOP]
    MODE["k"] = mode; ML = mon_levels(items, None, fac, mm, levels); MODE["k"] = None; return {li: ML[li if li in ML else TOP] for li in range(len(LV))}, g
def evalrow(ML, g, start, target, pad, smin, wg, swm):
    r = {}
    for wn in ("W1", "W2"):
        o = runx(ML, STARTS[wn], start=start, target=target, mdd=0.10, pad=pad, smin=smin, g=g, wg=wg, swm=swm)
        r[f"reach_{wn}"] = round(min(o[t]["reach"] for t in o), 1); r[f"fail_{wn}"] = round(max(o[t]["fail"] for t in o), 1); r[f"weeks_{wn}"] = max(o[t]["weeks"] for t in o)
        for k in ("fires", "mon_alone", "with_gold", "gold_only"): r[f"{k}_{wn}"] = round(max(o[t][k] for t in o), 2)
    r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1); return r
#  表示名, キー, 倍率, SKEW, 200 日線, 縮小の下限, 決済, 指数の係数, 開始(2026-12-04 朝), 目標, 停止線の手前幅, スワップ bps/月
SC = [("FTMO 0397", "521100397", 6.0, False, True, 0.5, None, 1.0, 53260 / 5e4 - 1, 0.10, 0.01, -52.0), ("FTMO 7058", "531407058", 6.0, True, True, 0.5, None, 1.0, 50919 / 5e4 - 1, 0.10, 0.01, -52.0),
      ("トパーズ", "6104739", 8.0, True, True, 0.5, "E1", 0.5, 34570009 / 35e6 - 1, 0.08, 0.01, 0.0), ("ルビー", "6104736", 8.35, True, True, 0.5, "E1", 1.0, 9848319 / 1e7 - 1, 0.08, 0.01, 0.0),
      ("パール", "6071612", 5.57, True, True, 0.5, "E1", 1.0, 4972557 / 5e6 - 1, 0.08, 0.01, 0.0)]
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 10; rows = []
    print("開始週の数:", {k: len(v) for k, v in STARTS.items()}, "・金の向き(月): 買い", int((POS > 0).sum()), "売り", int((POS < 0).sum()), "なし", int((POS == 0).sum()), flush=True)
    MLc, gc = scene("531343523", 8.0, True, True, 0.5, "E1", 1.0); c0 = evalrow(MLc, gc, 0.0, 0.05, 0.005, 0.5, 0.0, -52.0)            # 照合: Q253 宝くじ 次・金なし
    print("照合(Q253 宝くじ 次・金なし = 82.4 / 0.0 / 11・60.7 / 0.0 / 13):", {k: c0[k] for k in ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")}, flush=True)
    assert (c0["reach_W1"], c0["fail_W1"], c0["weeks_W1"], c0["reach_W2"], c0["fail_W2"], c0["weeks_W2"]) == (82.4, 0.0, 11, 60.7, 0.0, 13), c0
    for nm, key, mm, skew, tilt, smin, mode, fi, start, target, pad, swm in SC:
        ML, g = scene(key, mm, skew, tilt, smin, mode, fi); b = None
        for wg in (0.0, 0.25, 0.5):
            r = evalrow(ML, g, start, target, pad, smin, wg, swm)
            if wg == 0.0: b = r
            rows.append(dict(acct=nm, size=wg, start_pct=round(start * 100, 2), guard_pct=round(g * 100, 1), cells=0 if wg == 0 else 1, verdict="基準(足さない)" if wg == 0 else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし")), **r))
        print("done", nm, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q310_tsmom_gold_eval.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200)
    print(f"\n== Q310(累積セル {cum} + {N} = {cum + N}・到達 % / 失格 % / 中央の週数・W1 = 2021-08〜の開始週・W2 = それ以前・発動は 52 週あたり) =="); print(D[["acct", "size", "start_pct", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "verdict", "fires_W1", "with_gold_W1", "gold_only_W1", "fires_W2", "with_gold_W2", "gold_only_W2"]].to_string(index=False))
    print("\n選び方(口座ごと・改善の型の中で score 最大):")
    for nm in D.acct.unique():
        x = D[(D.acct == nm) & (D.verdict == "改善")]; print(f"  {nm}: " + (f"{float(x.sort_values('score').iloc[-1]['size'])} 倍(score {float(x.score.max())}・基準 {float(D[(D.acct == nm) & (D['size'] == 0)].score.iloc[0])})" if len(x) else "足さない(改善の型なし)"))
    print(f"\nセルの判定: 改善 {int((D.verdict == '改善').sum())}・影響なし {int((D.verdict == '影響なし').sum())}・悪化 {int((D.verdict == '悪化').sum())} / {N}")

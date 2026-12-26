# -*- coding: utf-8 -*-
"""docs/244 Q302(2026-11-30 登録・毎朝の改良検証・台帳 I-13・セル 16): 1-Step の再開 — 「余裕に応じた縮小(下限 0.25)」と「月曜の倍率を上げる」を組にした形。
枠組み・開始・基準は Q293(docs/535)と同じ(Q271 の再現: 過去の各週から 52 週・追随型の失格線・EA の全停止 = 失格線 + 1%・1 日リスク上限 2.5%・SKEW・金の保有込み・11 月の発動 3 回)。
型: 月曜の倍率 {× 1.0, × 1.25, × 1.5} × 数量 {満額, 余裕比例・下限 0.25} × 金 {そのまま 0.36 倍, 金なし}。基準 = × 1.0・満額・金そのまま。× 1.0 の 3 型は Q293 の再計算(セル 0)。金の場面 = 実績のまま・横ばい。
判定: ev_ok →「変更候補」/ 2 期間のどこかで 到達 −1 超 or 失格 +1 超 →「悪化」/ それ以外「差なし」。選び方: 2 場面とも変更候補の型の中で net の合計が最大。無ければいまの設定のまま再開。
使い方: cd research && python3 -W ignore queue/q302_one_step_restart_multiplier_with_shrink.py <累積セル数>   出力: results/q302_one_step_restart_mult.csv"""
import os, sys
_ARGV = list(sys.argv); HERE = os.path.dirname(os.path.abspath(__file__))
_s = open(os.path.join(HERE, "q271_one_step_gold_from_current_state.py"), encoding="utf-8").read().split('if __name__ == "__main__":')[0]
q = {"__name__": "q271_head", "__file__": os.path.join(HERE, "q271_one_step_gold_from_current_state.py")}; sys.argv = sys.argv[:1]; exec(compile(_s, "q271_head", "exec"), q)
np, pd, n5, setup, scenario, STARTS, items, cap, g, mm, fac, LV, MODE, mon_levels, GA, gold_arrays, ev_ok, WG, SWM = (q[k] for k in ("np", "pd", "n5", "setup", "scenario", "STARTS", "items", "cap", "g", "mm", "fac", "LV", "MODE", "mon_levels", "GA", "gold_arrays", "ev_ok", "WG", "SWM")); episode = n5["episode"]
def mkf(t0): t0 = pd.Timestamp(t0); return np.array([[(t0 + pd.Timedelta(days=7 * j + i)).year * 100 + (t0 + pd.Timedelta(days=7 * j + i)).month for i in range(5)] for j in range(53)])
START = 95432.0 / 1e5 - 1; HWM = 102813.25 / 1e5 - 1
def one(ML, start, smin, w0, wr):
    kw = dict(start=start, target=0.10, mdd=0.10, pad=0.01, smin=smin, trail=True, g=g, swm=SWM, wg0=w0, carry0=0.0, wg_re=wr, integ=True); r = {}
    for wn in ("W1", "W2"):
        o = {}
        for tag in ("lo", "cl"):
            st = dict(room=[], fires=[], weeks=0, sl=0); res = [episode(ML, tag, s, kind="A", st=st, **kw) for s in STARTS[wn]]; rr = np.array([x[0] for x in res]); wk = np.array([x[1] for x in res])
            o[tag] = dict(reach=float((rr == 1).mean()) * 100, fail=float((rr == 2).mean()) * 100, weeks=(int(np.median(wk[rr == 1])) if (rr == 1).any() else 0), fail8=float(((rr == 2) & (wk <= 8)).mean()) * 100, fires=len(st["fires"]) / max(st["weeks"], 1) * 52)
        r[f"reach_{wn}"] = round(min(o[t]["reach"] for t in o), 1); r[f"fail_{wn}"] = round(max(o[t]["fail"] for t in o), 1); r[f"weeks_{wn}"] = max(o[t]["weeks"] for t in o); r[f"fail8_{wn}"] = round(max(o[t]["fail8"] for t in o), 1); r[f"fires_{wn}"] = round(max(o[t]["fires"] for t in o), 2)
    r["n_W1"] = len(STARTS["W1"]); r["n_W2"] = len(STARTS["W2"]); return r
def worse(b, v): return bool(any(v[f"reach_{w}"] < b[f"reach_{w}"] - 1.0 or v[f"fail_{w}"] > b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")))
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 16; rows = []; KS = (1.0, 1.25, 1.5); ML = {}
    for k in KS:
        MODE["k"] = None; A = mon_levels(items, cap, fac, mm * k, list(range(len(LV)))); TOP = len(LV) - 1; ML[k] = (A, {li: A[TOP] for li in range(len(LV))}); print("levels built", k, flush=True)
    ref = pd.read_csv("results/q293_one_step_restart.csv"); q["MKF"] = mkf("2026-11-30"); SIZES = [("満額", None), ("余裕比例・下限 0.25", 0.25)]; GOLD = [("金そのまま(0.36 倍)", WG), ("金なし", 0.0)]
    for sn, dr in (("実績のまま", None), ("横ばい(年率 0%)", 0.0)):
        n5["DG"] = scenario(dr); GA["A"] = gold_arrays("A"); setup(HWM, 3, 3, True); b = None
        for k in KS:
            MLA, MLF = ML[k]
            for gn, w in GOLD:
                for zn, smin in SIZES:
                    r = one(MLF if smin is None else MLA, START, smin, w, w); isb = (k == 1.0 and smin is None and w == WG)
                    if isb: b = r
                    if k == 1.0:
                        y = ref[(ref.scenario == sn) & (ref.gold == gn) & (ref["size"] == zn)].iloc[0]; assert all(abs(r[c] - y[c]) < 0.11 for c in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")), (sn, gn, zn, r, y.to_dict())
                    rows.append(dict(scenario=sn, mult_factor=k, mon_mult=round(mm * k, 2), gold=gn, size=zn, cells=0 if k == 1.0 else 1, verdict="基準" if isb else ("変更候補" if ev_ok(b, r) else ("悪化" if worse(b, r) else "差なし")), net=round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1), **r)); print("done", sn, k, gn, zn, r, flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q302_one_step_restart_mult.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 40)
    print(f"\n== Q302(累積セル {cum} + {N} = {cum + N}・開始 {START * 100:+.2f}%・最高 {HWM * 100:+.2f}%・全停止 {(HWM - 0.09) * 100:+.2f}%・g {g * 100:.1f}%・月曜の元の倍率 {mm:.2f}・照合: × 1.0 の 8 行は Q293 と一致・到達 % / 失格 % / 中央の週数 / 8 週以内の全停止 % / 年の発動回数) =="); print(D[["scenario", "mult_factor", "gold", "size", "reach_W1", "fail_W1", "weeks_W1", "fail8_W1", "fires_W1", "reach_W2", "fail_W2", "weeks_W2", "fail8_W2", "fires_W2", "net", "verdict", "cells"]].to_string(index=False))
    print("\n選び方(2 つの金の場面の両方で変更候補の型・net の 2 場面合計):"); ok = []
    for (k, gn, zn), x in D[D.verdict != "基準"].groupby(["mult_factor", "gold", "size"], sort=False):
        if (x.verdict == "変更候補").all(): ok.append((round(float(x.net.sum()), 1), k, gn, zn))
    print("  基準の net 合計:", round(float(D[D.verdict == "基準"].net.sum()), 1), "| 該当:", sorted(ok, reverse=True) if ok else "なし → いまの設定のまま再開")
    x = D[D.cells == 1]; print(f"\n新しいセルの判定: 変更候補 {int((x.verdict == '変更候補').sum())}・差なし {int((x.verdict == '差なし').sum())}・悪化 {int((x.verdict == '悪化').sum())} / {N}")

# -*- coding: utf-8 -*-
"""Q314(docs/244 2026-12-05 登録・ユーザー「登録実行」): The5ers Hyper Growth 20k を 2026-12-05 の公式ページの規則で試算し直す(診断・セル 0)。
帳簿・乱数・出金の置き方は docs/397・Q313 と同じ。単位は「口座の大きさ = 1」。
第 1 段階: 目標 +10%(期限なし)→ 通過で基準を取り直し出金口座へ(同じ大きさ)。失格 = 基準 −6% 固定・1 日の損失は −3% で打ち切り。取り分 75%。
H0: 出金条件なし。H1: 一貫性(最良日 ≤ 前回の出金からの利益の 50%)+ 1 回の出金は取り分で $1,000 まで・$250 未満は出さない。
使い方: cd research && python3 -W ignore queue/q314_the5ers_hyper_growth_2026-12.py → results/q314_the5ers_hyper_growth_2026-12.csv"""
import os, sys, runpy
_Q = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(_Q); sys.path.insert(0, ROOT)
from forward.portfolio_sim import *
FX = 158.0; N = 6000; BLOCK = 5; MONTHS = 36; DAYS = 21 * MONTHS; SEED = 44
def simulate(c):
    rng = np.random.default_rng(SEED); T = len(R(legs()["mon4"])); nb = T - BLOCK + 1
    stt = rng.integers(0, nb, size=(N, DAYS // BLOCK + 1)); IDX = (stt[:, :, None] + np.arange(BLOCK)[None, None, :]).reshape(N, -1)[:, :DAYS]
    cf = R(book(c["book"]))[IDX] * c.get("scale", 1.0); mdd = c["mdd"]; dll = c.get("dll"); usd = c["usd"]; sp = c["split"]
    kp = c.get("keep", 0.1); pf = c.get("pay_frac", 0.5); gate = c.get("gate"); cap = c.get("cap_usd"); mn = c.get("min_usd"); tgt = c.get("eval_target")
    e = np.ones(N); failed = np.zeros(N, bool); funded = np.full(N, tgt is None); fund_m = np.full(N, -1)
    paid = np.zeros((N, MONTHS)); cum = np.zeros(N); best = np.zeros(N); skips = 0; tries = 0
    for t in range(DAYS):
        act = ~failed; ret = cf[:, t]
        if dll: ret = np.clip(ret, -dll, None)
        e_prev = e.copy(); e = np.where(act, e * (1 + ret), e); failed |= act & (e <= 1.0 - mdd)
        d = np.where(act & funded, e - e_prev, 0.0); cum += d; best = np.maximum(best, d)
        if tgt is not None:
            hit = act & ~failed & ~funded & (e >= 1.0 + tgt); funded |= hit; e[hit] = 1.0; fund_m[hit] = t // 21
        if (t + 1) % 21 == 0:
            m = (t + 1) // 21 - 1; ok = funded & ~failed
            w = np.where(ok, np.maximum(e - (1 + kp), 0.0) * pf, 0.0)
            if cap: w = np.minimum(w, cap / (usd * sp))
            if mn: w = np.where(w * usd * sp >= mn, w, 0.0)
            if gate is not None:
                tries += int((w > 0).sum()); blocked = (w > 0) & (best > gate * np.maximum(cum, 1e-9)); skips += int(blocked.sum()); w = np.where(blocked, 0.0, w)
            paid[:, m] = w * usd * FX * sp; e -= w; pay = w > 0; cum[pay] = 0.0; best[pay] = 0.0
    p36 = paid.sum(1)
    return dict(reach=funded.mean() * 100, fund_med_m=(float(np.median(fund_m[fund_m >= 0])) + 1 if (fund_m >= 0).any() else None), fail=failed.mean() * 100,
                alive36=(~failed).mean() * 100, pay12=paid[:, :12].sum(1).mean() / 1e4, pay36=p36.mean() / 1e4, pay36_med=float(np.median(p36)) / 1e4,
                pay36_p0=(p36 <= 0).mean() * 100, steady_m=float(paid[:, 12:24].mean(1).mean()) / 1e4, gate_skip=(skips / tries * 100 if tries else None))
A9 = {"a9": 1.0}; MON4 = {"mon4": 1.0}
BOOKS = [("A 案 ×1.5", A9, 1.5), ("A 案 ×1.0", A9, 1.0), ("Mon4 ×2.0", MON4, 2.0)]
BASE = dict(mdd=0.06, dll=0.03, split=0.75, usd=20e3, eval_target=0.10)
RULES = [("H0 出金条件なし", {}), ("H1 一貫性 50% + 1 回 $1,000 上限", dict(gate=0.50, cap_usd=1000.0, min_usd=250.0))]
FEE = 260.0
if __name__ == "__main__":
    M = runpy.run_path(os.path.join(_Q, "instant_candidates_2026-11.py"), run_name="q397")
    c397 = [x for x in M["CANDS"] if x[0].startswith("The5ers Hyper Growth 20k(")][0][1]; r397 = M["simulate"](c397)
    mine = simulate(dict(book=A9, scale=1.5, mdd=0.06, dll=0.03, split=0.75, usd=20e3))
    print(f"照合(第 1 段階なし・条件なし): こちら 失格 {mine['fail']:.2f}%・{mine['pay36']:.2f} 万 / 元のコード(今のデータ)失格 {r397['fail']:.2f}%・{r397['pay36']:.2f} 万(11/4 の記録 17.9%・42.7 万)", flush=True)
    assert abs(mine["fail"] - r397["fail"]) < 1e-9 and abs(mine["pay36"] - r397["pay36"]) < 1e-6
    rows = []
    for rn, rc in RULES:
        for bn, bk, sc in BOOKS:
            r = simulate(dict(book=bk, scale=sc, **BASE, **rc)); fee = FEE * FX / 1e4
            r.update(rule=rn, book=bn, fee_man=round(fee, 1), net36=r["pay36"] - fee, ev_per_fee=r["pay36"] / fee, net36_x2=2 * (r["pay36"] - fee),
                     candidate=bool((r["pay36"] - fee) >= 167.0 or (r["pay36"] / fee >= 10.0 and r["fail"] <= 25.0))); rows.append(r)
    D = pd.DataFrame(rows); D.to_csv(os.path.join(ROOT, "results", "q314_the5ers_hyper_growth_2026-12.csv"), index=False)
    pd.set_option("display.width", 300); pd.set_option("display.float_format", lambda v: f"{v:.1f}")
    print(D[["rule", "book", "reach", "fund_med_m", "fail", "alive36", "pay12", "pay36", "pay36_med", "pay36_p0", "steady_m", "gate_skip", "fee_man", "net36", "ev_per_fee", "net36_x2", "candidate"]].to_string(index=False))
    print("候補に入る行:", int(D.candidate.sum()))

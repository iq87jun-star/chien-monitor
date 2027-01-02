# -*- coding: utf-8 -*-
"""Q313(docs/244 2026-12-05 登録・ユーザー「登録実行」): CTI Instant / Direct Funding を 2026-12-05 の公式ページの規則で試算し直す(診断・セル 0)。
帳簿・乱数・出金の置き方は docs/397(instant_candidates_2026-11.py)と同じ。単位は「開始残高 = 1」。
Instant S0: 拡大しない・取り分 50%・開始から出金。S1: 出金は拡大後だけ。+10% かつ 一貫性(最良日 ≤ 累積利益 × 0.20)で口座が倍(基準 2)・取り分 70%・失格の線は 2 − 0.06(額は据え置き)。
Direct: 最初から全額・取り分 70%・拡大しない。
使い方: cd research && python3 -W ignore queue/q313_cti_rules_2026-12.py → results/q313_cti_rules_2026-12.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from forward.portfolio_sim import *
FX = 158.0; N = 6000; BLOCK = 5; MONTHS = 36; DAYS = 21 * MONTHS; SEED = 44
def simulate(c):
    rng = np.random.default_rng(SEED); T = len(R(legs()["mon4"])); nb = T - BLOCK + 1
    stt = rng.integers(0, nb, size=(N, DAYS // BLOCK + 1)); IDX = (stt[:, :, None] + np.arange(BLOCK)[None, None, :]).reshape(N, -1)[:, :DAYS]
    cf = R(book(c["book"]))[IDX] * c.get("scale", 1.0); mdd = c["mdd"]; bal = c["balance_jpy"]; kp = c.get("keep", 0.1); pf = c.get("pay_frac", 0.5)
    sp0 = c["split"]; sp1 = c.get("split_up", sp0); up = c.get("upscale")   # up = dict(at=0.10, gate=0.20)
    e = np.ones(N); basel = np.ones(N); flo = np.full(N, 1.0 - mdd); failed = np.zeros(N, bool); scaled = np.zeros(N, bool)
    paid = np.zeros((N, MONTHS)); best = np.zeros(N); scale_m = np.full(N, -1)
    for t in range(DAYS):
        act = ~failed
        e_prev = e.copy(); e = np.where(act, e * (1 + cf[:, t]), e); failed |= act & (e <= flo)
        best = np.maximum(best, np.where(act & ~scaled, e - e_prev, 0.0))
        if up is not None:
            hit = act & ~failed & ~scaled & (e >= 1.0 + up["at"]) & (best <= up["gate"] * np.maximum(e - 1.0, 1e-9))
            e[hit] += 1.0; basel[hit] = 2.0; flo[hit] = 2.0 - mdd; scaled |= hit; scale_m[hit] = t // 21
        if (t + 1) % 21 == 0:
            m = (t + 1) // 21 - 1; ok = ~failed & (scaled if (up is not None and c.get("pay_after_up")) else True)
            w = np.where(ok, np.maximum(e - basel * (1 + kp), 0.0) * pf, 0.0)
            paid[:, m] = w * bal * np.where(scaled, sp1, sp0); e -= w
    p36 = paid.sum(1)
    return dict(fail=failed.mean() * 100, alive36=(~failed).mean() * 100, scaled=scaled.mean() * 100 if up is not None else None,
                scale_med_m=(float(np.median(scale_m[scaled])) + 1 if (up is not None and scaled.any()) else None),
                pay12=paid[:, :12].sum(1).mean() / 1e4, pay36=p36.mean() / 1e4, pay36_med=float(np.median(p36)) / 1e4, pay36_p0=(p36 <= 0).mean() * 100,
                first_pay_med_m=float(np.median(np.where((paid > 0).any(1), (paid > 0).argmax(1) + 1, np.nan)[(paid > 0).any(1)])) if (paid > 0).any() else None,
                steady_m=float(paid[:, 12:24].mean(1).mean()) / 1e4)
A9 = {"a9": 1.0}; MON4 = {"mon4": 1.0}
BOOKS = [("A 案 ×1.5", A9, 1.5), ("A 案 ×1.0", A9, 1.0), ("Mon4 ×2.0", MON4, 2.0)]
PLANS = [  # 名前, 開始残高 USD, 費用 USD, 設定
 ("CTI Instant 80k S0(拡大なし・50%)", 40e3, 1599, dict(split=0.5)),
 ("CTI Instant 80k S1(拡大後 70%・線の額は据え置き)", 40e3, 1599, dict(split=0.5, split_up=0.7, upscale=dict(at=0.10, gate=0.20), pay_after_up=True)),
 ("CTI Instant 10k S0", 5e3, 259, dict(split=0.5)),
 ("CTI Instant 10k S1", 5e3, 259, dict(split=0.5, split_up=0.7, upscale=dict(at=0.10, gate=0.20), pay_after_up=True)),
 ("CTI Direct 80k(70%)", 80e3, 3999, dict(split=0.7)),
 ("CTI Direct 10k(70%)", 10e3, 399, dict(split=0.7)),
]
if __name__ == "__main__":
    ref = simulate(dict(book=A9, scale=1.5, mdd=0.06, split=0.8, balance_jpy=40e3 * FX))
    print(f"照合(docs/397 CTI Instant 80k + A 案 ×1.5・取り分 80% = 失格 20.4%・36 か月 87.3 万): 失格 {ref['fail']:.1f}%・{ref['pay36']:.1f} 万", flush=True)
    import runpy; M = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "instant_candidates_2026-11.py"), run_name="q397")   # 11/4 以降に日次データが延びたため、同じ元のコードを今のデータで流した値と照合する(docs/556 §4)
    r397 = M["simulate"]([x for x in M["CANDS"] if x[0].startswith("CTI Instant Funding 80k(")][0][1])
    print(f"  元のコード(今のデータ): 失格 {r397['fail']:.2f}%・{r397['pay36']:.2f} 万(11/4 の記録: 20.37%・87.28 万)", flush=True)
    assert abs(ref["fail"] - r397["fail"]) < 1e-9 and abs(ref["pay36"] - r397["pay36"]) < 1e-6, (ref, r397)
    rows = []
    for pn, b0, fee_usd, pc in PLANS:
        for bn, bk, sc in BOOKS:
            r = simulate(dict(book=bk, scale=sc, mdd=0.06, balance_jpy=b0 * FX, **pc)); fee = fee_usd * FX / 1e4
            r.update(plan=pn, book=bn, fee_usd=fee_usd, fee_man=round(fee, 1), net36=r["pay36"] - fee, ev_per_fee=r["pay36"] / fee,
                     candidate=bool((r["pay36"] - fee) >= 167.0 or (r["pay36"] / fee >= 10.0 and r["fail"] <= 25.0))); rows.append(r)
    D = pd.DataFrame(rows); D.to_csv(os.path.join(ROOT, "results", "q313_cti_rules_2026-12.csv"), index=False)
    pd.set_option("display.width", 300); pd.set_option("display.float_format", lambda v: f"{v:.1f}")
    print(D[["plan", "book", "fail", "alive36", "scaled", "scale_med_m", "first_pay_med_m", "pay12", "pay36", "pay36_med", "pay36_p0", "steady_m", "fee_man", "net36", "ev_per_fee", "candidate"]].to_string(index=False))
    print("候補に入る行:", int(D.candidate.sum()))

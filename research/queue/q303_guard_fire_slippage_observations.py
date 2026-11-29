# -*- coding: utf-8 -*-
"""docs/244 Q303(2026-11-30 登録・毎朝の改良検証・台帳 I-14・診断・セル 0): 全決済ガードが発動した時のすべりの実測。
観測の定義: 2026-10-01 以降の 10 口座の約定記録(ops_inbox の positions.csv)から、「同じ 2 分以内に 2 本以上が同時に決済され、その日の確定損が日の開始残高の 2.0% 以上」の日を発動の候補とする。
日の開始残高 = 最新の残高(equity_log の最後の行)− その日以降に決済された全建玉の確定損益の合計。すべり(ポイント)= 確定損 % − その日のガードの幅 %(幅は docs/241 から WIDTH に写す。候補を docs/241 と突き合わせて確定)。
数字の使い方: 観測 5 件以上なら (a) 経験分布 (b) 指数分布(平均 = 観測の平均)で、Fintokei 3 口座 × T0〜T3 の年あたりの 3% 超えの見込み回数 = 年の発動回数(Q299)× P(すべり × 係数 > 3.0 − 幅)。
使い方: cd research && python3 -I queue/q303_guard_fire_slippage_observations.py [detect]   出力: results/q303_guard_slippage_obs.csv・results/q303_over3_expected.csv"""
import os, sys, math
import pandas as pd, numpy as np
ROOT = "ops_inbox"; ACCTS = ["6104739", "6104736", "6071612", "14166201", "14074882", "11988011", "531466484", "531407058", "531343523", "521100397"]
def candidates():
    out = []
    for a in ACCTS:
        P = pd.read_csv(os.path.join(ROOT, a, "positions.csv")); E = pd.read_csv(os.path.join(ROOT, a, "equity_log.csv"))
        if not len(P): continue
        P["ct"] = pd.to_datetime(P.close_time.astype(str).str.replace(".", "-", regex=False)); P["pl"] = P.profit.fillna(0) + P.swap.fillna(0) + P.commission.fillna(0); P = P[P.ct >= "2026-10-01"].sort_values("ct"); bal = float(E.balance.iloc[-1])
        for d, g in P.groupby(P.ct.dt.normalize()):
            b0 = bal - float(P[P.ct >= d].pl.sum()); day = float(g.pl.sum()); t = g.ct.values.astype("datetime64[s]").astype("int64"); best = (0, None)
            for i in range(len(t)):
                n = int(((t >= t[i]) & (t < t[i] + 120)).sum())
                if n > best[0]: best = (n, i)
            loss = -day / b0 * 100
            if best[0] >= 2 and loss >= 2.0:
                i = best[1]; w = g[(t >= t[i]) & (t < t[i] + 120)]
                out.append(dict(acct=a, date=str(d.date()), time=str(pd.Timestamp(t[i], unit="s").time()), n_closed_together=best[0], symbols="+".join(sorted(set(w.symbol.astype(str)))), day_start_balance=round(b0, 2), day_loss_pct=round(loss, 3), cluster_loss_pct=round(-float(w.pl.sum()) / b0 * 100, 3), n_day=len(g)))
    return pd.DataFrame(out)
# 発動日のガードの幅 %(docs/241 から。候補を見た後に、日付ごとの幅だけをここに写す。観測の定義は変えない)
WIDTH = {("6104739", "2026-11-16"): 2.8, ("6104739", "2026-11-24"): 2.8, ("6104736", "2026-11-16"): 2.8, ("14166201", "2026-11-18"): 4.0, ("531466484", "2026-11-16"): 2.4, ("531466484", "2026-11-24"): 2.4}
# 候補のうち発動ではないもの(docs/241 §1bs: 11/24 の夜の指数は予定どおり火曜 13:00 UTC に決済。サーバー時刻 15:00 = 13:00 UTC)
NOT_GUARD = {("6071612", "2026-11-24"): "夜の指数の予定どおりの決済(13:00 UTC)", ("531407058", "2026-11-24"): "夜の指数の予定どおりの決済(13:00 UTC)"}
KIND = {("6104739", "2026-11-16"): "月曜の円クロス + 指数", ("6104739", "2026-11-24"): "月曜の指数 2 本", ("6104736", "2026-11-16"): "月曜の円クロス", ("14166201", "2026-11-18"): "保有(UK100・原油)", ("531466484", "2026-11-16"): "月曜の円クロス + 指数 + 金", ("531466484", "2026-11-24"): "夜の指数 + 金"}
if __name__ == "__main__":
    C = candidates(); pd.set_option("display.width", 300); pd.set_option("display.max_columns", 30); print(C.to_string(index=False))
    if len(sys.argv) > 1 and sys.argv[1] == "detect": sys.exit(0)
    C["key"] = list(zip(C.acct.astype(str), C.date)); C["status"] = ["発動" if k in WIDTH else NOT_GUARD.get(k, "未分類") for k in C.key]; assert not (C.status == "未分類").any(), C[C.status == "未分類"]
    O = C[C.status == "発動"].copy(); O["width_pct"] = [WIDTH[k] for k in O.key]; O["kind"] = [KIND[k] for k in O.key]; O["slip_raw"] = (O.day_loss_pct - O.width_pct).round(3); O["slip"] = O.slip_raw.clip(lower=0.0)
    C.drop(columns="key").merge(O[["acct", "date", "width_pct", "kind", "slip_raw", "slip"]], on=["acct", "date"], how="left").to_csv("results/q303_guard_slippage_obs.csv", index=False)
    n = len(O); mean = float(O.slip.mean()); print(f"\n観測 {n} 件(候補 {len(C)} 件のうち発動でないもの {len(C) - n} 件)・すべり(ポイント): {list(O.slip)}・平均 {mean:.4f}・最大 {float(O.slip.max()):.3f}"); print(O[["acct", "date", "time", "kind", "n_closed_together", "day_loss_pct", "width_pct", "slip_raw", "slip"]].to_string(index=False))
    if n < 5: print("データ不足(5 件未満)→ ここで終える"); sys.exit(0)
    D = pd.read_csv("results/q299_fintokei_after_second_warning.csv"); D = D[D.stage == "いま"]; rows = []; obs = O.slip.values
    for r in D.itertuples():
        x = (3.0 - r.width_pct) / r.mult_factor; pe = float((obs > x + 1e-12).mean()); px = math.exp(-x / mean) if mean > 0 else 0.0
        rows.append(dict(acct=r.acct, type=r.type, width_pct=r.width_pct, mult_factor=r.mult_factor, fires_per_year=r.fires_per_year, margin_full_size_pct=round(x, 3), p_over_empirical=pe, over3_per_year_empirical=round(r.fires_per_year * pe, 6), p_over_exponential=px, over3_per_year_exponential=r.fires_per_year * px, years_per_event_exponential=(1.0 / (r.fires_per_year * px) if px > 0 else float("inf"))))
    X = pd.DataFrame(rows); X.to_csv("results/q303_over3_expected.csv", index=False); pd.set_option("display.float_format", lambda v: f"{v:.6g}"); print("\n== 年あたりの 3% 超えの見込み回数(Q299 の発動回数 × P(すべり × 係数 > 3.0 − 幅)) =="); print(X.to_string(index=False))
    pick299 = {"トパーズ": "T3", "ルビー": "T2", "パール": "T2"}
    for a_, g in X[~X.type.str.startswith("T0")].groupby("acct", sort=False):
        b_ = g.sort_values("over3_per_year_exponential").iloc[0]; print(f"  {a_}: 指数分布で最小 = {b_.type}({b_.over3_per_year_exponential:.2e} 回 / 年)・Q299 の選び = {pick299[a_]} → {'同じ' if b_.type.startswith(pick299[a_]) else '違う'}(T1〜T3 の最大でも {g.over3_per_year_exponential.max():.2e} 回 / 年)")

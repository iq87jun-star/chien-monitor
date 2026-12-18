# -*- coding: utf-8 -*-
"""docs/244 Q309(2026-12-04 登録・ユーザー「独立した手法はありませんか」→「登録実行」・診断・セル 0):
紙上で追っている全レグ・候補と、月曜の円クロス(配備中の 4 本の平均 = Mon4)の週ごとの相関・Mon4 の悪い週での成績・直近 3 年の成績の点検表。
独立の候補の条件(先に固定): 相関(全期間・2021-08 以降)≤ 0.10、Mon4 の下位 20% の週の平均 ≥ 0、年あたり平均が全期間・直近 3 年ともにプラス、直近 3 年の取引日 ≥ 30。
使い方: cd research && python3 -W ignore queue/q309_independent_legs_corr_table.py   出力: results/q309_independent_legs.csv"""
import os, sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "forward")); os.chdir(ROOT)
import recentfit_screen as base, deployed_book as db, paper_forward as pf
base.DATA = os.path.join(ROOT, "data_live"); base.W_ALL0, base.W_ALL1 = pd.Timestamp("2016-01-01"), pd.Timestamp("2026-11-30")
base.YAHOO.setdefault("EURGBP", "EURGBP=X"); base.YAHOO.setdefault("CADCHF", "CADCHF=X")
END = pd.Timestamp("2026-11-30"); R3 = pd.Timestamp("2023-12-01"); PM = pd.Timestamp("2021-08-01")
def weekly(s): s = s[(s.index >= "2016-01-01") & (s.index <= END)]; return s.groupby(s.index.to_period("W-SUN")).sum()
if __name__ == "__main__":
    mon = [weekly(db.leg_series("Mon", s)) for s in ("EURJPY", "GBPJPY", "USDJPY", "AUDJPY")]
    widx = pd.period_range(pd.Timestamp("2016-01-04"), END, freq="W-SUN"); M4 = pd.concat(mon, axis=1).reindex(widx).fillna(0).mean(axis=1)
    bad = M4 <= M4.quantile(0.20); w1 = np.array([p.start_time >= PM for p in widx]); r3 = np.array([p.start_time >= R3 for p in widx]); rows = []
    for fam, sym, *cand in list(pf.universe()) + [(f, s, d, sh) for f, s, d, sh in pf.CANDIDATES]:
        try: s = pf.candidate_series(fam, sym, *cand) if cand else db.leg_series(fam, sym)
        except Exception as e: rows.append(dict(family=fam, symbol=sym, error=str(e)[:60])); continue
        s = s[(s.index >= "2016-01-01") & (s.index <= END)]
        if len(s) == 0: rows.append(dict(family=fam, symbol=sym, error="データなし")); continue
        W = weekly(s).reindex(widx).fillna(0.0); first = s.index.min()
        live = np.array([p.end_time >= first for p in widx]); yrs = live.sum() / 52.0; yrs3 = (live & r3).sum() / 52.0
        def cr(m): m = m & live; return float(np.corrcoef(W[m], M4[m])[0, 1]) if m.sum() > 20 and W[m].std() > 0 else np.nan
        r = dict(family=fam + ("(候補)" if cand else ""), symbol=sym, start=str(first.date()), corr_all=round(cr(np.ones(len(widx), bool)), 3), corr_w1=round(cr(w1), 3),
                 bad_week_mean_bps=round(float(W[bad & live].mean()) * 1e4, 1), ann_all_pct=round(float(W[live].sum() / yrs) * 100, 2) if yrs > 0 else np.nan,
                 ann_3y_pct=round(float(W[live & r3].sum() / yrs3) * 100, 2) if yrs3 > 0 else np.nan,
                 sharpe_3y=round(float(W[live & r3].mean() / W[live & r3].std() * np.sqrt(52)), 2) if (live & r3).sum() > 20 and W[live & r3].std() > 0 else np.nan,
                 days_3y=int(((s.index >= R3) & (s != 0)).sum()))
        r["independent"] = bool(r["corr_all"] <= 0.10 and r["corr_w1"] <= 0.10 and r["bad_week_mean_bps"] >= 0 and r["ann_all_pct"] > 0 and r["ann_3y_pct"] > 0 and r["days_3y"] >= 30)
        rows.append(r); print(fam, sym, r["corr_all"], r["independent"], flush=True)
    D = pd.DataFrame(rows); D.to_csv("results/q309_independent_legs.csv", index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
    ok = D[D.get("independent", False) == True]
    print("\n== Q309 独立の候補(条件をすべて満たすもの) =="); print(ok[["family", "symbol", "start", "corr_all", "corr_w1", "bad_week_mean_bps", "ann_all_pct", "ann_3y_pct", "sharpe_3y", "days_3y"]].to_string(index=False) if len(ok) else "なし")
    print("\n== 全体(相関の低い順) =="); print(D.sort_values("corr_all")[[c for c in ("family", "symbol", "corr_all", "corr_w1", "bad_week_mean_bps", "ann_all_pct", "ann_3y_pct", "sharpe_3y", "days_3y", "independent", "error") if c in D.columns]].to_string(index=False))

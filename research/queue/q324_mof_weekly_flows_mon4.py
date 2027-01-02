# -*- coding: utf-8 -*-
"""docs/244 Q324(2026-12-15 登録・ユーザー「登録」「実行」・改良系 4 セル): 財務省の週次の証券売買で月曜の円クロスの数量を変える。
X = 対外小計ネット − 対内小計ネット(億円)。週の終わり E(土曜)の分は E+9 の月曜から使う。その前の 52 週(公表済み)の中の分位 p = その 52 週のうち X より小さい割合。
基準 = Q249 の基準(Mon4・200 日線・E1・損切り 3.0 倍)。F1 p≤0.2 見送り / F2 p≤0.2 半分 / F3 p≥0.8 1.5 倍・p≤0.2 0.5 倍 / F4 X<0 半分。
判定 = 前窓・IS・OOS の 3 つすべてで Sharpe 改善 かつ 最悪月が悪化しない。照合 = 基準の Sharpe 0.92 / 2.00 / 1.55(Q249)。
使い方: cd research && python3 -W ignore queue/q324_mof_weekly_flows_mon4.py <累積セル数>   出力: results/q324_mof_weekly_flows_mon4.csv・_ref.csv"""
import os, sys
_ARGV = list(sys.argv); HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
_src = open(os.path.join(HERE, "q249_mon4_stop_width_by_vix.py"), encoding="utf-8").read().split('\nif __name__ == "__main__":')[0]
m = {"__name__": "q249_head", "__file__": os.path.join(HERE, "q249_mon4_stop_width_by_vix.py")}; sys.argv = sys.argv[:1]; exec(compile(_src, "q249_head", "exec"), m)
np, pd, series, stats, WIN = m["np"], m["pd"], m["series"], m["stats"], m["WIN"]
from fetch_mof_weekly import load_mof
def signal(mondays):
    D = load_mof(); avail = D.index + pd.Timedelta(days=9); xs = D.x.values; out = []
    for mo in mondays:
        k = int(np.searchsorted(avail.values, np.datetime64(mo), side="right")) - 1     # 使える最新の週
        if k < 52: out.append((np.nan, np.nan, pd.NaT)); continue
        past = xs[k - 52:k]; out.append((float(xs[k]), float((past < xs[k]).mean()), D.index[k]))
    return pd.DataFrame(out, index=mondays, columns=["x", "p", "week_end"])
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 4; B = series(3.0, 3.0); bs = {w: stats(B, a, b) for w, a, b in WIN}
    print("照合(Q249 の基準 Sharpe 0.92 / 2.00 / 1.55):", {w: bs[w][0] for w in bs}, flush=True); assert tuple(round(bs[w][0], 2) for w in ("前窓", "IS", "OOS")) == (0.92, 2.00, 1.55), bs
    S = signal(B.index); assert S.p.notna().all(), S[S.p.isna()].head()
    assert all((S.index[i] - S.week_end.iloc[i]).days >= 9 for i in range(len(S))), "先読み"
    F = {"F1 p ≤ 0.2 の月曜は見送る": np.where(S.p <= 0.2, 0.0, 1.0), "F2 p ≤ 0.2 の月曜は半分": np.where(S.p <= 0.2, 0.5, 1.0),
         "F3 p ≥ 0.8 は 1.5 倍・p ≤ 0.2 は 0.5 倍": np.where(S.p >= 0.8, 1.5, np.where(S.p <= 0.2, 0.5, 1.0)), "F4 X < 0 の月曜は半分": np.where(S.x < 0, 0.5, 1.0)}
    rows = []
    for nm, f in F.items():
        v = B * f; vs = {w: stats(v, a, b) for w, a, b in WIN}; ok = all(vs[w][0] > bs[w][0] and vs[w][1] >= bs[w][1] for w, _, _ in WIN)
        rows.append(dict(cell=nm, base_PRE=bs["前窓"], var_PRE=vs["前窓"], base_IS=bs["IS"], var_IS=vs["IS"], base_OOS=bs["OOS"], var_OOS=vs["OOS"], sharpe_gain_sum=round(sum(vs[w][0] - bs[w][0] for w, _, _ in WIN), 3), verdict="成立" if ok else "不成立"))
    D = pd.DataFrame(rows); D.to_csv("results/q324_mof_weekly_flows_mon4.csv", index=False)
    # 参考(判定に使わない): 逆向き・p の帯ごとの月曜の平均・窓別
    ref = []; rv = B * np.where(S.p >= 0.8, 0.0, 1.0); ref.append(dict(item="逆向き(p ≥ 0.8 を見送る)", **{w: str(stats(rv, a, b)) for w, a, b in WIN}))
    bands = pd.cut(S.p, [-0.01, 0.2, 0.4, 0.6, 0.8, 1.01], labels=["0〜0.2", "0.2〜0.4", "0.4〜0.6", "0.6〜0.8", "0.8〜1"])
    for w, a, b in WIN:
        sel = (B.index >= a) & (B.index <= b); g = pd.DataFrame({"r": B[sel] * 1e4, "band": bands[sel]}).groupby("band", observed=False).r
        ref.append(dict(item=f"帯ごとの月曜の平均 bps({w})", **{str(k): f"{v:+.1f}({n} 週)" for (k, v), n in zip(g.mean().items(), g.size().values)}))
    ref.append(dict(item="X と月曜の損益の相関(全期間)", 前窓=round(float(np.corrcoef(S.x, B.values)[0, 1]), 3)))
    RF = pd.DataFrame(ref); RF.to_csv("results/q324_mof_weekly_flows_mon4_ref.csv", index=False)
    pd.set_option("display.width", 330); pd.set_option("display.max_columns", 20); pd.set_option("display.max_colwidth", 70)
    print(f"\nQ324: cells={N} cum_before={cum} cum_after={cum + N} passed={int((D.verdict == '成立').sum())}/{N}  (値 = Sharpe, 最悪月 %, 累積 %, 建てた週)"); print(D.to_string(index=False)); print("\n参考:"); print(RF.to_string(index=False))
    print("\n週数:", len(B), "・最初の月曜", B.index.min().date(), "・最後", B.index.max().date(), "・使った財務省の週の最後", S.week_end.max().date())

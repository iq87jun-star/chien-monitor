# -*- coding: utf-8 -*-
"""docs/244 Q359(I-46・改良系・セル 1)・Q360(I-47・セル 1)(2026-12-25 登録)。
Q359: 金の順張り(買いの月だけ)に休む規則(前の 12 か月の「持っていたら」の成績の合計が 0 以下の月は持たない)を付ける。足の成績(data_dukascopy/XAUUSD_day.csv)。
Q360: FTMO 7058 で「月曜 × 0.75」と「金は買いの月だけ」を両方入れた場合(②① = Q310 の口座模型・③ = 簡易の週次・金入り・暦の月曜)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q359_q360_gold_pause_rule_and_7058_combo.py gold | p7058 <52|104> | A | sum <累積セル数>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
_ARGV = list(sys.argv); PART = _ARGV[1]; sys.argv = ["x", "none"]
K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
KEY = "531407058"; NOW = 50122.48 / 5e4 - 1; ACCT = "FTMO 7058"
FORMS = (("基準(いま)", 1.0, False), ("L 月曜 4.5 倍", 0.75, False), ("LO 金は買いの月だけ", 1.0, True), ("L+LO 両方", 0.75, True))
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
P310 = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py")
def load310(hz):
    src = open(P310, encoding="utf-8").read(); assert src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace("s + 52", f"s + {hz}").replace("s + 51", f"s + {hz - 1}").replace("return 0, 52", f"return 0, {hz}")
    M = {"__name__": "q310mod", "__file__": P310}; sys.argv = [P310]; exec(compile(src, P310, "exec"), M); return M
def gold_daily():
    g = pd.read_csv("data_dukascopy/XAUUSD_day.csv"); g["t"] = pd.to_datetime(g["timestamp"]); g = g[(g.volume > 0) & (g.t.dt.dayofweek <= 4)].set_index("t").sort_index()["close"]
    px = g.resample("ME").last().dropna(); pos = np.sign(sum(np.sign(px.pct_change(lb)) for lb in (1, 3, 6, 12))).shift(1); pos.index = pos.index.to_period("M")
    ret = g.pct_change().dropna(); mk = pd.PeriodIndex(ret.index, freq="M"); coef = pos.reindex(mk).fillna(0.0).values; first = ~pd.Series(mk).duplicated().values
    return ret, mk, coef, first, pos
if PART == "gold":
    ret, mk, coef, first, pos = gold_daily(); lo = np.maximum(coef, 0.0)
    base = pd.Series(ret.values * lo - np.where(first & (lo != 0), 5e-4, 0.0), index=ret.index)                      # 買いの月だけ(基準)
    ls = pd.Series(ret.values * coef - np.where(first & (coef != 0), 5e-4, 0.0), index=ret.index)                    # 買いと売り(参考)
    mret = base.groupby(mk).sum(); months = mret.index; defined = pos.reindex(months).notna().values                   # 月次の紙の成績(費用込み)
    hold = np.ones(len(months), bool); roll = np.full(len(months), np.nan)
    for i in range(len(months)):
        prev = [j for j in range(i - 12, i) if j >= 0 and defined[j]]
        if len(prev) == 12:
            roll[i] = float(mret.values[prev].sum()); hold[i] = roll[i] > 0
    hmap = pd.Series(hold, index=months); P = base * hmap.reindex(mk).values.astype(float)
    def st(s, a, b):
        x = s[(s.index >= a) & (s.index <= b)]; yrs = x.groupby(x.index.year).sum()
        return dict(total_pct=round(float(x.sum()) * 100, 1), sharpe=round(float(x.mean() / x.std() * np.sqrt(252)), 3) if x.std() > 0 else 0.0, worst_year_pct=round(float(yrs.min()) * 100, 1), worst_year=int(yrs.idxmin()), plus_years=f"{int((yrs > 0).sum())}/{len(yrs)}")
    T = lambda s: pd.Timestamp(s)
    SP = (("前半 2004-02〜2014-12", T("2004-02-01"), T("2014-12-31")), ("後半 2015-01〜2025-12", T("2015-01-01"), T("2025-12-31")), ("③ 2011-01〜2016-10", T("2011-01-01"), T("2016-10-31")), ("22 年 2004-02〜2025-12", T("2004-02-01"), T("2025-12-31")),
          ("〜2010-12", T("2004-02-01"), T("2010-12-31")), ("② 2016-11〜2021-07", T("2016-11-01"), T("2021-07-31")), ("① 2021-08〜2025-12", T("2021-08-01"), T("2025-12-31")))
    rows = []
    for nm, s in (("基準(買いの月だけ)", base), ("P 休む規則つき", P), ("参考: 買いと売り", ls)):
        for wn, a, b in SP: rows.append(dict(form=nm, span=wn, **st(s, a, b)))
    D = pd.DataFrame(rows); g = lambda f, w, c: D[(D.form == f) & (D.span == w)][c].iloc[0]
    # 照合: Q354 の「買いの月だけ」= +95.4・−12.8・+29.2・+67.3、買いと売りの ③ = −12.5
    chk = (g("基準(買いの月だけ)", "〜2010-12", "total_pct"), g("基準(買いの月だけ)", "③ 2011-01〜2016-10", "total_pct"), g("基準(買いの月だけ)", "② 2016-11〜2021-07", "total_pct"), g("基準(買いの月だけ)", "① 2021-08〜2025-12", "total_pct"))
    print("照合(Q354 の買いの月だけ +95.4 / −12.8 / +29.2 / +67.3):", chk, "・買いと売りの ③(−12.5):", g("参考: 買いと売り", "③ 2011-01〜2016-10", "total_pct"))
    assert all(abs(x - y) <= 0.15 for x, y in zip(chk, (95.4, -12.8, 29.2, 67.3))), chk
    b1, b2, p1, p2 = [D[(D.form == f) & (D.span == w)].iloc[0] for f in ("基準(買いの月だけ)", "P 休む規則つき") for w in ("前半 2004-02〜2014-12", "後半 2015-01〜2025-12")][0::1][:4]
    b1 = D[(D.form == "基準(買いの月だけ)") & (D.span == "前半 2004-02〜2014-12")].iloc[0]; b2 = D[(D.form == "基準(買いの月だけ)") & (D.span == "後半 2015-01〜2025-12")].iloc[0]
    p1 = D[(D.form == "P 休む規則つき") & (D.span == "前半 2004-02〜2014-12")].iloc[0]; p2 = D[(D.form == "P 休む規則つき") & (D.span == "後半 2015-01〜2025-12")].iloc[0]
    c_sh = bool(p1.sharpe > b1.sharpe and p2.sharpe > b2.sharpe); c_wy = bool(p1.worst_year_pct >= b1.worst_year_pct and p2.worst_year_pct >= b2.worst_year_pct)
    c_w3 = bool(g("P 休む規則つき", "③ 2011-01〜2016-10", "total_pct") > g("基準(買いの月だけ)", "③ 2011-01〜2016-10", "total_pct")); ok = c_sh and c_wy and c_w3
    buy = (pos.reindex(months) > 0).values; span = (months >= pd.Period("2004-02")) & (months <= pd.Period("2025-12"))
    info = dict(months=int(span.sum()), buy_months=int((buy & span).sum()), paused_buy_months=int((buy & ~hold & span).sum()), paused_any=int((~hold & span).sum()),
                paused_buy_W3=int((buy & ~hold & (months >= pd.Period("2011-01")) & (months <= pd.Period("2016-10"))).sum()), buy_W3=int((buy & (months >= pd.Period("2011-01")) & (months <= pd.Period("2016-10"))).sum()))
    pm = pd.DataFrame(dict(month=months.astype(str), pos=pos.reindex(months).values, paper=np.round(mret.values * 100, 3), roll12=np.round(roll * 100, 3), hold=hold))
    lost = float(mret.values[buy & ~hold & span].sum()) * 100; info["paper_sum_of_paused_buy_months_pct"] = round(lost, 1)
    D["sharpe_both_higher"] = c_sh; D["worst_year_not_worse"] = c_wy; D["w3_total_improved"] = c_w3; D["verdict"] = "成立(口座模型での確認を次に登録する候補)" if ok else "棄却"
    pd.set_option("display.width", 250); print(D.to_string(index=False)); print(info); print("年ごと(基準 / P・%):"); yb = (base.groupby(base.index.year).sum() * 100).round(1); yp = (P.groupby(P.index.year).sum() * 100).round(1); print(pd.DataFrame(dict(base=yb, P=yp)).T.to_string())
    D.to_csv("results/q359_gold_long_only_pause_rule.csv", index=False); pm.to_csv("results/q359_gold_pause_months.csv", index=False); print("Q359 判定:", D.verdict.iloc[0], dict(sharpe=c_sh, worst_year=c_wy, w3=c_w3))
elif PART == "p7058":
    H = int(_ARGV[2]); M = load310(H); scene, evalrow, SC = M["scene"], M["evalrow"], M["SC"]; D0 = M["DIR"].copy(); LOD = np.maximum(D0, 0.0); rows = []
    nm, key, mm, skew, tilt, smin, mode, fi, start0, target, pad, swm = [s for s in SC if s[1] == KEY][0]; print(nm, "H", H, dict(mm=mm, skew=skew, smin=smin, target=target, pad=pad, swm=swm), flush=True)
    for form, f, lo in FORMS:
        ML, g = scene(key, mm * f, skew, tilt, smin, mode, fi); M["DIR"][:] = LOD if lo else D0; r = evalrow(ML, g, NOW, target, pad, smin, 0.5, swm); M["DIR"][:] = D0
        rows.append(dict(acct=ACCT, form=form, H=H, **{k: r[k] for k in (*K6, "score")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q360_part_p7058_{H}.csv", index=False)
elif PART == "A":
    spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
    off = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s)) for s, w in WF.items()}).sort_index().fillna(0.0)
    on = pd.DataFrame({s: (lambda S: S.r * S.fac * w)(q331.shots(s, skew=True)) for s, w in WF.items()}).sort_index(); U1 = on.reindex(off.index).fillna(0.0).sum(axis=1)      # SKEW の見送りあり・暦の月曜
    ret, mk, coef, first, pos = gold_daily()
    def gold_week(index, long_only):
        c = np.maximum(coef, 0.0) if long_only else coef; s = pd.Series(ret.values * c - np.where(first & (c != 0), 5e-4, 0.0), index=ret.index)
        key = np.searchsorted(index.values, s.index.values, side="right") - 1; ok = key >= 0; return pd.Series(s.values[ok]).groupby(index[key[ok]]).sum().reindex(index).fillna(0.0)
    def simple(v, index, a, b, start, H, target, smin, mdd=0.10, pad=0.01):
        idx = [i for i in np.where((index >= a) & (index <= b))[0] if (H <= 52 or i + H <= len(v))]; reach = fail = 0
        for i in idx:
            c = start; res = 0
            for j in range(i, min(i + H, len(v))):
                c += v[j] * min(max((c + mdd) / mdd, smin), 1.0)
                if c >= target: res = 1; break
                if c <= -mdd + pad: res = 2; break
            reach += res == 1; fail += res == 2
        n = len(idx); return dict(n=n, reach=round(reach / n * 100, 1), fail=round(fail / n * 100, 1), und=round((n - reach - fail) / n * 100, 1))
    GB = gold_week(U1.index, False) * 0.5; GL = gold_week(U1.index, True) * 0.5; rows = []
    for form, f, lo in FORMS:
        v = U1 * 6.0 * f + (GL if lo else GB)
        for H in (52, 104):
            for k, a, b in WINS: rows.append(dict(acct=ACCT, form=form, H=H, win=k, **simple(v.values, U1.index, a, b, NOW, H, 0.10, 1.0)))
    D = pd.DataFrame(rows); D.to_csv("results/q360_part_A.csv", index=False); g3 = lambda fm, h, col: float(D[(D.form == fm) & (D.H == h) & (D.win == "W3")][col].iloc[0])
    assert (g3("基準(いま)", 104, "fail"), g3("LO 金は買いの月だけ", 104, "fail"), g3("基準(いま)", 52, "fail"), g3("LO 金は買いの月だけ", 52, "fail")) == (82.0, 86.6, 58.0, 53.1); print("照合 OK(Q355 の A: 7058 ③ の失格 104 週 82.0 / 86.6・52 週 58.0 / 53.1)")
    pd.set_option("display.width", 250); print(D[D.win == "W3"].to_string(index=False))
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q360_part_p7058_{h}.csv") for h in (52, 104)], ignore_index=True); A = pd.read_csv("results/q360_part_A.csv")
    b = lambda fm, h: B[(B.form == fm) & (B.H == h)].iloc[0]; a3 = lambda fm, h, col: float(A[(A.form == fm) & (A.H == h) & (A.win == "W3")][col].iloc[0])
    def chk(fm, h, v):
        r = b(fm, h); assert all(x is None or abs(r[k] - x) < 0.05 for k, x in zip(K6, v)), (fm, h, tuple(r[k] for k in K6), v)
    for args in (("基準(いま)", 104, (100.0, 0.0, 27, 77.1, 2.1, 67)), ("LO 金は買いの月だけ", 104, (100.0, 0.0, 25, 77.8, 0.0, 66)), ("L 月曜 4.5 倍", 104, (98.1, 1.9, 30, 67.4, 0.0, 67)), ("基準(いま)", 52, (81.4, 0.0, None, 41.3, 1.5, None)), ("L 月曜 4.5 倍", 52, (72.4, 1.4, None, 35.7, 0.0, None))): chk(*args)
    print("照合 OK(Q344・Q355 の 7058 の 5 行を再現)"); bs = b("基準(いま)", 104); f3b = a3("基準(いま)", 104, "fail"); rows = []
    for fm, f, lo in FORMS:
        r = b(fm, 104); r52 = b(fm, 52); f3 = a3(fm, 104, "fail"); isb = fm.startswith("基準")
        c1 = all(r[f"fail_{w}"] <= bs[f"fail_{w}"] for w in ("W1", "W2")); c2 = f3 <= f3b - 10.0; c3 = all(r[f"reach_{w}"] >= bs[f"reach_{w}"] - 3.0 for w in ("W1", "W2"))
        rows.append(dict(q="Q360", acct=ACCT, form=fm, **{f"{k}_104": r[k] for k in K6}, reach_W3_104=a3(fm, 104, "reach"), fail_W3_104=f3, und_W3_104=a3(fm, 104, "und"), **{f"{k}_52": r52[k] for k in ("reach_W1", "fail_W1", "reach_W2", "fail_W2")}, fail_W3_52=a3(fm, 52, "fail"),
                         c1=None if isb else bool(c1), c2=None if isb else bool(c2), c3=None if isb else bool(c3), fail_sum_104=round(r.fail_W1 + r.fail_W2 + f3, 1), reach52_sum=round(r52.reach_W1 + r52.reach_W2, 1), ok=(not isb) and bool(c1 and c2 and c3)))
    Q = pd.DataFrame(rows); c = Q[Q.ok].sort_values(["fail_sum_104", "reach52_sum"], ascending=[True, False]); pick = c.iloc[0].form if len(c) else "条件を満たす形なし(いまのまま)"
    Q["pick"] = [pick == f for f in Q.form]; pd.set_option("display.width", 330); print(Q.to_string(index=False)); print("Q360 7058 のお勧め:", pick); Q.to_csv("results/q360_ftmo7058_mult075_plus_gold_long_only.csv", index=False)
    G = pd.read_csv("results/q359_gold_long_only_pause_rule.csv"); print("Q359 判定:", G.verdict.iloc[0]); print("セル 2(Q359 1・Q360 1)・累積", cum, "→", cum + 2)

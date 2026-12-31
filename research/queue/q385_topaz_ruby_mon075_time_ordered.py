# -*- coding: utf-8 -*-
"""docs/244 Q385(I-56・セル 2・2027-01-01 登録): トパーズ・ルビーの月曜 × 0.75 を時間の順に進める口座模型(Q310)で確かめ直す。③ は Q348 の結果を使う。
日足(data_live・data_202609)が無い環境でも動くように、保存庫の data_dukascopy の日足で代える(無い銘柄は 1 時間足から作る)。照合 = Q310 の 2 口座の行。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q385_topaz_ruby_mon075_time_ordered.py p <52|104> | sum <累積セル数>   出力: results/q385_*.csv"""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import pandas as pd, recentfit_screen as base
_ARGV = list(sys.argv); PART = _ARGV[1]; K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); TMP = tempfile.gettempdir()
ACC = (("トパーズ", "6104739", 33801952 / 35e6 - 1, 0.026, (62.4, 1.0, 17, 52.0, 0.0, 19)), ("ルビー", "6104736", 9545035 / 1e7 - 1, 0.024, (72.9, 1.4, 23, 41.8, 30.6, 20)))
def day_file(n):
    p = f"data_dukascopy/{n}_day.csv"
    if os.path.exists(p): return p
    t = os.path.join(TMP, f"q385_{os.getpid()}_{n}.csv")
    if not os.path.exists(t): pd.read_csv(f"data_dukascopy/{n}_hour.csv.gz", parse_dates=["timestamp"]).set_index("timestamp").resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().to_csv(t)
    return t
if PART == "p":
    H = int(_ARGV[2]); base.fetch = day_file; P = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); src = open(P, encoding="utf-8").read(); a = 'pd.read_csv("data_live/XAUUSD_rf.csv")'
    assert src.count(a) == 1 and src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = src.replace(a, 'pd.read_csv("data_dukascopy/XAUUSD_day.csv").query("volume > 0")').replace("s + 52", f"s + {H}").replace("s + 51", f"s + {H - 1}").replace("return 0, 52", f"return 0, {H}")
    sys.argv = [P]; M = {"__name__": "q310mod", "__file__": P}; exec(compile(src, P, "exec"), M); rows = []
    for nm, key, now, gd, ref in ACC:
        _, _, mm, skew, tilt, smin, mode, fi, s0, tg, pad, sw = [s for s in M["SC"] if s[1] == key][0]
        for f, form in ((1.0, "基準(いま)"), (0.75, "L 月曜 × 0.75")):
            ML, g = M["scene"](key, mm * f, skew, tilt, smin, mode, fi / f)                       # 指数の枠は大きさを変えない
            if H == 52 and f == 1.0: c = M["evalrow"](ML, g, s0, tg, pad, smin, 0.0, sw); assert abs(g - 0.028) < 1e-9 and all(abs(c[k] - x) < 0.05 for k, x in zip(K6, ref)), (nm, g, c); print("照合 OK(Q310)", nm, flush=True)
            r = M["evalrow"](ML, gd, now, tg, pad, smin, 0.0, sw); rows.append(dict(acct=nm, form=form, H=H, **{k: r[k] for k in (*K6, "fires_W1", "fires_W2")})); print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(f"results/q385_part_{H}.csv", index=False)
else:
    B = pd.concat([pd.read_csv(f"results/q385_part_{h}.csv") for h in (52, 104)]); A = pd.read_csv("results/q348_part_finA.csv"); A = A[A.win == "W3"]; rows = []
    for nm, *_ in ACC:
        g = lambda fm, h: B[(B.acct == nm) & (B.form == fm) & (B.H == h)].iloc[0]; w3 = lambda x, h: A[(A.acct == nm) & (A.form == x) & (A.H == h)].iloc[0]; b = g("基準(いま)", 104); fb = w3("基準(いま)", 104).fail
        for fm, x in (("基準(いま)", "基準(いま)"), ("L 月曜 × 0.75", "L × 0.75")):
            r, r5, a = g(fm, 104), g(fm, 52), w3(x, 104); isb = fm.startswith("基準"); c1 = all(r[f"fail_{w}"] <= b[f"fail_{w}"] for w in ("W1", "W2")); c2 = a.fail <= fb - 10; c3 = all(r[f"reach_{w}"] >= b[f"reach_{w}"] - 3 for w in ("W1", "W2"))
            rows.append(dict(acct=nm, form=fm, cells=int(not isb), **{f"{k}_104": r[k] for k in K6}, reach_W3=a.reach, fail_W3=a.fail, **{f"{k}_52": r5[k] for k in K6}, fires_W1=r.fires_W1, fires_W2=r.fires_W2, c1=None if isb else bool(c1), c2=None if isb else bool(c2), c3=None if isb else bool(c3), verdict="基準" if isb else ("候補" if c1 and c2 and c3 else "候補外")))
    Q = pd.DataFrame(rows); Q.to_csv("results/q385_topaz_ruby_mon075.csv", index=False); print(Q.T.to_string()); print("累積", int(_ARGV[2]), "→", int(_ARGV[2]) + int(Q.cells.sum()))

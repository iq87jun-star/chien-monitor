# -*- coding: utf-8 -*-
"""Instant v1.24 以降の「休む規則 R4」のパリティ確認(docs/241 §1cm)。EA のログ([INIT PauseWk])の週ごとの数字と、試算(q331 の shots と同じ作り)を突き合わせる。
試算側のデータ = Q331 の継いだ GBPJPY 1 時間足(〜2026-08)+ FXCM の公開 H1(以降)。VIX は CBOE の最新の CSV(引数)を使う。
使い方: cd research && python3 -W ignore pause_parity.py <VIX_History.csv> <対象の月曜 YYYY-MM-DD> [EA のログのテキスト]
出力: 週ごとの r・fac・hot と直近 52 週の合計。EA のログを渡すと週ごとの差を出す。"""
import os, sys, re, glob
import numpy as np, pandas as pd, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
vix_path, target = sys.argv[1], pd.Timestamp(sys.argv[2]); logp = sys.argv[3] if len(sys.argv) > 3 else None; sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "queue", "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
V = pd.read_csv(vix_path); V["d"] = pd.to_datetime(V["DATE"]); q331.VIX = V.set_index("d")["CLOSE"].sort_index().astype(float)
base = q331.spliced("GBPJPY"); fx = q331.load_fxcm("GBPJPY").apply(pd.to_numeric, errors="coerce").dropna(); ext = pd.concat([base, fx[fx.index > base.index.max()]]); ext.index.name = "t"
q331.spliced = lambda sym: ext
S = q331.shots("GBPJPY"); S = S[S.index < target].tail(52); S["hot"] = [int((lambda v: v == v and v > 25)(q331.fri(q331.VIX, d))) for d in S.index]
print("試算: 週数", len(S), S.index.min().date(), "〜", S.index.max().date(), "合計(r × fac)", round(float((S.r * S.fac).sum()), 5), "→", "建てる" if (S.r * S.fac).sum() > 0 else "休む")
if logp:
    txt = open(logp, encoding="utf-8", errors="ignore").read(); E = {}
    for d, f, h, n, r in re.findall(r"(\d{4}\.\d{2}\.\d{2}):f([\d.]+):h(\d):n(\d):([+-][\d.]+)", txt): E[pd.Timestamp(d.replace(".", "-"))] = (float(f), int(h), int(n), float(r))
    rows = []
    for d, x in S.iterrows():
        e = E.get(d); rows.append(dict(monday=d.date(), r_sim=round(x.r, 5), fac_sim=x.fac, hot_sim=x.hot, n_sim=x.n, r_ea=e[3] if e else None, fac_ea=e[0] if e else None, hot_ea=e[1] if e else None, n_ea=e[2] if e else None))
    D = pd.DataFrame(rows); D["diff"] = (D.r_ea - D.r_sim).round(5); print(D.to_string(index=False))
    m = D.dropna(subset=["r_ea"]); print("突き合わせた週", len(m), "/", len(D), "・r の差の絶対値 中央", round(float(m["diff"].abs().median()), 5), "最大", round(float(m["diff"].abs().max()), 5), "・相関", round(float(np.corrcoef(m.r_sim, m.r_ea)[0, 1]), 4),
          "・fac の不一致", int((m.fac_sim != m.fac_ea).sum()), "・hot の不一致", int((m.hot_sim != m.hot_ea).sum()), "・EA の合計", round(float((m.r_ea * m.fac_ea).sum()), 5), "試算の同じ週の合計", round(float((m.r_sim * m.fac_sim).sum()), 5))
    print("EA だけにある週:", sorted(str(d.date()) for d in E if d not in S.index))
else:
    print(S.assign(r=S.r.round(5))[["r", "fac", "hot", "n"]].to_string())

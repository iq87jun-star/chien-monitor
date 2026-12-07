"""D4 補足: 優位(平均)が半分になった場合(実運用での目減り・選抜の偏り)の、同じ重みでの成績。使い方は portfolio_kelly.py と同じ引数。"""
import sys, numpy as np, pandas as pd
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import portfolio_kelly as P
for acc, names, plans in (("国内", ["M4 月曜の円クロス", "NK 仲値の売り", "NI 荒れた週の夜の指数"], [("国内・上限(M4 17.5 / NK 20)", [17.5, 20, 0]), ("国内・その半分", [8.75, 10, 0]), ("国内・M4 8 のみ(EA の既定)", [8, 0, 0])]),
                          ("海外", ["M4 月曜の円クロス", "NI 荒れた週の夜の指数"], [("海外・実用の上限(M4 14.6 / NI 2.9)", [14.6, 2.9]), ("海外・その半分", [7.3, 1.45])])):
    R, W = P.matrix(acc, names)
    for lab, adj in (("そのまま", 0.0), ("優位が半分", 0.5)):
        Ra = R.copy(); Wa = W.copy()
        for c in R.columns:
            nz = R[c] != 0; mu = R.loc[nz, c].mean(); Ra.loc[nz, c] = R.loc[nz, c] - adj * mu; Wa.loc[nz, c] = W.loc[nz, c] - adj * mu
        for pn, w in plans:
            wk = P.weekly(Ra, Wa, np.array(w, float), names if acc == "国内" else None)
            tax = 0.20315 if acc == "国内" else 0.30
            b1 = P.boot(wk, 52, tax); b5 = P.boot(wk, 260, tax)
            print(f"{acc} {lab:6s} {pn:28s} 1 年 中央 {b1['med']*100:+6.1f}%(悪い 5% {b1['p05']*100:+6.1f}%・損失 {b1['ploss']*100:4.1f}%)税引後 {b1['med_tax']*100:+6.1f}% | 5 年 年率 {b5['med']*100:+6.1f}% 税引後 {b5['med_tax']*100:+6.1f}% 落ち込み 95% 点 {b5['dd_p95']*100:6.1f}% −50% 以上 {b5['p_dd50']*100:4.1f}%")

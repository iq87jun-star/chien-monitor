"""2 つの形(GBPJPY・GBPUSD 同じ)と 4 つの形(USDJPY LOW 1 : GBPJPY 1 : GBPUSD 2 : 05:00 USDJPY 1)を、落ち込み 50 万円にそろえて比べる。
(a) 前提ごとに 50 万円に合わせ直す。(b) 開始ちょうど・差 6.7 で決めたロット数のまま、ほかの前提になった場合。
使い方: python3 -I ig_dd50_cmp.py <FXCM の 1 分足のフォルダ>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ig_dd50 as B, ig_dd50_best as X
F = {"2 つ": (0, 1, 1, 0), "4 つ": (1, 1, 2, 1)}; fix = {}
for Hh in (6.7, 10.0):
    for k in (0, 2):
        R = B.run(k, Hh); print("\n■ 値段の差の片側 %.1f pt、%s" % (Hh, "開始ちょうど" if k == 0 else "2 分後に入る"))
        for n, w in F.items():
            m, dd = X.stat(X.series(R, w)); s = 500 / dd
            if Hh == 6.7 and k == 0: fix[n] = s
            X.detail(R, w, s, n + "(50 万円に合わせる)")
            h = [X.stat(X.series(R, w, lo=a, hi=b)) for a, b in ((None, X.CUT), (X.CUT, None))]
            print("    前半 月 %+.1f 万円 / 後半 月 %+.1f 万円 | 最初のロット数のままなら: 月 %+.1f 万円・落ち込み %.0f 万円" % (h[0][0] * s / 10, h[1][0] * s / 10, m * fix[n] / 10, dd * fix[n] / 10))

#!/usr/bin/env python3
"""Q248: Q241 の総当たりを、シドニーとオークランドの時計で回す。登録文面(ideas.csv の Q248)どおり、計算は 1 回。もう分かっている時刻の回を除いた数え直しも並べる。
使い方: python3 -I -B q248_clock_scan.py <7 通貨の npz> <出力フォルダー>   (同じフォルダーの q241_fd_scan.py を使う)"""
import sys, os, json, datetime as dt
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from zoneinfo import ZoneInfo
from concurrent.futures import ProcessPoolExecutor
import numpy as np, q241_fd_scan as M
CLK = (('シドニー', 'Australia/Sydney'), ('オークランド', 'Pacific/Auckland')); KNOWN = (('JST 9:50', 'Asia/Tokyo', 9, 50), ('JST 9:55', 'Asia/Tokyo', 9, 55), ('JST 15:00', 'Asia/Tokyo', 15, 0), ('ロンドン 16:00', 'Europe/London', 16, 0), ('NY 15:00', 'America/New_York', 15, 0), ('シドニー 9:55', 'Australia/Sydney', 9, 55), ('オークランド 7:00', 'Pacific/Auckland', 7, 0))
def known(T):
    s = {}
    for nm, tz, h, m in KNOWN:
        Z = ZoneInfo(tz); d = M.D(2011, 12, 31); r = []
        while d <= M.A1 + 3 * M.DAY: r.append(int((dt.datetime(d.year, d.month, d.day, h, m, tzinfo=Z) - M.E0).total_seconds()) // 60); d += M.DAY
        s[nm] = np.isin(T, r)
    return s
def one(a):
    f, p, SL = a; X = M.Px(f, p); res, rs2 = {}, {}; c0, c3 = (M.CUT - M.D(2012, 1, 1)).days, (M.CUT3 - M.D(2012, 1, 1)).days
    for ck, (T, S, W, UD, G, K) in SL.items():
        e, C = M.conditions(X.v, T, S, W, G, False); H = [UD < c0, UD >= c0, UD >= c3]
        for L in M.LEN:
            x = X.v[T + L]; ok = (e >= 0) & (x >= 0) & ~X.wide[T] & ~X.wide[T + L]; up = ok & (x - e >= 2); dn = ok & (x - e <= -2)
            for k, m in enumerate(C):
                for keep, out in ((np.ones(len(T), bool), res), (~K, rs2)):
                    n = [np.bincount(S[ok & m & h & keep], minlength=M.NS) for h in H]
                    for dr, wn in (('上', up), ('下', dn)):
                        w = [np.bincount(S[wn & m & h & keep], minlength=M.NS) for h in H]
                        for s in np.flatnonzero((n[0] >= 300) & (n[1] >= 250)): out[(p, ck, int(s), L, k, dr)] = tuple(int(q[s]) for i in range(3) for q in (w[i], n[i]))
    return p, res, rs2
if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    SL = {}
    for ck, tz in CLK:
        T, S, W, UD, G = M.slots(tz, lambda j: False); s = known(T); K = np.logical_or.reduce(list(s.values())); SL[ck] = (T, S, W, UD, G, K); print(ck, '建ての候補', len(T), 'もう分かっている時刻の回', {k: int(v.sum()) for k, v in s.items()}, flush=True)
    res, rs2 = {}, {}
    with ProcessPoolExecutor(3) as ex:
        for p, r, q in ex.map(one, [(sys.argv[1], p, SL) for p in M.P]): res.update(r); rs2.update(q); print(p, 'セル', len(r), len(q), flush=True)
    os.makedirs(sys.argv[2], exist_ok=True)
    for nm, r in (('すべての回', res), ('もう分かっている時刻の回を除く', rs2)):
        t, f2, t2 = M.report(r); print('\n######## %s\n%s' % (nm, t)); json.dump(dict(passed=[list(k) for k in f2], thin=[list(k) for k in t2]), open(os.path.join(sys.argv[2], 'q248_%s.json' % ('all' if r is res else 'new')), 'w'), ensure_ascii=False)

#!/usr/bin/env python3
"""Q249 の「別の出どころ」: 通ったセルを Coinbase の公開の 1 分足(その時刻の前後 30 分、直近 1 年)だけで数え直し、同じ日の Binance の勝ち負けとの一致と、1 分遅れも見る。大きい上げ・下げの条件は、この道具では扱わない(通ったセルに無い)。
使い方: python3 -I -B q249_second.py <q249_passed.json> <cr2.npz> <fetch_coinbase.py の置き場>"""
import sys, os, json, glob, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
U = dt.timezone.utc; CLK = {'JST': 'Asia/Tokyo', 'ロンドン': 'Europe/London', 'NY': 'America/New_York'}
def main(passed, cr, cb):
    Z = np.load(cr); t0 = int(Z['t0'])
    for p, ck, s, L, k, dr in json.load(open(passed))['passed']:
        V = {}
        for f in glob.glob(os.path.join(cb, p + '-USD_*.json')):
            for t, lo, hi, op, cl, vol in json.load(open(f)): V[t // 60 - t0] = (round(op * 100), round(cl * 100))
        o, c = Z[p + '_o'], Z[p + '_c']
        def a(i): return next(((V[i][0] if j == 0 else V[i - j][1]) for j in range(11) if i - j in V), None)
        def b(i): return next((int(o[i]) if j == 0 else int(c[i - j]) for j in range(11) if o[i - j] >= 0), None)
        def cond(v, i):
            e = v(i)
            if e is None: return None
            if k == 0: return True
            if k in (1, 2): return True
            w = (5, 5, 15, 15, 60, 60)[k - 3] if k <= 8 else None; assert w, '大きい上げ下げは扱わない'; r = v(i - w); return None if r is None else ((e > r) if (k - 3) % 2 == 0 else (e < r))
        R = {'別': [], '元': [], '別 1 分遅れ': [], '元 1 分遅れ': []}; same = both = 0; d = dt.date(2025, 12, 1)
        while d <= dt.date(2026, 11, 30):
            l = dt.datetime(d.year, d.month, d.day, s // 12, 5 * (s % 12), tzinfo=ZoneInfo(CLK[ck])); d += dt.timedelta(days=1)
            if (k == 1 and l.weekday() >= 5) or (k == 2 and l.weekday() < 5): continue
            i = int(l.astimezone(U).timestamp()) // 60 - t0; w = {}
            for n, v in (('別', a), ('元', b)):
                if not cond(v, i): continue
                for q, m in ((0, n), (1, n + ' 1 分遅れ')):
                    e, x = v(i + q), v(i + q + L)
                    if e is not None and x is not None: y = (x > e) if dr == '上' else (x < e); R[m].append(y); w[m] = y
            if '別' in w and '元' in w: both += 1; same += w['別'] == w['元']
        print(ck, '%02d:%02d' % (s // 12, 5 * (s % 12)), p, L, '分 条件', k, dr, '|', ' '.join('%s %.1f%%(%d)' % (n, 100 * np.mean(x), len(x)) if x else n + ' なし' for n, x in R.items()), '| 同じ日', both, '一致 %.0f%%' % (100 * same / both if both else 0))
if __name__ == '__main__': main(*sys.argv[1:4])

#!/usr/bin/env python3
"""台帳 Q257 の (d): 実測した不利 D と倍率の真ん中 m を過去の各回に当てて、Q239 の形(仲値の直後の下、条件 1 つ以上、USDJPY・EURJPY・GBPJPY)の勝率を数え直す。実物を 1 本も買わないうちに書いた(2026-12-31)。計算は 2027-02-26 の後に 1 回だけ。
線: 長さごとに、全期間と直近 3 年の両方とも「m の分岐 + 3pt」以上。D がマイナスなら 0 と置く。
使い方: python3 -I -B q257_recount.py <q239_build_table.py の npz> <gspc_daily.json> <to_live.py のある場所> 1:<D(pip)>:<m> 3:<D(pip)>:<m>
  試しは 1:0:1.9 3:0:1.9(Q239 の表と同じ本数・勝率になる)"""
import sys, json, bisect, collections, datetime as dt
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, sys.argv[3]); import to_live as L
D = dt.date; U = dt.timezone.utc; Z = np.load(sys.argv[1]); T0 = int(Z['t0']); A, B, Y3 = D(2012, 1, 2), D(2026, 12, 21), D(2023, 12, 22); P3 = ('USDJPY', 'EURJPY', 'GBPJPY')
j = json.load(open(sys.argv[2]))['chart']['result'][0]; spx = {dt.datetime.fromtimestamp(t, U).date(): c for t, c in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if c}; sd = sorted(spx)
def spx_up(d): i = bisect.bisect_left(sd, d); return None if i < 2 or (d - sd[i - 1]).days > 10 else spx[sd[i - 1]] > spx[sd[i - 2]]
def ix(d, h, m): return int(dt.datetime(d.year, d.month, d.day, h, m, tzinfo=U).timestamp()) // 60 - T0
def price(p, k):   # その分の始値。無ければ、10 分以内で一番新しい終値(q239_nakane_fd.py と同じ)
    o, c = Z[p + '_o'], Z[p + '_c']
    if o[k] >= 0: return int(o[k])
    for b in range(1, 11):
        if o[k - b] >= 0: return int(c[k - b])
    return -1
days = [A + dt.timedelta(days=i) for i in range((B - A).days + 1)]; days = [d for d in days if d.weekday() < 5 and L.is_gotobi(d)]; R = []
Z = {k: Z[k] for p in P3 for k in (p + '_o', p + '_c')}
for d in days:
    s = spx_up(d)
    for p in P3:
        q, e = price(p, ix(d, 0, 30)), price(p, ix(d, 0, 55)); x = {n: price(p, ix(d, 0, 55) + n) for n in (1, 3, 5, 10)}
        if q >= 0 and e >= 0 and s is not None and min(x.values()) >= 0 and (e - q >= 2) + bool(s) >= 1: R.append((d, p, {n: e - x[n] for n in (1, 3)}))   # 整数 = 売値 + 買値(0.001 円の単位)。2 = 真ん中の値で 0.001 円
print('ゴトー日', len(days), '| 回数', len(R))
for a in sys.argv[4:]:
    n, dpip, m = a.split(':'); n = int(n); dpip = max(0.0, float(dpip)); need = 100 / float(m) + 3; out = []
    for nm, S in (('全期間', R), ('直近 3 年', [r for r in R if r[0] >= Y3])): w = sum(r[2][n] - 20 * dpip >= 2 for r in S); out.append((nm, w, len(S), 100 * w / len(S)))   # 1 pip = 0.01 円 = 整数で 20
    ok = all(o[3] >= need for o in out); print('%d 分: D %.3f pip・m %s → 線 %.2f%% | ' % (n, dpip, m, need) + ' | '.join('%s %.2f%%(%d/%d)' % (o[0], o[3], o[1], o[2]) for o in out) + ' → ' + ('○' if ok else '×'))

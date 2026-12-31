#!/usr/bin/env python3
"""Q237: Deriv の通貨バスケット 4 本の総当たり。登録文面(ideas.csv の Q237)どおり、計算は 1 回。
使い方: python3 -I -B q237_basket_scan.py <q236_build_usd5.py の npz> <セルの表の出力 json>"""
import os, sys; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, datetime as dt, collections, json
from zoneinfo import ZoneInfo
from q236_basket_prices import *
X = Prices(sys.argv[1]); D = dt.date; T0 = X.t0; EP = D(1970, 1, 1)
DUR = (30, 45, 60, 90, 120, 180, 240, 360, 480); CL = {'JST': 'Asia/Tokyo', 'ロンドン': 'Europe/London', 'NY': 'America/New_York'}
days = [D(2012, 1, 1) + dt.timedelta(days=k) for k in range((D(2026, 12, 27) - D(2012, 1, 1)).days + 1)]
A0, A1 = ((x - EP).days for x in (D(2012, 1, 2), D(2026, 12, 25))); HOL = {(D(y, m, d) - EP).days for y in range(2012, 2027) for m, d in ((12, 25), (1, 1))}
cut20 = (D(2020, 1, 1) - EP).days; cut3 = (D(2023, 12, 22) - EP).days; CN = ['なし'] + ['曜日 ' + c for c in '月火水木金'] + ['直前60分 上げ', '直前60分 下げ', '直前240分 上げ', '直前240分 下げ']
res = {}; ncell = 0
for cn, tz in CL.items():
    Z = ZoneInfo(tz); I = []; SL = []; WD = []
    for d in days:
        if d.weekday() > 4: continue
        for s in range(96):
            t = dt.datetime(d.year, d.month, d.day, s // 4, 15 * (s % 4), tzinfo=Z)
            u = t.astimezone(U)
            if u.astimezone(Z).replace(tzinfo=None) != t.replace(tzinfo=None): continue                                  # 夏時間の始まりで存在しない時刻
            I.append(int(u.timestamp()) // 60); SL.append(s); WD.append(d.weekday())
    a = np.array(I); SL = np.array(SL); WD = np.array(WD); ud = a // 1440; uw = (ud + 3) % 7; tod = a % 1440
    base = (uw < 5) & (ud >= A0) & (ud <= A1) & ~np.isin(ud, list(HOL)) & ~((tod >= 1305) & (tod <= 1380)); fri = (ud - uw + 4) * 1440 + 1260; nh = ((a - 1305 + 1439) // 1440) * 1440 + 1305
    H1 = ud < cut20; H2 = ~H1; H3 = ud >= cut3; i = a - T0; ok_i = (i >= 300) & (i < X.N - 500); base &= ok_i; i = np.where(ok_i, i, 300); wi = X.wide[i]
    for b, v in X.bask.items():
        e0 = v[i]; pre = {}
        for lb in (60, 240):
            q = e0 - v[i - lb]; g = np.where(np.isnan(q) | X.wide[i - lb] | (np.abs(q) <= EPS), 0, np.sign(q)); pre[lb] = g
        for L in DUR:
            x = v[i + L] - e0; ok = base & ~wi & ~X.wide[i + L] & ~np.isnan(x) & (nh > a + L) & (a + L <= fri); up = ok & (x > EPS); dn = ok & (x < -EPS)
            C = [ok] + [ok & (WD == w) for w in range(5)] + [ok & (pre[lb] == sg) for lb in (60, 240) for sg in (1, -1)]
            for k, m in enumerate(C):
                cnt = [np.bincount(SL[m & h], minlength=96) for h in (H1, H2, H3)]
                for dr, wn in (('上', up), ('下', dn)):
                    w = [np.bincount(SL[m & h & wn], minlength=96) for h in (H1, H2, H3)]
                    for s in range(96):
                        n1, n2, n3 = (int(c[s]) for c in cnt)
                        if n1 < 200 or n2 < 150: continue
                        ncell += 1; res[(cn, b, s, L, k, dr)] = (int(w[0][s]), n1, int(w[1][s]), n2, int(w[2][s]), n3)
print('数えたセル', ncell); hm = lambda s: '%02d:%02d' % (s // 4, 15 * (s % 4)); pc = lambda w, n: 100 * w / n if n else float('nan')
f1 = [k for k, r in res.items() if r[0] / r[1] >= .59 and z(r[0], r[1]) >= 3.5]; f2 = [k for k in f1 if res[k][2] / res[k][3] >= .58 and z(res[k][2], res[k][3]) >= 3.0 and res[k][5] and res[k][4] / res[k][5] >= .56]
thin1 = [k for k, r in res.items() if r[1] >= 800 and r[0] / r[1] >= .57 and z(r[0], r[1]) >= 5]; thin2 = [k for k in thin1 if res[k][2] / res[k][3] >= .57 and z(res[k][2], res[k][3]) >= 3.5]
print('見つける期間を通過 %d、答え合わせも通過 %d / 薄い段: %d → %d' % (len(f1), len(f2), len(thin1), len(thin2)))
def nb(k):
    o = []
    for kk in ((k[0], k[1], (k[2] - 1) % 96) + k[3:], (k[0], k[1], (k[2] + 1) % 96) + k[3:]): o.append(kk)
    q = DUR.index(k[3])
    for j in (q - 1, q + 1):
        if 0 <= j < len(DUR): o.append((k[0], k[1], k[2], DUR[j], k[4], k[5]))
    R = [res.get(x) for x in o]; good = sum(1 for r in R if r and r[0] / r[1] >= .55 and r[2] / r[3] >= .55); return good, ' '.join('%.0f/%.0f' % (pc(r[0], r[1]), pc(r[2], r[3])) if r else '-' for r in R)
def line(k):
    r = res[k]; g, t = nb(k); return '%s %s %s %d分 %s → %s | %.1f%%(%d) → %.1f%%(%d) 直近3年 %.1f%%(%d) | 隣 %d: %s' % (k[0], k[1], hm(k[2]), k[3], CN[k[4]], k[5], pc(r[0], r[1]), r[1], pc(r[2], r[3]), r[3], pc(r[4], r[5]), r[5], g, t)
print('== 答え合わせも通過'); [print('  ' + line(k)) for k in sorted(f2)]
print('== 薄い段(両方通過)'); [print('  ' + line(k)) for k in sorted(k for k in thin2 if k not in f2)]
near = sorted((k for k in f1 if k not in f2 and res[k][2] / res[k][3] >= .56 and z(res[k][2], res[k][3]) >= 2.0), key=lambda k: -res[k][2] / res[k][3])
print('== 惜しい(答え合わせ 56% 以上・z 2.0 以上)', len(near)); [print('  ' + line(k)) for k in near[:40]]
print('== 見つける期間を通ったものの内訳', collections.Counter((k[0], k[1], k[5]) for k in f1).most_common(12)); m2 = [res[k][2] / res[k][3] for k in f1]; print('   答え合わせの平均 %.1f%%(偶然なら 50%% 前後)' % (100 * np.mean(m2) if m2 else float('nan')))
json.dump({'|'.join(map(str, k)): v for k, v in res.items()}, open(sys.argv[2], 'w'))

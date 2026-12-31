#!/usr/bin/env python3
"""Q241: ザオプションの「買った時から 1・3・5 分」の商品を、7 通貨 × 5 分きざみ × 時計 3 × 条件 17 で総当たりする。登録文面(ideas.csv の Q241)どおり、計算は 1 回。
使い方: python3 -I -B q241_fd_scan.py <q239_build_table.py の npz> <to_live.py のある場所> <出力フォルダー>"""
import sys, os, json, collections, datetime as dt
from zoneinfo import ZoneInfo
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.dont_write_bytecode = True
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); E0 = dt.datetime(2012, 1, 1, tzinfo=U); A0, A1, CUT, CUT3 = D(2012, 1, 2), D(2026, 12, 21), D(2020, 1, 1), D(2023, 12, 22)
P = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); LEN = (1, 3, 5); CLK = (('JST', 'Asia/Tokyo'), ('ロンドン', 'Europe/London'), ('NY', 'America/New_York')); JST = ZoneInfo('Asia/Tokyo'); NS = 288
CN = ['なし'] + ['曜日 ' + c for c in '月火水木金'] + ['直前5分 上げ', '直前5分 下げ', '直前15分 上げ', '直前15分 下げ', '直前60分 上げ', '直前60分 下げ', '直前5分 大きい上げ', '直前5分 大きい下げ', '直前15分 大きい上げ', '直前15分 大きい下げ', 'ゴトー日']
def be(p, L): return 1 / (1.95 if p == 'USDJPY' and L == 1 else 1.90)
def z(w, n): return (w / n - 0.5) / (0.25 / n) ** .5 if n else float('nan')
def slots(tz, gotobi):
    """建ての候補: 分(2012-01-01 00:00 UTC から)・slot(5 分きざみ)・曜日(時計の日付)・UTC の日(2012-01-01 から)・ゴトー日か"""
    Z = ZoneInfo(tz); T = []; S = []; W = []; UD = []; G = []; d = D(2011, 12, 31); gt = {}
    while d <= A1 + 2 * DAY:
        for s in range(NS):
            l = dt.datetime(d.year, d.month, d.day, s // 12, 5 * (s % 12), tzinfo=Z); u = l.astimezone(U)
            if u.astimezone(Z).replace(tzinfo=None) != l.replace(tzinfo=None): continue
            m = u.hour * 60 + u.minute; wd = u.weekday(); ud = u.date()
            if not (m >= 1380 or m <= 1190) or not A0 <= ud <= A1: continue
            if wd == 5 or (wd == 6 and m < 1380) or (wd == 4 and m >= 1380): continue
            j = u.astimezone(JST).date()
            if (j.month, j.day) in ((12, 24), (12, 25), (12, 31), (1, 1)): continue
            if j not in gt: gt[j] = bool(j.weekday() < 5 and gotobi(j))
            T.append(int((u - E0).total_seconds()) // 60); S.append(s); W.append(d.weekday()); UD.append((ud - D(2012, 1, 1)).days); G.append(gt[j])
        d += DAY
    k = np.argsort(np.array(T), kind='stable'); return [np.array(x)[k] for x in (T, S, W, UD, G)]
def big(a, ok, S):
    """a が、同じ slot の読めた直前 250 回(100 回以上)の 75% 点以上か"""
    r = np.zeros(len(a), bool); od = np.argsort(S, kind='stable'); cut = np.searchsorted(S[od], np.arange(NS + 1))
    for s in range(NS):
        i = od[cut[s]:cut[s + 1]]; i = i[ok[i]]; x = a[i]
        for k in range(100, min(250, len(i))): r[i[k]] = x[k] >= np.percentile(x[:k], 75)
        if len(i) > 250: r[i[250:]] = x[250:] >= np.percentile(np.lib.stride_tricks.sliding_window_view(x, 250)[:len(i) - 250], 75, axis=1)
    return r
class Px:
    def __init__(s, f, p):
        Z = np.load(f); o, c = Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64); w = Z[p + '_w'].astype(np.int64); has = o >= 0; n = len(o); idx = np.arange(n); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]
        s.v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); s.v[m] = c[prev[m]]; s.med = float(np.median(w[(idx % 60 == 0) & (Z[p + '_s'] == 1)])); s.wide = w > 3 * s.med; s.n = n
def conditions(v, T, S, W, G, jst):
    e = v[T]; ev = e >= 0; sg = {}; bg = {}
    for k in (5, 15, 60):
        r = v[T - k]; ok = ev & (r >= 0); df = np.where(ok, e - r, 0); sg[k] = np.where(df >= 2, 1, np.where(df <= -2, -1, 0))
        if k != 60: bg[k] = big(np.abs(np.log(np.where(ok, e, 1) / np.where(ok, r, 1))), ok, S)
    return e, [ev] + [ev & (W == w) for w in range(5)] + [sg[k] == q for k in (5, 15, 60) for q in (1, -1)] + [bg[k] & (sg[k] == q) for k in (5, 15) for q in (1, -1)] + ([ev & G] if jst else [])
def one(a):
    f, p, SL = a; X = Px(f, p); res = {}; c0, c3 = (CUT - D(2012, 1, 1)).days, (CUT3 - D(2012, 1, 1)).days
    for ck, (T, S, W, UD, G) in SL.items():
        e, C = conditions(X.v, T, S, W, G, ck == 'JST'); H = [UD < c0, UD >= c0, UD >= c3]
        for L in LEN:
            x = X.v[T + L]; ok = (e >= 0) & (x >= 0) & ~X.wide[T] & ~X.wide[T + L]; up = ok & (x - e >= 2); dn = ok & (x - e <= -2)
            for k, m in enumerate(C):
                n = [np.bincount(S[ok & m & h], minlength=NS) for h in H]
                for dr, wn in (('上', up), ('下', dn)):
                    w = [np.bincount(S[wn & m & h], minlength=NS) for h in H]
                    for s in np.flatnonzero((n[0] >= 300) & (n[1] >= 250)): res[(p, ck, int(s), L, k, dr)] = tuple(int(q[s]) for i in range(3) for q in (w[i], n[i]))
    return p, X.med, res
hm = lambda s: '%02d:%02d' % (s // 12, 5 * (s % 12)); pc = lambda w, n: 100 * w / n if n else float('nan')
def report(res):
    P_ = []; pr = P_.append; pr('数えたセル %d' % len(res)); ln = lambda k, a: be(k[0], k[3]) + a
    f1 = [k for k, r in res.items() if r[0] / r[1] >= ln(k, .03) and z(r[0], r[1]) >= 4.5]; f2 = [k for k in f1 if res[k][2] / res[k][3] >= ln(k, .03) and z(res[k][2], res[k][3]) >= 3.5 and res[k][5] and res[k][4] / res[k][5] >= ln(k, .01)]
    t1 = [k for k, r in res.items() if r[1] >= 1500 and r[0] / r[1] >= ln(k, .015) and z(r[0], r[1]) >= 5]; t2 = [k for k in t1 if res[k][2] / res[k][3] >= ln(k, .015) and z(res[k][2], res[k][3]) >= 4]
    def nb(k): o = [(l, res.get(k[:3] + (l,) + k[4:])) for l in {1: (3,), 3: (1, 5), 5: (3,)}[k[3]]]; o = [(l, x) for l, x in o if x]; return o, sum(x[0] / x[1] >= be(k[0], l) and x[2] / x[3] >= be(k[0], l) for l, x in o)
    def line(k): r = res[k]; o, g = nb(k); return '%s %s %s %d分 %s → %s | %.1f%%(%d) → %.1f%%(%d) 直近3年 %.1f%%(%d) | %s 隣: %s' % (k[1], hm(k[2]), k[0], k[3], CN[k[4]], k[5], pc(r[0], r[1]), r[1], pc(r[2], r[3]), r[3], pc(r[4], r[5]), r[5], '台地' if g else '孤立', ' '.join('%d分 %.0f/%.0f' % (l, pc(x[0], x[1]), pc(x[2], x[3])) for l, x in o))
    key = lambda k: (k[1], k[2], k[0], k[3], k[4]); pr('見つける期間を通過 %d、答え合わせも通過 %d(台地 %d)/ 薄い段 %d → %d' % (len(f1), len(f2), sum(nb(k)[1] > 0 for k in f2), len(t1), len(t2)))
    pr('   見つける期間を通ったものの答え合わせの平均 %.1f%%' % (100 * np.mean([res[k][2] / res[k][3] for k in f1]) if f1 else float('nan'))); pr('== 答え合わせも通過'); [pr('  ' + line(k)) for k in sorted(f2, key=key)]
    pr('== 薄い段(両方通過、上と重ならないもの)'); [pr('  ' + line(k)) for k in sorted(set(t2) - set(f2), key=key)]
    near = [k for k in f1 if k not in f2 and res[k][2] / res[k][3] >= ln(k, .015) and z(res[k][2], res[k][3]) >= 2.5]; pr('== 惜しい(答え合わせ 分岐 + 1.5pt 以上・z 2.5 以上) %d' % len(near)); [pr('  ' + line(k)) for k in sorted(near, key=key)[:60]]
    pr('== 見つける期間を通ったものの内訳 ' + str(collections.Counter((k[1], hm(k[2]), k[5]) for k in f1).most_common(25))); return '\n'.join(P_), f2, t2
if __name__ == '__main__':
    f, ops, out = sys.argv[1:4]; sys.path.insert(0, ops); import to_live; SL = {ck: slots(tz, to_live.is_gotobi) for ck, tz in CLK}; print('建ての候補', {k: len(v[0]) for k, v in SL.items()}, flush=True); res = {}
    with ProcessPoolExecutor(4) as ex:
        for p, med, r in ex.map(one, [(f, p, SL) for p in P]): res.update(r); print(p, '毎正時の値幅の中央値', med, 'セル', len(r), flush=True)
    t, f2, t2 = report(res); print(t); os.makedirs(out, exist_ok=True); open(os.path.join(out, 'q241_out.txt'), 'w', encoding='utf-8').write(t + '\n'); json.dump({'|'.join(map(str, k)): v for k, v in res.items()}, open(os.path.join(out, 'q241_cells.json'), 'w'))
    json.dump(dict(passed=[list(k) for k in f2], thin=[list(k) for k in t2]), open(os.path.join(out, 'q241_passed.json'), 'w'), ensure_ascii=False)

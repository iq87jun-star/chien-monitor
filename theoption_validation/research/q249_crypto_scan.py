#!/usr/bin/env python3
"""Q249: ザオプションの暗号資産の短期(買った時から 1・3・5 分、1.90 倍)を、BTC・ETH × 5 分きざみ × 時計 3 × 条件 13 で総当たりする。登録文面(ideas.csv の Q249)どおり、計算は 1 回。
使い方: python3 -I -B q249_crypto_scan.py <q249_crypto_table.py の npz> <出力フォルダー>"""
import sys, os, json, collections, datetime as dt
from zoneinfo import ZoneInfo
from concurrent.futures import ProcessPoolExecutor
import numpy as np
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); E0 = dt.datetime(2017, 8, 1, tzinfo=U); LAST = D(2026, 11, 30); A0, CUT, CUT3 = D(2018, 1, 1), D(2022, 1, 1), D(2023, 12, 1); BE = 1 / 1.90; NS = 288
LEN = (1, 3, 5); CLK = (('JST', 'Asia/Tokyo'), ('ロンドン', 'Europe/London'), ('NY', 'America/New_York'))
CN = ['なし', '平日', '土日'] + ['直前%d分 %s' % (k, a) for k in (5, 15, 60) for a in ('上げ', '下げ')] + ['直前%d分 大きい%s' % (k, a) for k in (5, 15) for a in ('上げ', '下げ')]
def z(w, n): return (w / n - 0.5) / (0.25 / n) ** .5 if n else float('nan')
def slots(tz):
    """建ての候補: 分(2017-08-01 00:00 UTC から)・slot・土日か(時計の日付)・UTC の日(2018-01-01 から)。23:00〜19:50 UTC だけ"""
    Z = ZoneInfo(tz); T = []; S = []; W = []; UD = []; d = D(2017, 8, 16)
    while d <= LAST + 2 * DAY:
        for s in range(NS):
            l = dt.datetime(d.year, d.month, d.day, s // 12, 5 * (s % 12), tzinfo=Z); u = l.astimezone(U)
            if u.astimezone(Z).replace(tzinfo=None) != l.replace(tzinfo=None): continue
            m = u.hour * 60 + u.minute
            if not (m >= 1380 or m <= 1190) or u.date() > LAST: continue
            T.append(int((u - E0).total_seconds()) // 60); S.append(s); W.append(d.weekday() >= 5); UD.append((u.date() - A0).days)
        d += DAY
    k = np.argsort(np.array(T), kind='stable'); return [np.array(x)[k] for x in (T, S, W, UD)]
def big(a, ok, S):
    """a が、同じ slot の読めた直前 250 回(100 回以上)の 75% 点以上か"""
    r = np.zeros(len(a), bool); od = np.argsort(S, kind='stable'); cut = np.searchsorted(S[od], np.arange(NS + 1))
    for s in range(NS):
        i = od[cut[s]:cut[s + 1]]; i = i[ok[i]]; x = a[i]
        for k in range(100, min(250, len(i))): r[i[k]] = x[k] >= np.percentile(x[:k], 75)
        if len(i) > 250: r[i[250:]] = x[250:] >= np.percentile(np.lib.stride_tricks.sliding_window_view(x, 250)[:len(i) - 250], 75, axis=1)
    return r
def values(o, c):
    """時刻 t の値 = t に始まる足の始値、無ければ直前 10 分以内の最後の足の終値、それも無ければ −1"""
    has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; return v
def one(a):
    f, p, SL = a; Z_ = np.load(f); v = values(Z_[p + '_o'], Z_[p + '_c']); v = np.r_[v, np.full(10, -1)]; res = {}; c0, c3 = (CUT - A0).days, (CUT3 - A0).days
    for ck, (T, S, W, UD) in SL.items():
        e = v[T]; ev = e >= 0; sg = {}; bg = {}
        for k in (5, 15, 60):
            r = v[T - k]; ok = ev & (r >= 0); df = np.where(ok, e - r, 0); sg[k] = np.sign(df)
            if k != 60: bg[k] = big(np.abs(np.log(np.where(ok, e, 1) / np.where(ok, r, 1))), ok, S)
        C = [ev, ev & ~W, ev & W] + [sg[k] == q for k in (5, 15, 60) for q in (1, -1)] + [bg[k] & (sg[k] == q) for k in (5, 15) for q in (1, -1)]; H = [(UD >= 0) & (UD < c0), UD >= c0, UD >= c3]
        for L in LEN:
            x = v[T + L]; ok = ev & (x >= 0); up = ok & (x > e); dn = ok & (x < e)
            for k, m in enumerate(C):
                n = [np.bincount(S[ok & m & h], minlength=NS) for h in H]
                for dr, wn in (('上', up), ('下', dn)):
                    w = [np.bincount(S[wn & m & h], minlength=NS) for h in H]
                    for s in np.flatnonzero((n[0] >= 300) & (n[1] >= 250)): res[(p, ck, int(s), L, k, dr)] = tuple(int(q[s]) for i in range(3) for q in (w[i], n[i]))
    return p, res
hm = lambda s: '%02d:%02d' % (s // 12, 5 * (s % 12)); pc = lambda w, n: 100 * w / n if n else float('nan')
def report(res):
    P_ = []; pr = P_.append; pr('数えたセル %d' % len(res))
    f1 = [k for k, r in res.items() if r[0] / r[1] >= BE + .03 and z(r[0], r[1]) >= 4.5]; f2 = [k for k in f1 if res[k][2] / res[k][3] >= BE + .03 and z(res[k][2], res[k][3]) >= 3.5 and res[k][5] and res[k][4] / res[k][5] >= BE + .01]
    t1 = [k for k, r in res.items() if r[1] >= 1000 and r[0] / r[1] >= BE + .015 and z(r[0], r[1]) >= 4]; t2 = [k for k in t1 if res[k][2] / res[k][3] >= BE + .015 and z(res[k][2], res[k][3]) >= 3.5]
    def nb(k): o = [(l, res.get(k[:3] + (l,) + k[4:])) for l in {1: (3,), 3: (1, 5), 5: (3,)}[k[3]]]; o = [(l, x) for l, x in o if x]; return o, sum(x[0] / x[1] >= BE and x[2] / x[3] >= BE for l, x in o)
    def line(k): r = res[k]; o, g = nb(k); return '%s %s %s %d分 %s → %s | %.1f%%(%d) → %.1f%%(%d) 直近3年 %.1f%%(%d) | %s 隣: %s' % (k[1], hm(k[2]), k[0], k[3], CN[k[4]], k[5], pc(r[0], r[1]), r[1], pc(r[2], r[3]), r[3], pc(r[4], r[5]), r[5], '台地' if g else '孤立', ' '.join('%d分 %.0f/%.0f' % (l, pc(x[0], x[1]), pc(x[2], x[3])) for l, x in o))
    key = lambda k: (k[1], k[2], k[0], k[3], k[4]); pr('見つける期間を通過 %d、答え合わせも通過 %d(台地 %d)/ 薄い段 %d → %d' % (len(f1), len(f2), sum(nb(k)[1] > 0 for k in f2), len(t1), len(t2)))
    pr('   見つける期間を通ったものの答え合わせの平均 %.1f%%' % (100 * np.mean([res[k][2] / res[k][3] for k in f1]) if f1 else float('nan'))); pr('== 答え合わせも通過'); [pr('  ' + line(k)) for k in sorted(f2, key=key)]
    pr('== 薄い段(両方通過、上と重ならないもの)'); [pr('  ' + line(k)) for k in sorted(set(t2) - set(f2), key=key)]
    pr('== 見つける期間だけ通過'); [pr('  ' + line(k)) for k in sorted(set(f1) - set(f2), key=key)[:60]]
    top = sorted((k for k in res if res[k][1] >= 1000), key=lambda k: -min(res[k][0] / res[k][1], res[k][2] / res[k][3]))[:12]; pr('== 参考: 両方の期間の低い側が高い順(1,000 回以上)'); [pr('  ' + line(k)) for k in top]; return '\n'.join(P_), f2, t2
if __name__ == '__main__':
    f, out = sys.argv[1:3]; SL = {ck: slots(tz) for ck, tz in CLK}; print('建ての候補', {k: len(v[0]) for k, v in SL.items()}, flush=True); res = {}
    with ProcessPoolExecutor(2) as ex:
        for p, r in ex.map(one, [(f, p, SL) for p in ('BTC', 'ETH')]): res.update(r); print(p, 'セル', len(r), flush=True)
    t, f2, t2 = report(res); print(t); os.makedirs(out, exist_ok=True); open(os.path.join(out, 'q249_out.txt'), 'w', encoding='utf-8').write(t + '\n'); json.dump({'|'.join(map(str, k)): v for k, v in res.items()}, open(os.path.join(out, 'q249_cells.json'), 'w')); json.dump(dict(passed=[list(k) for k in f2], thin=[list(k) for k in t2]), open(os.path.join(out, 'q249_passed.json'), 'w'), ensure_ascii=False)

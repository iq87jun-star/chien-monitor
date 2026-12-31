#!/usr/bin/env python3
"""Q238: Deriv の株価指数 9 本の 15〜60 分の上下を、HistData の 1 分足(買値)16 年で総当たり + 名指しの 22 の形。登録文面(ideas.csv の Q238)どおり、計算は 1 回。
使い方: python3 -I -B q238_index_scan.py <表のフォルダー(q238_build_table.py の出力)> <出力フォルダー>
"""
import sys, os, json, collections, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
sys.dont_write_bytecode = True
D = dt.date; U = dt.timezone.utc; T0 = D(2011, 1, 1); DAY = dt.timedelta(days=1); A0, A1 = D(2011, 1, 3), D(2026, 11, 13); CUT, CUT3 = D(2019, 1, 1), D(2023, 11, 14); LEN = (15, 30, 45, 60); NY = 'America/New_York'
IX = {  # 取引所の時計、現物の寄り・引け、Deriv で買える区切り(現地の分。翌日は +1440)
 'SPXUSD': (NY, (9, 30), (16, 0), [(120, 960)]), 'NSXUSD': (NY, (9, 30), (16, 0), [(120, 960)]), 'JPXJPY': ('Asia/Tokyo', (9, 0), (15, 0), [(540, 1740)]),
 'GRXEUR': ('Europe/Berlin', (9, 0), (17, 30), [(480, 1290)]), 'ETXEUR': ('Europe/Berlin', (9, 0), (17, 30), [(480, 1260)]), 'FRXEUR': ('Europe/Berlin', (9, 0), (17, 30), [(480, 1290)]),
 'UKXGBP': ('Europe/London', (8, 0), (16, 30), [(420, 1260)]), 'HKXHKD': ('Asia/Hong_Kong', (9, 30), (16, 0), [(570, 720), (780, 960)]), 'AUXAUD': ('Australia/Sydney', (10, 0), (16, 0), [(600, 990), (1050, 1800)])}
CLK = [(p, IX[p][0]) for p in IX] + [('JPXJPY', NY), ('AUXAUD', NY)]
CN = ['なし'] + ['曜日 ' + c for c in '月火水木金'] + ['直前60分 上げ', '直前60分 下げ', '直前240分 上げ', '直前240分 下げ', '引けから 上げ', '引けから 下げ', '引けから 大きい上げ', '引けから 大きい下げ', '直前60分 大きい上げ', '直前60分 大きい下げ', '前回の現物 上げ', '前回の現物 下げ']
def z(w, n): return (w / n - 0.5) / np.sqrt(0.25 / n) if n else float('nan')
def utcmin(d, hh, mm, Z):
    t = dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=Z); u = t.astimezone(U)
    return None if u.astimezone(Z).replace(tzinfo=None) != t.replace(tzinfo=None) else int((u - dt.datetime(2011, 1, 1, tzinfo=U)).total_seconds()) // 60
class Index:
    def __init__(s, folder, p):
        Z = np.load(os.path.join(folder, p + '.npz')); o = Z['o'].astype(np.int64); c = Z['c'].astype(np.int64); n = len(o); has = o >= 0; idx = np.arange(n); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]
        v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; s.v = v; s.n = n; s.p = p; s.tz = ZoneInfo(IX[p][0]); s.seg = IX[p][3]
        oh, ch = IX[p][1], IX[p][2]; s.op, s.cl = [], []; d = T0
        while d <= A1:
            if d.weekday() < 5: q = (15, 30) if p == 'JPXJPY' and d >= D(2024, 11, 5) else ch; s.op.append(utcmin(d, *oh, s.tz)); s.cl.append(utcmin(d, *q, s.tz))
            d += DAY
        s.op = np.array(s.op); s.cl = np.array(s.cl)
    def val(s, t): t = np.asarray(t); ok = (t >= 0) & (t < s.n); return np.where(ok, s.v[np.where(ok, t, 0)], -1)
def entries(X, tzname, slots=range(96)):
    """建ての候補(時計の 15 分きざみ、買える区切りの中)。t = 分(2011-01-01 00:00 UTC から)、slot、曜日(時計の日付)、UTC の日付、買える残りの分"""
    Z = ZoneInfo(tzname); T = []; S = []; W = []; UD = []; R = []; d = A0 - DAY
    while d <= A1 + DAY:
        for s in slots:
            t = utcmin(d, s // 4, 15 * (s % 4), Z)
            if t is None: continue
            u = dt.datetime(2011, 1, 1, tzinfo=U) + dt.timedelta(minutes=t); ud = u.date()
            if ud.weekday() > 4 or not A0 <= ud <= A1: continue
            l = u.astimezone(X.tz); m = l.hour * 60 + l.minute; left = -1
            for a, b in X.seg:
                for mm in (m, m + 1440):
                    if a <= mm <= b and not (X.p == 'AUXAUD' and a == 600 and u.hour >= 12): left = b - mm
            if left < 15: continue
            T.append(t); S.append(s); W.append(d.weekday()); UD.append((ud - T0).days); R.append(left)
        d += DAY
    k = np.argsort(np.array(T), kind='stable'); return [np.array(x)[k] for x in (T, S, W, UD, R)]
def big(rate, ok, S):
    """|率| が、同じ slot の直前 250 回(100 回以上)の 75% 点以上か"""
    r = np.zeros(len(rate), bool); a = np.abs(rate)
    for s in np.unique(S):
        i = np.where((S == s) & ok)[0]; x = a[i]
        for k in range(100, min(250, len(i))): r[i[k]] = x[k] >= np.percentile(x[:k], 75)
        if len(i) > 250: r[i[250:]] = x[250:] >= np.percentile(np.lib.stride_tricks.sliding_window_view(x, 250)[:len(i) - 250], 75, axis=1)
    return r
def conditions(X, T, S, W):
    e = X.val(T); ev = e >= 0; j = np.searchsorted(X.cl, T, side='left') - 1; jj = np.maximum(j, 0); ref = {60: X.val(T - 60), 240: X.val(T - 240), 'c': np.where(j >= 0, X.val(X.cl[jj]), -1)}; op = np.where(j >= 0, X.val(X.op[jj]), -1); sg = {}; bg = {}
    for k, r in ref.items():
        ok = ev & (r > 0); df = np.where(ok, e - r, 0); sg[k] = np.where(df > 5, 1, np.where(df < -5, -1, 0))
        if k != 240: bg[k] = big(np.where(ok, np.log(np.where(ok, e, 1) / np.where(ok, r, 1)), 0.0), ok, S)
    c = ref['c']; ok = (c > 0) & (op > 0); df = np.where(ok, c - op, 0); sg['p'] = np.where(df > 5, 1, np.where(df < -5, -1, 0))
    return e, [ev] + [ev & (W == w) for w in range(5)] + [ev & (sg[k] == q) for k in (60, 240, 'c') for q in (1, -1)] + [ev & bg[k] & (sg[k] == q) for k in ('c', 60) for q in (1, -1)] + [ev & (sg['p'] == q) for q in (1, -1)]
def scan(folder):
    res = {}; ncell = 0; c0, c3 = (CUT - T0).days, (CUT3 - T0).days; NAMED = collections.OrderedDict()
    for p, tz in CLK:
        X = Index(folder, p); T, S, W, UD, R = entries(X, tz); e, C = conditions(X, T, S, W); H = [UD < c0, UD >= c0, UD >= c3]; ck = 'NY' if tz == NY else '現地'
        for L in LEN:
            x = X.val(T + L); ok = (R >= L) & (x >= 0) & (e >= 0); up = ok & (x - e > 5); dn = ok & (x - e < -5)
            for k, m in enumerate(C):
                cnt = [np.bincount(S[ok & m & h], minlength=96) for h in H]
                for dr, wn in (('上', up), ('下', dn)):
                    w = [np.bincount(S[wn & m & h], minlength=96) for h in H]
                    for s in range(96):
                        n = [int(a[s]) for a in cnt]
                        if n[0] < 200 or n[1] < 150: continue
                        ncell += 1; res[(p, ck, s, L, k, dr)] = (int(w[0][s]), n[0], int(w[1][s]), n[1], int(w[2][s]), n[2])
            if tz == IX[p][0]:
                def tab(sel, wn): return [(int((wn & sel & h).sum()), int((ok & sel & h).sum())) for h in H]
                if p in ('SPXUSD', 'NSXUSD') and L == 60: s8 = S == 8; NAMED['N1a %s 02:00→03:00 上 毎日' % p] = tab(s8 & C[0], up); NAMED['N1b %s 02:00→03:00 上 前回の現物が下げ' % p] = tab(s8 & C[17], up)
                if L == 30:
                    hh, mm = IX[p][2]; s0 = (hh * 60 + mm - 30) // 15; late = p == 'JPXJPY'; sl = np.where(UD >= (D(2024, 11, 5) - T0).days, 60, 58) == S if late else S == s0
                    follow = (up & C[10]) | (dn & C[11]); NAMED['N2a %s 引け前30分 引けからの動きと同じ向き 毎日' % p] = tab(sl & (C[10] | C[11]), follow); NAMED['N2b %s 同 大きい日' % p] = tab(sl & (C[12] | C[13]), follow)
    return res, ncell, NAMED
hm = lambda s: '%02d:%02d' % (s // 4, 15 * (s % 4)); pc = lambda w, n: 100 * w / n if n else float('nan')
def report(res, ncell, NAMED, out):
    P = []; pr = P.append; pr('数えたセル %d' % ncell); f1 = [k for k, r in res.items() if r[0] / r[1] >= .59 and z(r[0], r[1]) >= 3.5]; f2 = [k for k in f1 if res[k][2] / res[k][3] >= .58 and z(res[k][2], res[k][3]) >= 3.0 and res[k][5] and res[k][4] / res[k][5] >= .56]
    t1 = [k for k, r in res.items() if r[1] >= 800 and r[0] / r[1] >= .57 and z(r[0], r[1]) >= 5]; t2 = [k for k in t1 if res[k][2] / res[k][3] >= .57 and z(res[k][2], res[k][3]) >= 3.5]
    def line(k):
        r = res[k]; q = LEN.index(k[3]); o = [res.get((k[0], k[1], (k[2] + a) % 96) + k[3:]) for a in (-1, 1)] + [res.get(k[:3] + (LEN[j],) + k[4:]) for j in (q - 1, q + 1) if 0 <= j < 4]; o = [x for x in o if x]; g = sum(1 for x in o if x[0] / x[1] >= .55 and x[2] / x[3] >= .55); need = {4: 3, 3: 2, 2: 2}.get(len(o), 99)
        return '%s %s %s %d分 %s → %s | %.1f%%(%d) → %.1f%%(%d) 直近3年 %.1f%%(%d) | 隣 %d/%d %s: %s' % (k[0], k[1], hm(k[2]), k[3], CN[k[4]], k[5], pc(r[0], r[1]), r[1], pc(r[2], r[3]), r[3], pc(r[4], r[5]), r[5], g, len(o), '台地' if g >= need else '孤立', ' '.join('%.0f/%.0f' % (pc(x[0], x[1]), pc(x[2], x[3])) for x in o))
    pr('見つける期間を通過 %d、答え合わせも通過 %d / 薄い段 %d → %d' % (len(f1), len(f2), len(t1), len(t2))); pr('== 答え合わせも通過'); [pr('  ' + line(k)) for k in sorted(f2)]; pr('== 薄い段(両方通過、上と重ならないもの)'); [pr('  ' + line(k)) for k in sorted(set(t2) - set(f2))]
    near = sorted((k for k in f1 if k not in f2 and res[k][2] / res[k][3] >= .56 and z(res[k][2], res[k][3]) >= 2), key=lambda k: -res[k][2] / res[k][3]); pr('== 惜しい(答え合わせ 56%% 以上・z 2 以上) %d' % len(near)); [pr('  ' + line(k)) for k in near[:40]]
    pr('== 見つける期間を通ったものの内訳 ' + str(collections.Counter((k[0], k[1], k[5]) for k in f1).most_common(14))); pr('   答え合わせの平均 %.1f%%' % (100 * np.mean([res[k][2] / res[k][3] for k in f1]) if f1 else float('nan')))
    pr('== 名指しの形'); 
    for k, (a, b, c) in NAMED.items(): w, n = a[0] + b[0], a[1] + b[1]; pr('  %-44s 全 %.1f%%(%d/%d) z %.2f | 〜2018 %.1f%%(%d) | 2019〜 %.1f%%(%d) | 直近3年 %.1f%%(%d) %s' % (k, pc(w, n), w, n, z(w, n), pc(*a), a[1], pc(*b), b[1], pc(*c), c[1], '合格' if pc(*a) >= 58 and pc(*b) >= 58 and z(w, n) >= 3 and pc(*c) >= 56 else '惜しい' if pc(*a) >= 55 and pc(*b) >= 55 else '不合格'))
    print('\n'.join(P)); open(os.path.join(out, 'q238_out.txt'), 'w', encoding='utf-8').write('\n'.join(P) + '\n'); json.dump({'|'.join(map(str, k)): v for k, v in res.items()}, open(os.path.join(out, 'q238_cells.json'), 'w'))
if __name__ == '__main__': a, b, c = scan(sys.argv[1]); report(a, b, c, sys.argv[2])

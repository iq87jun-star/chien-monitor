#!/usr/bin/env python3
"""Q261: 値段の区切り(キリ番 = 50 pip ごと)の前後で、1・3・5 分の値動きに片寄りがあるか。(A) 突き抜け・(B) 手前・(C) オプションの締めの前 = 16 セルを、本物の区切りと、にせの区切り(xx.25・xx.75)の両方で数える。登録文面(ideas.csv の Q261)どおり、計算は 1 回。
値・買える時間・除く日・1 日の区切り・幅の広い分・期間・順に取る決まりは q250_burst.py の load・eligible・greedy の写し。
使い方: python3 -I -B q261_round_numbers.py <q239_build_table.py の npz> <出力フォルダー>
文の読み方(計算の前に決めた): 60 分の中の読めない分は「届いていない」とする/15 分の動き = v[t] − v[t−15]/建てか判定が読めない・幅が広い回は、順に取る前に飛ばす/1 分遅れ = 同じ取引を 1 分後に買い、買ってから同じ長さで判定/差の z = 本物とにせを同じ日どうしで引いた、日ごとの影響の 2 乗和から。"""
import sys, os, json, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
D = dt.date; U = dt.timezone.utc; E0 = dt.datetime(2012, 1, 1, tzinfo=U); Z0 = D(2012, 1, 1); ND = (D(2027, 1, 1) - Z0).days + 2; NY = ZoneInfo('America/New_York'); nan = float('nan')
FX = ('USDJPY', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY', 'EURUSD', 'AUDUSD'); LEN = (1, 3, 5); LV = {0: ('本物', '00', '50'), 500: ('にせ', '25', '75')}; SES = ('8〜15時', '15〜21時', '21〜4:50')
I = [(x - Z0).days for x in (D(2012, 1, 1), D(2020, 1, 1), D(2023, 12, 22), D(2026, 12, 22))]; PER = {'見つける': (I[0], I[1]), '答え合わせ': (I[1], I[3]), '直近3年': (I[2], I[3])}
FORM = {'A': ('A 突き抜け', ('続く', '戻る'), LEN), 'B': ('B 手前', ('跳ね返る', '突き抜ける'), LEN), 'CN': ('C NY10:00の前', ('寄る', '離れる'), (5,)), 'CJ': ('C 日本15:00の前', ('寄る', '離れる'), (5,))}
def load(f, p):
    """値(時刻 t に始まる足の始値、無ければ直前 10 分以内の終値、無ければ −1)・幅が広い分・最初の分(UTC、2012-01-01 から)"""
    Z = np.load(f); o, c = Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64); has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]
    w = Z[p + '_w'].astype(np.int64); med = float(np.median(w[(idx % 60 == 0) & (Z[p + '_s'] == 1)])) if (Z[p + '_s'] == 1).any() else 0; return v, w > 3 * med if med else np.zeros(len(o), bool), int(Z['t0']) - int(E0.timestamp()) // 60
def eligible(p, n, off):
    """建てる分か、区切りの日(8:00 JST が入る JST の日付。2012-01-01 からの日数)、時間帯(0・1・2)"""
    t = np.arange(n) + off; m = t % 1440; ud = t // 1440; wd = (ud + 6) % 7   # 2012-01-01 = 日曜 → 6
    ok = (m >= 1380) | (m <= (1070 if p == 'NZDJPY' else 1190)); ok &= ~((wd == 5) | ((wd == 6) & (m < 1380)) | ((wd == 4) & (m >= 1380)))
    jd = (t + 540) // 1440; bad = np.array([(x.month, x.day) in ((12, 24), (12, 25), (12, 31), (1, 1)) for x in (Z0 + dt.timedelta(days=int(k)) for k in range(int(jd.min()), int(jd.max()) + 1))]); ok &= ~bad[jd - jd.min()]
    return ok, (t + 60) // 1440, np.where((m >= 1380) | (m < 360), 0, np.where(m < 720, 1, 2))
def greedy(t, L):
    k = []; nx = -1
    for i, x in enumerate(t.tolist()):
        if x >= nx: k.append(i); nx = x + L
    return np.array(k, np.int64)
def cutoffs(n, off):
    """オプションの締め(NY 10:00 = 夏時間つき、日本 15:00 = 6:00 UTC)の分。表の頭からの番号"""
    N = [Z0 + dt.timedelta(days=k) for k in range(off // 1440 - 1, (off + n) // 1440 + 2)]; mi = lambda u: int((u - E0).total_seconds()) // 60 - off
    return {'CN': np.array([mi(dt.datetime(d.year, d.month, d.day, 10, tzinfo=NY)) for d in N]), 'CJ': np.array([mi(dt.datetime(d.year, d.month, d.day, 6, tzinfo=U)) for d in N])}
def quiet(v, t, X, s):
    """直前 60 分(t−60〜t−1)の読めた値が、一度も X に届いていないか(s = X へ向かう向き)"""
    W = v[t[:, None] - np.arange(1, 61)]; return ((W < 0) | (s[:, None] * (X[:, None] - W) > 0)).all(1)
def signals(v, ok, cuts, h):
    """区切り X = 1000 の倍数 + h。形 → (建てる分, 1 つ目の側〔続く・跳ね返る・寄る〕の向き, X)"""
    T = np.flatnonzero(ok & (v >= 0)); T = T[T >= 60]; x = v[T]; a, b = v[T - 1], v[T - 15]; lo = (x - h - 1) // 1000 * 1000 + h; hi = (x - h) // 1000 * 1000 + h + 1000; S = {}   # lo・hi = すぐ下・すぐ上の区切り(ちょうどの値は含まない)
    A = np.where((a >= 0) & (a < lo), 1, np.where(a > hi, -1, 0)); B = np.where((hi - x <= 40) & (b >= 0) & (x - b >= 100), 1, np.where((x - lo <= 40) & (b - x >= 100), -1, 0))
    for nm, g, up, dn, k in (('A', A, lo, hi, 1), ('B', B, hi, lo, -1)):
        j = np.flatnonzero(g); s = g[j]; X = np.where(s > 0, up[j], dn[j]); q = quiet(v, T[j], X, s); S[nm] = T[j][q], k * s[q], X[q]
    for nm, c in cuts.items():
        t = np.sort((c[:, None] - np.arange(5, 31, 5)).ravel()); t = t[(t >= 0) & (t < len(v))]; t = t[ok[t] & (v[t] >= 0)]; r = (v[t] - h) % 1000; g = np.where((r >= 60) & (r <= 300), -1, np.where((r >= 700) & (r <= 940), 1, 0)); j = g != 0; S[nm] = t[j], g[j], (v[t] - r + np.where(g > 0, 1000, 0))[j]
    return S
def take(v, wide, day, ses, off, ip, h, L, t, s, X):
    """取引の表: 通貨・分・日・時間帯・区切りの種類(0 = 00 か 25、1 = 50 か 75)・向き・動き・1 分遅れが読めるか・1 分遅れの動き"""
    g = (v[t + L] >= 0) & ~wide[t] & ~wide[t + L]; t, s, X = t[g], s[g], X[g]; k = greedy(t, L); t, s, X = t[k], s[k], X[k]; a, b = v[t + 1], v[t + 1 + L]; q = (a >= 0) & (b >= 0) & ~wide[t + 1] & ~wide[t + 1 + L]
    return np.c_[np.full(len(t), ip), t + off, day[t], ses[t], (X - h) // 1000 % 2, s, s * (v[t + L] - v[t]), q, np.where(q, s * (b - a), 0)].astype(np.int64)
def trades(f):
    R = {}
    for ip, p in enumerate(FX):
        v, wide, off = load(f, p); n = len(v); ok, day, ses = eligible(p, n, off); v = np.r_[v, np.full(20, -1)]; wide = np.r_[wide, np.zeros(20, bool)]; ok = np.r_[ok, np.zeros(20, bool)]; cuts = cutoffs(n, off)
        for h in LV:
            for nm, (t, s, X) in signals(v, ok, cuts, h).items():
                for L in FORM[nm][2]: R.setdefault((nm, L, h), []).append(take(v, wide, day, ses, off, ip, h, L, t, s, X))
    return {k: np.concatenate(x) for k, x in R.items()}
def win(q, side, late=False): return (1 - 2 * side) * q[:, 8 if late else 6] >= 2   # 買った向きに 0.1 pip(2)以上動いた時だけ勝ち
def cut(r, per): return r[(r[:, 2] >= per[0]) & (r[:, 2] < per[1])]
def st(q, L, side, late=False):
    """回数・勝ち・分岐(通貨の回数で重みづけ)・日ごとにまとめた z(50% に対して)"""
    q = q[q[:, 7] == 1] if late else q; w = win(q, side, late); n = len(q); d = np.bincount(q[:, 2], weights=w - .5, minlength=ND) if n else np.zeros(1); s2 = float((d * d).sum())
    return dict(n=n, w=int(w.sum()), be=float(np.where((q[:, 0] == 0) & (L == 1), 1 / 1.95, 1 / 1.9).mean()) if n else nan, z=float(d.sum() / s2 ** .5) if s2 else nan)
def gap(q, f, side):
    """本物 − にせ、その z(同じ日どうしで引く)、参考 = 別々に動くとした z"""
    if not len(q) or not len(f): return nan, nan, nan
    (p, a), (r, b) = ((w.mean(), np.bincount(x[:, 2], weights=w - w.mean(), minlength=ND) / len(x)) for x, w in ((x, win(x, side)) for x in (q, f))); d = float(p - r); s1, s2 = float(((a - b) ** 2).sum()), float((a * a).sum() + (b * b).sum()); return d, d / s1 ** .5 if s1 else nan, d / s2 ** .5 if s2 else nan
rt = lambda x: x['w'] / x['n'] if x['n'] else nan
ge = lambda x, k: x['n'] > 0 and rt(x) >= x['be'] + k
def judge(c):
    a, b, y, g, l1, l2 = c['見つける'], c['答え合わせ'], c['直近3年'], c['差 答え合わせ'], c['遅れ 見つける'], c['遅れ 答え合わせ']
    k = {'見 500回': a['n'] >= 500, '見 +3pt': ge(a, .03), '見 z4': a['z'] >= 4, '答 400回': b['n'] >= 400, '答 +3pt': ge(b, .03), '答 z3.5': b['z'] >= 3.5, '3年 +1pt': ge(y, .01), '差 +1.5pt': g[0] >= .015, '差 z2': g[1] >= 2, '遅れ見 +1pt': ge(l1, .01), '遅れ答 +1pt': ge(l2, .01)}
    return k, '合格(仮)' if all(k.values()) else '惜しい' if ge(a, .02) and ge(b, .02) and a['z'] >= 3 and b['z'] >= 3 and g[0] > 0 else '不合格'
def main(f, out):
    R = trades(f); C = {}; P_ = []; pr = P_.append; s1 = lambda x: '%.2f%%(%d/%d)' % (100 * rt(x), x['w'], x['n']); s2 = lambda x: s1(x) + ' 分岐 %.2f z %.2f' % (100 * x['be'], x['z'])
    for (nm, L, h), r in R.items():
        if h: continue
        fk = R[(nm, L, 500)]
        for side in (0, 1):
            c = {}
            for k, per in PER.items(): q, x = cut(r, per), cut(fk, per); c[k] = st(q, L, side); c['遅れ ' + k] = st(q, L, side, True); c['にせ ' + k] = st(x, L, side); c['にせ遅れ ' + k] = st(x, L, side, True); c['差 ' + k] = gap(q, x, side)
            c['合否'], c['判定'] = judge(c); C[(nm, L, side)] = c
    pr('== Q261 16 セル。勝率(勝ち/回数)。z = 日ごとにまとめ、50% に対して。差 = 本物 − にせ(z、かっこの中は別々に動くとした z)')
    for (nm, L, side), c in C.items():
        pr('%s %s %d分 → %s(落ちた条件: %s)' % (FORM[nm][0], FORM[nm][1][side], L, c['判定'], '・'.join(k for k, x in c['合否'].items() if not x) or 'なし'))
        for k in PER: g = c['差 ' + k]; pr('    %-5s 本物 %s | にせ %s | 差 %+.2fpt z %.2f(%.2f) | 1 分遅れ %s 分岐 %.2f(にせ %s)' % (k, s2(c[k]), s2(c['にせ ' + k]), 100 * g[0], g[1], g[2], s1(c['遅れ ' + k]), 100 * c['遅れ ' + k]['be'], s1(c['にせ遅れ ' + k])))
    pr(''); pr('合格(仮) %d、惜しい %d、不合格 %d' % tuple(sum(c['判定'] == j for c in C.values()) for j in ('合格(仮)', '惜しい', '不合格'))); LS = {}
    def split(title, h, parts, pers):
        pr('== 並べるだけ: ' + title)
        for (nm, L, hh), r in R.items():
            if hh != h: continue
            for side in (0, 1):
                o = []
                for lab, f_ in parts:
                    x = [st(cut(r[f_(r)], PER[k] if k else (I[0], I[3])), L, side) for k in pers]; LS['|'.join((title, nm, str(L), str(side), lab))] = [(a['n'], a['w']) for a in x]; o.append(lab + ' ' + ' → '.join('%.1f(%d)' % (100 * rt(a), a['n']) for a in x))
                pr('  %s %s %d分 | ' % (FORM[nm][0], FORM[nm][1][side], L) + ' | '.join(o))
    for h, (nm, a, b) in LV.items(): split('%s の区切りの %s と %s(見つける → 答え合わせ → 直近 3 年、勝率(回数))' % (nm, a, b), h, [(a, lambda r: r[:, 4] == 0), (b, lambda r: r[:, 4] == 1)], tuple(PER))
    split('通貨ごと(見つける → 答え合わせ)', 0, [(p, lambda r, i=i: r[:, 0] == i) for i, p in enumerate(FX)], ('見つける', '答え合わせ')); split('時間帯ごと(見つける → 答え合わせ、JST)', 0, [(s, lambda r, i=i: r[:, 3] == i) for i, s in enumerate(SES)], ('見つける', '答え合わせ'))
    yr = lambda y: ((D(y, 1, 1) - Z0).days, (D(y + 1, 1, 1) - Z0).days); split('年ごと', 0, [('%d' % y, lambda r, y=y: (r[:, 2] >= yr(y)[0]) & (r[:, 2] < yr(y)[1])) for y in range(2012, 2027)], (None,))
    t = '\n'.join(P_); print(t); os.makedirs(out, exist_ok=True); open(os.path.join(out, 'q261_out.txt'), 'w', encoding='utf-8').write(t + '\n'); json.dump(dict(cells={'%s|%d|%d' % k: c for k, c in C.items()}, lists=LS), open(os.path.join(out, 'q261_cells.json'), 'w', encoding='utf-8'), ensure_ascii=False); np.savez_compressed(os.path.join(out, 'q261_trades.npz'), **{'%s_%d_%d' % k: r for k, r in R.items()})
if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(*sys.argv[1:3])

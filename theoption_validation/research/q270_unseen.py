#!/usr/bin/env python3
"""Q269・Q270・Q271: Q268(値決めのまわりの 5 秒きざみの総当たり)で見えた 3 つの形を、まだ見ていない値で確かめる。登録文面(ideas.csv)どおり、計算は 1 回。
Q269 = 東京 9:55:00・ゴトー日でない営業日・直前 15 分の逆・15 秒 / Q270 = 日本の銀行の営業日に、仲値の前の 9:54:20〜40 に買う上 / Q271 = ロンドンの値決めの窓が始まる 15:57:15〜30 に、直前 15 分と同じ向き
使い方: python3 -I -B q270_unseen.py <ティックの窓の置き場(q264_fetch_ticks.py の出力)> <q239_build_table.py の npz> <gspc_daily.json> <to_live.py のある場所> <q224_london60_days.csv> [--deriv フォルダー,フォルダー…] [--seen] [--flip 種]
--deriv = Deriv の公開のティック(tick_fetch2.py の出力)の置き場。(ウ) の確かめ。--seen = 見終えた 2012〜2025 年も年ごとに並べる
値 = その時刻か直前の最後のティックの(買値 + 売値)の整数(Deriv は値 × 2)。30 秒より古ければ数えない。買った向きに 0.1 pip(2)以上動いた時だけ勝ち。時計を FXCM の表と比べられなかった日は数えない"""
import sys, os, glob, json, csv, bisect, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
A = sys.argv[1:]; FLIP = np.random.default_rng(int(A[A.index('--flip') + 1])) if '--flip' in A else None; DER = A[A.index('--deriv') + 1].split(',') if '--deriv' in A else []
sys.path.insert(0, A[3]); import to_live as L
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); JST, LDN = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'); Z = np.load(A[1]); T0 = int(Z['t0']); Y3 = ('USDJPY', 'EURJPY', 'GBPJPY'); OTHER = ('EURUSD', 'AUDUSD', 'AUDJPY', 'NZDJPY')
PAY = lambda p, n: {15: 2.05, 30: 2.00}[n] if p == 'USDJPY' else {15: 2.00, 30: 1.95}[n]; UNIT = lambda p: 1000 if p.endswith('JPY') else 100000
ME = {r['ldn'] for r in csv.DictReader(open(A[4], encoding='utf-8-sig'))}
V = {}
for p in Y3 + OTHER:
    o, c = Z[p + '_o'], Z[p + '_c']; has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; V[p] = v
def hist(p, y0, y1):
    T, Q = [], []
    for f in sorted(glob.glob(os.path.join(A[0], p + '_*.npz'))):
        if not y0 <= int(f[-10:-6]) <= y1: continue
        z = np.load(f); t = z['t']; q = z['b'].astype(np.int64) + z['a']; ok = np.ones(len(t), bool)
        for g, e in zip(z['days'], z['err']):
            if e > 1e8: s = int(g) * 86400000; ok &= ~((t >= s + 240 * 60000) & (t < s + 86400000 + 300 * 60000))
        T.append(t[ok]); Q.append(q[ok])
    if not T: return None
    t, q = np.concatenate(T), np.concatenate(Q); k = np.argsort(t, kind='stable'); return t[k], q[k]
def deriv(p):
    T, Q = [], []
    for f in DER:
        f = os.path.join(f, 'frx%s.jsonl' % p)
        if os.path.exists(f):
            for ln in open(f): o = json.loads(ln); T += [x * 1000 for x in o['times']]; Q += [int(round(2 * UNIT(p) * float(x))) for x in o['prices']]
    if not T: return None
    t, q = np.array(T, np.int64), np.array(Q, np.int64); k = np.argsort(t, kind='stable'); return t[k], q[k]
def at(tq, x): i = int(np.searchsorted(tq[0], x, 'right')) - 1; return int(tq[1][i]) if i >= 0 and x - tq[0][i] <= 30000 else None
j = json.load(open(A[2]))['chart']['result'][0]; spx = {dt.datetime.fromtimestamp(t, U).date(): c for t, c in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if c}; sd = sorted(spx)
def spx_up(d): i = bisect.bisect_left(sd, d); return i >= 2 and (d - sd[i - 1]).days <= 10 and spx[sd[i - 1]] > spx[sd[i - 2]]
def days(w, y0, y1):
    """(日付, 分の頭の UTC 秒)。東京 = 9:55、ロンドン = 16:00"""
    r = []; d = D(y0, 1, 1); e = min(D(y1, 12, 31), D(2026, 11, 30))
    while d <= e:
        u = (dt.datetime(d.year, d.month, d.day, 9, 55, tzinfo=JST) if w == '東京' else dt.datetime(d.year, d.month, d.day, 16, 0, tzinfo=LDN)).astimezone(U); k = u.astimezone(JST).date()
        if d.weekday() < 5 and (k.month, k.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)) and (w != '東京' or L.is_bizday(d)): r.append((d, int(u.timestamp())))
        d += DAY
    return r
def pre(p, s):
    """買う時刻の分の頭までの 15 分の向き(FXCM の表)"""
    m = s // 60 - T0; a, b = int(V[p][m - 15]), int(V[p][m]); return None if a < 0 or b < 0 or abs(b - a) < 2 else (1 if b > a else -1), abs(b - a) if a >= 0 and b >= 0 else 0
SG = {}
def rows(src, ps, w, offs, n, side, y0, y1, keep=lambda d: True):
    """(日, 通貨, 買う時刻, 勝ち, 勝ち − 分岐)。side = 1 上 / -1 下 / 's' 同じ / 'o' 逆"""
    R = []
    for d, b in days(w, y0, y1):
        if not keep(d): continue
        for p in ps:
            if src.get(p) is None: continue
            for k in offs:
                s = b + k; g = side
                if side in ('s', 'o'):
                    g = pre(p, s)[0]
                    if g is None: continue
                    g = g if side == 's' else -g
                e, f = at(src[p], s * 1000), at(src[p], (s + n) * 1000)
                if e is None or f is None: continue
                x = (f - e) * g
                if FLIP is not None: x *= SG.setdefault((d, w), FLIP.choice((-1, 1)))
                R.append((d, p, k, int(x >= 2), int(x >= 2) - 1 / PAY(p, n)))
    return R
def st(R):
    g = collections.defaultdict(list); [g[r[0]].append(r[4]) for r in R]; v = np.array([np.mean(x) for x in g.values()]); return (sum(r[3] for r in R), len(R), len(v), 100 * v.mean(), v.mean() / (v.std(ddof=1) / len(v) ** .5) if len(v) > 2 else float('nan')) if len(v) else (0, 0, 0, float('nan'), float('nan'))
tx = lambda a: '%d/%d = %.1f%%(%d 日、%+.1fpt、z %.2f)' % (a[0], a[1], 100 * a[0] / max(a[1], 1), a[2], a[3], a[4]); m100 = lambda R: 100 * np.mean([r[4] for r in R]) if R else float('nan')
def half(R): return [st([r for r in R if r[0].month <= 6]), st([r for r in R if r[0].month >= 7])]
def show(nm, R):
    if not R: print(nm, '値なし'); return
    print(nm, tx(st(R)), '| 買う時刻 ' + ' '.join('%+d秒 %.1f%%(%+.1f)' % (k, 100 * np.mean([r[3] for r in R if r[2] == k]), m100([r for r in R if r[2] == k])) for k in sorted({r[2] for r in R})), '| 通貨 ' + ' '.join('%s %d/%d(%+.1f)' % (p, sum(r[3] for r in R if r[1] == p), sum(r[1] == p for r in R), m100([r for r in R if r[1] == p])) for p in dict.fromkeys(r[1] for r in R)))
H = {p: hist(p, 2026, 2026) for p in Y3}; O = {p: hist(p, 2021, 2025) for p in OTHER}; W = {p: deriv(p) for p in Y3}
print('2026 年の月の数:', {p: len(glob.glob(os.path.join(A[0], p + '_2026*.npz'))) for p in Y3}, '| ほかの通貨の月の数:', {p: len([f for f in glob.glob(os.path.join(A[0], p + '_*.npz')) if 2021 <= int(f[-10:-6]) <= 2025]) for p in OTHER}, '| Deriv のある通貨:', [p for p in Y3 if W[p]])
def same(w, offs, n):
    """HistData と Deriv の勝ち負け(上)の一致"""
    a = {(r[0], r[1], r[2]): r[3] for r in rows(H, Y3, w, offs, n, 1, 2026, 2026)}; b = {(r[0], r[1], r[2]): r[3] for r in rows(W, Y3, w, offs, n, 1, 2026, 2026)}; k = [x for x in a if x in b]; return 100 * np.mean([a[x] == b[x] for x in k]) if k else float('nan'), len(k)
other = lambda d: not L.is_gotobi(d)
print('\n===== Q269 東京 9:55:00・ゴトー日でない営業日・直前 15 分の逆・15 秒・2026 年')
R = rows(H, Y3, '東京', (0,), 15, 'o', 2026, 2026, other); show('  全部', R); dn = [r for r in R if pre(r[1], int(dt.datetime(r[0].year, r[0].month, r[0].day, 0, 55, tzinfo=U).timestamp()))[0] == -1]; up = [r for r in R if r not in dn]; show('  下げた後の上(新しい半分)', dn); show('  上げた後の下(知っている形)', up); a, h = st(R), half(R); c = [m100([r for r in R if r[1] == p]) for p in Y3]
q = (a[3] >= 3, a[4] >= 2, all(x[3] >= 0 for x in h), all(x >= 0 for x in c), m100(dn) >= 1); print('  1〜6 月 %s / 7〜11 月 %s\n  (a) %s (b) %s (c) %s (d) %s (e) %s → %s' % (tx(h[0]), tx(h[1]), *q, '合格(仮)' if all(q) else '知っている下と同じもの' if all(q[:4]) else '不合格'))
for k, n in ((-10, 15), (-5, 15), (5, 15), (0, 30), (-10, 30)): show('  並べるだけ %+d 秒・%d 秒' % (k, n), rows(H, Y3, '東京', (k,), n, 'o', 2026, 2026, other))
show('  並べるだけ ゴトー日', rows(H, Y3, '東京', (0,), 15, 'o', 2026, 2026, L.is_gotobi)); show('  並べるだけ 向きを決めずに下', rows(H, Y3, '東京', (0,), 15, -1, 2026, 2026, other)); show('  並べるだけ Deriv の値', rows(W, Y3, '東京', (0,), 15, 'o', 2026, 2026, other))
def judge(nm, w, offs, n, side, dline, eline, fps, fy, fline, fz):
    R = rows(H, Y3, w, offs, n, side, 2026, 2026); a, h = st(R), half(R); show('\n%s 2026 年' % nm, R); E = rows(W, Y3, w, offs, n, side, 2026, 2026); F = rows(O, fps, w, offs, n, side, *fy); e, f = st(E), st(F); ck = [m100([r for r in R if r[2] == k]) for k in offs]; cp = [m100([r for r in R if r[1] == p]) for p in Y3]
    q = (a[3] >= 3, a[4] >= 3, all(x >= 0 for x in ck + cp), all(x[3] >= dline for x in h), e[3] >= eline if E else None, (f[3] >= fline and f[4] >= fz) if F else None)
    print('  1〜6 月 %s / 7〜11 月 %s' % (tx(h[0]), tx(h[1]))); show('  (ウ) Deriv の値', E); print('      HistData との勝ち負けの一致(上) %.1f%%(%d)' % same(w, offs, n)); show('  (イ) ほかの通貨 %d〜%d' % fy, F); print('  (a) %s (b) %s (c) %s (d) %s (e) %s (f) %s → %s' % (*q, 'まだ(値がそろっていない)' if None in q and all(x is not False for x in q) else '合格(仮)' if all(q) else '惜しい' if a[3] >= 2 and a[4] >= 2 else '不合格'))
    print('  月ごと(pt): ' + ' '.join('%d月 %+.1f' % (m, st([r for r in R if r[0].month == m])[3]) for m in range(1, 12) if any(r[0].month == m for r in R)) + ' | (イ) 年ごと: ' + ' '.join('%d %+.1f(%d)' % (y, st([r for r in F if r[0].year == y])[3], sum(r[0].year == y for r in F)) for y in sorted({r[0].year for r in F}))); return R
print('\n===== Q270 仲値の前の上'); QA = judge('(A) 9:54:30・35・40 に買う 15 秒の上', '東京', (-30, -25, -20), 15, 1, 1, 3, ('AUDJPY', 'NZDJPY'), (2023, 2025), 0, -99); QB = judge('(B) 9:54:20・25・30 に買う 30 秒の上', '東京', (-40, -35, -30), 30, 1, 1, 3, ('AUDJPY', 'NZDJPY'), (2023, 2025), 0, -99)
print('  並べるだけ')
for nm, f in (('ゴトー日', L.is_gotobi), ('ほかの営業日', other)): show('  (A) ' + nm, [r for r in QA if f(r[0])]); show('  9:53:50〜9:54:00 に買う 15 秒の下 ' + nm, rows(H, Y3, '東京', (-70, -65, -60), 15, -1, 2026, 2026, f)); show('  9:54:50〜9:55:00 に買う 15 秒の下 ' + nm, rows(H, Y3, '東京', (-10, -5, 0), 15, -1, 2026, 2026, f))
for nm, g in (('前の米国株高', True), ('それ以外', False)): show('  (A) ' + nm, [r for r in QA if spx_up(r[0]) == g])
show('  (A) EURUSD・AUDUSD の下(ドル高) 2023〜2025', rows(O, ('EURUSD', 'AUDUSD'), '東京', (-30, -25, -20), 15, -1, 2023, 2025)); show('  (A) AUDJPY・NZDJPY 2021・2022', rows(O, ('AUDJPY', 'NZDJPY'), '東京', (-30, -25, -20), 15, 1, 2021, 2022))
for nm, s in (('上', 1), ('下', -1)): print('  2026 年・3 通貨・15 秒・%s: ' % nm + ' '.join('%+d:%.0f' % (k, 100 * np.mean([r[3] for r in rows(H, Y3, '東京', (k,), 15, s, 2026, 2026)])) for k in range(-70, 11, 5)))
print('\n===== Q271 ロンドンの窓の始まり'); RA = judge('(A) 15:57:20・25・30 に買う 15 秒・同じ向き', 'ロンドン', (-160, -155, -150), 15, 's', 0, 2, OTHER, (2021, 2025), 2, 2.5); RB = judge('(B) 15:57:15・20・25 に買う 30 秒・同じ向き', 'ロンドン', (-165, -160, -155), 30, 's', 0, 2, OTHER, (2021, 2025), 2, 2.5)
print('  並べるだけ'); show('  (A) 月末', [r for r in RA if r[0].isoformat() in ME]); md = {p: np.median([pre(p, b - 180)[1] for _, b in days('ロンドン', 2026, 2026)]) for p in Y3}; S0 = {d: b for d, b in days('ロンドン', 2026, 2026)}
for nm, big in (('直前の動きが大きい半分', True), ('小さい半分', False)): show('  (A) ' + nm, [r for r in RA if (pre(r[1], S0[r[0]] - 180)[1] >= md[r[1]]) == big])
for nm, s in (('同じ', 's'), ('逆', 'o')): print('  2026 年・3 通貨・15 秒・%s: ' % nm + ' '.join('%s:%.0f' % ('57:%02d' % (k + 180) if k >= -180 and k < -120 else '%02d:%02d' % (56 if k < -180 else 58, (k + 240) % 60), 100 * np.mean([r[3] for r in rows(H, Y3, 'ロンドン', (k,), 15, s, 2026, 2026)])) for k in range(-210, -89, 5)))
if '--seen' in A:
    H0 = {p: hist(p, 2012, 2025) for p in Y3}; print('\n===== 見終えた値(2012〜2025)')
    for nm, w, offs, n, s in (('Q270 (A)', '東京', (-30, -25, -20), 15, 1), ('Q270 (B)', '東京', (-40, -35, -30), 30, 1), ('Q271 (A)', 'ロンドン', (-160, -155, -150), 15, 's'), ('Q271 (B)', 'ロンドン', (-165, -160, -155), 30, 's'), ('窓の始まりが 15:59:30 だった時の同じ形(15 秒)', 'ロンドン', (-40, -35, -30), 15, 's')):
        R = rows(H0, Y3, w, offs, n, s, 2012, 2025); print('  %s 年ごと(pt): ' % nm + ' '.join('%d %+.1f' % (y, st([r for r in R if r[0].year == y])[3]) for y in sorted({r[0].year for r in R})) + ' | USDJPY だけ: ' + ' '.join('%d %+.1f' % (y, st([r for r in R if r[0].year == y and r[1] == 'USDJPY'])[3]) for y in sorted({r[0].year for r in R})))

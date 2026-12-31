#!/usr/bin/env python3
"""Q295: 金(XAUUSD)の翌朝 6:00 判定の商品(1.95)を、2016 年からの値だけで機械的に選び(1 段目)、まだ一度も開けていない 2009〜2015 年で 1 回だけ確かめる(2 段目)。登録文 = ideas.csv の Q295。発注・設定には触らない。
値 = HistData の売値と買値の真ん中(1 分ごとの最後の気配、0.01 ドルに丸める)。取り方は q295_fetch_gold.py。リポジトリには入れない。買値だけで数えると、夏の朝 6:00 の前に値幅が開く分だけ「下」が当たって見える(翌 5:00 の上が、買値 44.7%・真ん中 49.4%・売値 54.1%)。
使い方: python3 -I -B q295_gold.py <q295_fetch_gold.py の出力の置き場> <2012 年からの表 fd7.npz> <2003〜2011 年の表 ha.npz> <French の zip> --null 種の始め 回数 … 結果の向きを日ごとにでたらめに替えて、わけの無い値で何個通るか
        同 --shift 種の始め 回数 … 結果はそのまま、条件だけを 30〜400 日ずらして何個通るか(金が上がり続けた分だけで通る数)
        同 --pick 一覧.csv … 1 段目。2015 年までの値は読まない      同 --check 一覧.csv … 2 段目"""
import sys, os, csv, json, bisect, zipfile, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
sys.dont_write_bytecode = True
HERE = os.environ.get('Q295_CAL') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'calendars')
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); NY, LD = ZoneInfo('America/New_York'), ZoneInfo('Europe/London'); EP = D(1970, 1, 1).toordinal()
N0, N1, CUT, Y3, O0, O1, OM = D(2016, 1, 4), D(2026, 11, 13), D(2021, 1, 1), D(2023, 11, 14), D(2009, 3, 16), D(2015, 12, 30), D(2012, 1, 1)
BE = 1 / 1.95; ENT = range(9 * 60, 29 * 60 + 1, 60)                                                            # 日本時間 9:00〜翌 5:00 の毎正時
COND = ('1h', '4h', '24h', '株', 'ドル')
def weekdays(a, b):
    r = []
    while a <= b:
        if a.weekday() < 5 and (a.month, a.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)): r.append(a)
        a += DAY
    return r
def gold(src, y0, y1):
    """1 分ごとの最後の気配の真ん中(0.01 ドル = 1 の整数、無ければ −1)。y0〜y1 年のファイルだけを開く。2009-03-16〜05-22 は配布元のファイルの売値と買値の列が逆だが、真ん中は同じなので使う(初めの版は落としていた。追補442)"""
    T0 = (D(y0, 1, 1).toordinal() - EP) * 1440; n = (D(y1 + 1, 1, 2).toordinal() - EP) * 1440 - T0; c = np.full(n, -1, np.int64); dup = files = 0
    for f in sorted(os.listdir(src)):
        if len(f) != 10 or not f.endswith('.npz') or not y0 <= int(f[:4]) <= y1: continue
        z = np.load(os.path.join(src, f)); k = np.flatnonzero((z['b'] > 0) & (z['a'] > 0)); i = int(z['t0']) - T0 + k; g = (i >= 0) & (i < n); i, k = i[g], k[g]; dup += int((c[i] >= 0).sum()); c[i] = np.rint((z['b'][k].astype(np.int64) + z['a'][k]) / 20.).astype(np.int64); files += 1
    print('金のファイル %d、値のある分 %d、重なり %d(%d〜%d 年)' % (files, (c >= 0).sum(), dup, y0, y1)); return c, T0
def before(c, T0):
    """その分の始まりより前の、10 分以内の最後の気配(買う時も判定も同じ読み方)"""
    n = len(c); i = np.arange(n); last = np.maximum.accumulate(np.where(c >= 0, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; bf = np.where(i - prev <= 10, c[np.maximum(prev, 0)], -1)
    def f(t): j = t - T0; g = (j >= 0) & (j < n); return np.where(g, bf[np.clip(j, 0, n - 1)], -1)
    return f
def reader(o, c, T0):
    """その分の始値、無ければ直前 10 分以内の最後の終値(ユーロドル用)"""
    n = len(o); i = np.arange(n); ok = o >= 0; last = np.maximum.accumulate(np.where(ok, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; at = np.where(ok, o, np.where(i - prev <= 10, c[np.maximum(prev, 0)], -1))
    def f(t): j = t - T0; g = (j >= 0) & (j < n); return np.where(g, at[np.clip(j, 0, n - 1)], -1)
    return f
def euro(fd7, old, y0):
    """ユーロドルの、ある分の値(0.1 pip が 1 以上の動き)。2012 年からは真ん中の値、2011 年までは買値"""
    R = []
    for f, k in ((fd7, 1.), (old, 2.)):
        if f == old and y0 >= 2012: continue
        Z = np.load(f); o, c, t0 = Z['EURUSD_o'].astype(np.int64), Z['EURUSD_c'].astype(np.int64), int(Z['t0']); R.append((reader(o, c, t0), k))
    def g(t):
        r = np.full(t.shape, -1.)
        for a, k in R: v = a(t); r = np.where((r < 0) & (v > 0), v * k / 2 / 100000, r)
        return r
    return g
def stocks(french):
    """その日の日本の朝 6:00 までに引けた、直前の米国の取引日の向き(+1/−1)"""
    j = json.load(open(os.path.join(HERE, 'gspc_daily.json')))['chart']['result'][0]; c = [(dt.datetime.fromtimestamp(t, U).date(), x) for t, x in zip(j['timestamp'], j['indicators']['quote'][0]['close']) if x]; s = {b[0]: (b[1] > a[1]) - (b[1] < a[1]) for a, b in zip(c, c[1:])}
    z = zipfile.ZipFile(french)
    for l in z.read(z.namelist()[0]).decode('latin-1').splitlines():
        q = [x.strip() for x in l.split(',')]
        if len(q) >= 5 and len(q[0]) == 8 and q[0].isdigit() and '20081201' < q[0] < '20100105': r = float(q[1]) + float(q[4]); s[D(int(q[0][:4]), int(q[0][4:6]), int(q[0][6:]))] = (r > 0) - (r < 0)
    k = sorted(s)
    def f(d): i = bisect.bisect_left(k, d); return s[k[i - 1]] if i and (d - k[i - 1]).days <= 5 else 0        # d = 日本の日付。前の日までの米国の日付
    return f
def sg(x, y, step): return np.where((x < 0) | (y < 0), 0, np.where(y - x >= step, 1, np.where(x - y >= step, -1, 0)))
def build(days, src, fd7, old, french, y0, y1):
    """時刻ごとの (結果の向き、数えられるか、条件ごとの向き)"""
    c, T0 = gold(src, y0, y1); at = before(c, T0); eu = euro(fd7, old, y0); base = np.array([(d.toordinal() - EP) * 1440 - 540 for d in days]); st = stocks(french); st = np.array([st(d) for d in days]); end = at(base + 1800); fri = np.array([d.weekday() == 4 for d in days]) * 1; gap = np.r_[99, np.diff([d.toordinal() for d in days])]; T = {}
    for m in ENT:
        t = base + m; e = at(t); r = sg(e, end, 1); ok = (e > 0) & (end > 0); q = np.r_[-1, e[:-1]]; S = {'1h': sg(at(t - 60), e, 1), '4h': sg(at(t - 240), e, 1), '24h': np.where(gap <= 3, sg(q, e, 1), 0), '株': st, 'ドル': -sg(eu(t - 240), eu(t), .0000099), '金曜': fri}; T[m] = (r, ok, S)
    return T
def closed(m, side, cond, state): return cond == '4h' and side == -state and m >= 18 * 60                        # 追補194(Q079)で不合格にした「直前 4 時間の逆」。数えない
def stats(w, b=BE): n = len(w); q = w.mean() if n else float('nan'); s = (q * (1 - q) / n) ** .5 if n else 0; return n, 100 * q, 100 * (q - b), (q - b) / s if s else float('nan')
def scan(T, days, flip=None, shift=None):
    d = np.array([x.toordinal() for x in days]); a, c = d < CUT.toordinal(), d >= Y3.toordinal(); out = []; cells = 0
    for m in ENT:
        r, ok, S = T[m]; r = r if flip is None else r * flip
        for cond in COND:
            s = S[cond] if shift is None else np.roll(S[cond], shift)
            for state in (1, -1):
                k = ok & (s == state); n = int(k.sum())
                for side in (1, -1):
                    if closed(m, side, cond, state): continue
                    cells += 1
                    if n < 500: continue
                    w = (r == side) & k; q = w.sum() / n; z = (q - BE) / (q * (1 - q) / n) ** .5; h = [(w & x).sum() / max((k & x).sum(), 1) for x in (a, ~a, c)]
                    if q >= BE + .025 and z >= 1.8 and min(h) >= BE: out.append((m, side, cond, state, n, 100 * q, 100 * (q - BE), z, 100 * h[0], 100 * h[1], 100 * h[2], 100 * ((r == side) & ok).sum() / ok.sum()))
    return out, cells
def thin(C):
    """z の大きい順に取り、同じ向きで時刻が 2 時間以内のものは 1 つにまとめる。6 個まで"""
    r = []
    for x in sorted(C, key=lambda x: -x[7]):
        if all(not (y[1] == x[1] and abs(y[0] - x[0]) <= 120) for y in r): r.append(x)
    return r[:6], len(r)
hm = lambda m: '%d:%02d' % (m // 60 % 24, m % 60) + ('(翌)' if m >= 1440 else ''); SD = {1: '上', -1: '下'}; CN = {1: '上げ', -1: '下げ'}; CW = {'金曜': '', '1h': '直前 1 時間に金が', '4h': '直前 4 時間に金が', '24h': '前の日の同じ時刻から金が', '株': '前の晩に米国株が', 'ドル': '直前 4 時間にドルが(対ユーロ)'}
name = lambda m, side, cond, state: '金 %s の%s・%s' % (hm(m), SD[side], '金曜だけ(追補36 で見張っている形)' if cond == '金曜' else CW[cond] + CN[state])
def row(T, days, m, side, cond, state):
    d = np.array([x.toordinal() for x in days]); r, ok, S = T[m]; k = ok & (S[cond] == state); w = (r == side) & k; q = w.sum() / k.sum(); h = [100 * (w & x).sum() / max((k & x).sum(), 1) for x in (d < CUT.toordinal(), d >= CUT.toordinal(), d >= Y3.toordinal())]; return (m, side, cond, state, int(k.sum()), 100 * q, 100 * (q - BE), (q - BE) / (q * (1 - q) / k.sum()) ** .5, *h, 100 * ((r == side) & ok).sum() / ok.sum())
if __name__ == '__main__':
    src, fd7, old, french, mode = sys.argv[1:6]
    if mode != '--check':
        days = weekdays(N0, N1); T = build(days, src, fd7, old, french, 2016, 2026)
        if mode in ('--null', '--shift'):
            a, k = int(sys.argv[6]), int(sys.argv[7]); R = []
            for s in range(a, a + k): g = np.random.default_rng(s); C, n = scan(T, days, g.choice((-1, 1), len(days))) if mode == '--null' else scan(T, days, None, int(g.integers(30, 401))); R.append((len(C), len(thin(C)[0])))
            R = np.array(R); print('%s: セル %d、%d 回: 通ったセルの平均 %.2f(最大 %d)、1 つも通らない回 %d、まとめた後の平均 %.2f(最大 %d)' % (mode, n, len(R), R[:, 0].mean(), R[:, 0].max(), (R[:, 0] == 0).sum(), R[:, 1].mean(), R[:, 1].max())); sys.exit()
        f = sys.argv[6]; assert mode == '--pick' and not os.path.exists(f), '一覧がもうある'; C, n = scan(T, days); P, nt = thin(C); F = row(T, days, 600, 1, '金曜', 1); print('日 %d、セル %d、通ったセル %d、まとめた後 %d、残す %d' % (len(days), n, len(C), nt, len(P)))
        for x in sorted(C, key=lambda x: -x[7]): print('  %s %s: %d 本 %.1f%%(余り %+.1fpt、z %.2f)〜2020 %.1f / 2021〜 %.1f / 直近 3 年 %.1f | 条件なしの同じ時刻 %.1f%%' % ('*' if x in P else ' ', name(*x[:4]), *x[4:12]))
        with open(f, 'w', newline='', encoding='utf-8') as h: w = csv.writer(h); w.writerow('minute side cond state n rate margin z y1620 y2126 y3 base name'.split()); [w.writerow([*x[:5], *('%.3f' % v for v in x[5:]), name(*x[:4])]) for x in [F] + P]
        print('  決まっている形 %s: %d 本 %.1f%%(余り %+.1fpt、z %.2f)〜2020 %.1f / 2021〜 %.1f / 直近 3 年 %.1f' % (name(*F[:4]), *F[4:11])); print('一覧を書いた:', f)
    else:
        days = weekdays(O0, O1); T = build(days, src, fd7, old, french, 2009, 2015); yr = np.array([x.year for x in days]); d = np.array([x.toordinal() for x in days]); print('日 %d。形 | 2016〜2026(選んだ値) | 2009〜2015 | 2009〜2011 / 2012〜2015 | 条件なし | 判定' % len(days))
        for x in csv.DictReader(open(sys.argv[6], encoding='utf-8')):
            m, side, cond, state = int(x['minute']), int(x['side']), x['cond'], int(x['state']); r, ok, S = T[m]; k = ok & (S[cond] == state); w = (r[k] == side).astype(float); n, q, g, z = stats(w); e = d[k] < OM.toordinal(); h = stats(w[e]), stats(w[~e]); y = yr[k]
            line = g >= 1.5 and min(h[0][2], h[1][2]) >= 0; j = '合格(仮)' if line and z >= 2 else '惜しい' if line and z >= 1.3 else '不合格'
            print('  %s | %s 本 %.1f%%(z %.2f) | %d 本 %.1f%%(余り %+.1fpt、z %.2f、動きなし %d)年 %s | %.1f%%(%d)/ %.1f%%(%d) | %.1f%% | %s' % (x['name'], x['n'], float(x['rate']), float(x['z']), n, q, g, z, int((r[k] == 0).sum()), ' '.join('%02d:%.0f' % (a % 100, 100 * w[y == a].mean()) for a in range(2009, 2016) if (y == a).any()), h[0][1], h[0][0], h[1][1], h[1][0], 100 * ((r == side) & ok).sum() / ok.sum(), j))

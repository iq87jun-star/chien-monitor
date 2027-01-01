#!/usr/bin/env python3
"""Q303: 2027-01-04 からの値だけで見張る記録(紙の上だけ。発注はしない)。Q301・Q302 で残った 3 つの動きと、その途中で見えた 1 つの、固定した形の勝ち負けを並べる。登録文面(ideas.csv の Q303)どおり。
  H  ドルカナダの下。NY 11:55 → 12:00、平日ぜんぶ、条件なし(H10 = 11:50 から。添えるだけ)
  G  ユーロドルの上。ロンドン 12:59 → 13:04、12:59 の値が 12:55 か 12:45 の値より 0.1 pip 以上安い日だけ(G0 = 13:00 → 13:05、13:00 の値で同じ条件。Q302 で通った 2 つのセルを合わせた形。添えるだけ)
  A  ユーロドルの下。ロンドン 12:50 → 13:00、金曜だけ、条件なし
  J  ユーロドルの下。ロンドン 13:05 → 13:10、平日ぜんぶ、条件なし
値の決まりは総当たり(q241_fd_scan.py)と同じ: その分の足の始値の中値、足が無ければ直前 10 分以内の最後の終値。0.1 pip 以上動いた時だけ勝ち。買う分か判定の分の値幅が、ふだん(MED)の 3 倍を超える回は除く。日本の日付が 12/24・12/25・12/31・1/1 の回は除く。FXCM に 1 本も無い日は Deriv の 1 分足で埋める。
使い方: python3 -I -B q303_forward.py <FXCM の置き場,…> <Deriv の足の置き場,…(無ければ -)> [--from 2027-01-04] [--to 2028-06-30] [--fridays data/q303_fridays.csv]
FXCM の置き場には、EURUSD と USDCAD の 2026 年の後半からの週のファイルを入れておく(H の見張りは、始まりの前の 60 営業日も使う)。週次の突合(weekly_tracking.py)が最後に呼ぶ"""
import sys, os, csv, math, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True; sys.path.insert(0, '/home/user/chien-monitor/theoption_validation/research'); os.environ['T1_YEAR'] = '2029'; ARGV = sys.argv[:]; sys.argv = sys.argv[:1]
import numpy as np, q239_build_table as B
sys.argv = ARGV; LDN, NY, JST, U = ZoneInfo('Europe/London'), ZoneInfo('America/New_York'), ZoneInfo('Asia/Tokyo'), dt.timezone.utc
MED = {'EURUSD': 2.0, 'USDCAD': 4.0}      # 2012〜2026 年の毎正時の値幅の真ん中(1 pip = 10)。総当たりと同じ値に固定する
BE = 1 / 1.90
class Px:
    def __init__(s, p, F, DV):
        _, o, c, w, src, *_ = B.one((p, F, DV)); has = src > 0; n = len(o); i = np.arange(n); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; s.v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); s.v[m] = c[prev[m]]; s.wide = w > 3 * MED[p]; s.src = src; s.end = int(last[-1])
def at(d, z, h, m): return int(dt.datetime(d.year, d.month, d.day, h, m, tzinfo=z).timestamp()) // 60 - B.T0
def play(X, d, z, a, b, up, ref=None):
    """(1 勝ち・0 負け) か None(数えない)。a・b = 買いと判定の (時, 分)、ref = 条件の時刻(どれかより 0.1 pip 以上安ければ買う)"""
    t, u = at(d, z, *a), at(d, z, *b); j = dt.datetime.fromtimestamp((t + B.T0) * 60, JST)
    if (j.month, j.day) in ((12, 24), (12, 25), (12, 31), (1, 1)) or X.v[t] < 0 or X.v[u] < 0 or X.wide[t] or X.wide[u]: return None
    if ref and not any(X.v[r] >= 0 and X.v[t] - X.v[r] <= -2 for r in (at(d, z, *q) for q in ref)): return None
    k = int(X.v[u] - X.v[t]); return int(k >= 2 if up else k <= -2)
FORM = {'H': ('USDCAD', NY, (11, 55), (12, 0), False, None, None), 'H10': ('USDCAD', NY, (11, 50), (12, 0), False, None, None), 'G': ('EURUSD', LDN, (12, 59), (13, 4), True, ((12, 55), (12, 45)), None), 'G0': ('EURUSD', LDN, (13, 0), (13, 5), True, ((12, 55), (12, 45)), None), 'A': ('EURUSD', LDN, (12, 50), (13, 0), False, None, 4), 'J': ('EURUSD', LDN, (13, 5), (13, 10), False, None, None)}
def rows(PX, f, d0, d1):
    p, z, a, b, up, ref, wd = FORM[f]; o = []; d = d0
    while d <= d1:
        if d.weekday() < 5 and (wd is None or d.weekday() == wd):
            r = play(PX[p], d, z, a, b, up, ref)
            if r is not None: o.append((d, r))
        d += dt.timedelta(1)
    return o
pc = lambda r: '%.1f%%(%d 勝 / %d 回)' % (100 * sum(x for _, x in r) / len(r), sum(x for _, x in r), len(r)) if r else '0 回'
def report(PX, d0, d1, old):
    O = []; pr = O.append; R = {f: rows(PX, f, d0, d1) for f in FORM}; pr('期間 %s〜%s(現地の日付)、分岐 %.2f%%' % (d0, d1, 100 * BE))
    for f, nm in (('H', 'ドルカナダの下 NY 11:55→12:00'), ('H10', '  同 11:50 から(添えるだけ)'), ('G', 'ユーロドルの上 ロンドン 12:59→13:04、安い日だけ'), ('G0', '  同 13:00→13:05(添えるだけ)'), ('A', 'ユーロドルの下 ロンドン 12:50→13:00、金曜'), ('J', 'ユーロドルの下 ロンドン 13:05→13:10')): pr('%s | %s | 全部 %s | 直近 60 回 %s' % (f, nm, pc(R[f]), pc(R[f][-60:])))
    first = lambda r, n: sum(x for _, x in r[:n]) if len(r) >= n else None
    X = PX['USDCAD']; mv = []; d = d0 - dt.timedelta(130)
    while d <= d1:
        if d.weekday() < 5:
            a, b = at(d, NY, 11, 57), at(d, NY, 11, 58)
            if X.v[a] >= 0 and X.v[b] >= 0 and not X.wide[a] and not X.wide[b]: mv.append((d, (X.v[b] - X.v[a]) / 20))
        d += dt.timedelta(1)
    roll = [(mv[k][0], float(np.mean([x for _, x in mv[k - 59:k + 1]]))) for k in range(59, len(mv))]; h100 = R['H'][99][0] if len(R['H']) >= 100 else None; mh = next((x for q, x in reversed(roll) if h100 and q <= h100), None); cut = next((q for q, x in roll if q >= d0 and x > -.15), None)   # mh = 100 回目の日までの 60 営業日、cut = 始まりの後に初めて 0.15 pip を割った日
    m = np.array([x for _, x in mv[-60:]]); m60 = float(m.mean()) if len(m) == 60 else None; pr('H の見張り: NY 11:57→11:58 の動き、直近 60 営業日の平均 ' + ('%+.2f pip(z %.1f)' % (m60, m60 / (m.std() / 60 ** .5)) if m60 is not None else '(60 日に足りない)'))
    E = PX['EURUSD']; best = {}
    for t in range(775, 784):
        r = []; d = d0
        while d <= d1:
            w = play(E, d, LDN, divmod(t, 60), divmod(t + 5, 60), True) if d.weekday() < 5 else None
            if w is not None: r.append((d, w))
            d += dt.timedelta(1)
        best[t] = r[-120:]
    pr('G の見張り: 買う分ごと(毎日、5 分の上、直近 120 回まで) ' + ' '.join('%d:%02d %.0f' % (*divmod(t, 60), 100 * sum(x for _, x in r) / len(r)) for t, r in best.items() if r)); hi = {t: sum(x for _, x in r) / len(r) for t, r in best.items() if r}; top = [t for t in hi if hi[t] == max(hi.values())]; pr('  一番良い分 ' + '・'.join('%d:%02d' % divmod(t, 60) for t in top) + (' = 時刻が動いた' if top and not any(778 <= t <= 780 for t in top) else ''))
    fr = ([(dt.date.fromisoformat(a), int(b)) for a, b in old] + R['A'])[-100:]; pr('A の見張り: 直近 100 回の金曜(2026 年までの分を含む) ' + pc(fr))
    h1, h2, g1, g2, j1, a1 = first(R['H'], 100), first(R['H'], 250), first(R['G'], 100), first(R['G'], 250), first(R['J'], 250), sum(x for _, x in fr); say = lambda v, ok: ('確かめられず' if d1 >= dt.date(2028, 6, 30) else 'まだ') if v is None else 'はい' if ok else 'いいえ'; pr('== 登録の線')
    pr('H 相談に出す | 100 回で 53 勝以上: %s | その時(100 回目の日)の 60 日の動きが −0.30 pip 以下: %s || やめる | 60 日の動きが −0.15 pip より小さくなった: %s | 100 回で 49 勝以下: %s | 250 回で 124 勝以下: %s' % (say(h1, h1 is not None and h1 >= 53), say(mh, mh is not None and mh <= -.30) + ('(%s %+.2f)' % (h100, mh) if mh is not None else ''), 'はい(%s)' % cut if cut else 'いいえ', say(h1, h1 is not None and h1 <= 49), say(h2, h2 is not None and h2 <= 124)))
    pr('G 相談に出す | 250 回で 139 勝以上: %s || やめる | 100 回で 49 勝以下: %s' % (say(g2, g2 is not None and g2 >= 139), say(g1, g1 is not None and g1 <= 49)))
    pr('A 相談に出す(お試しで商品と倍率が確かめられた後だけ) | 直近 100 回の金曜で 55 勝以上: %s || やめる | 52 勝以下: %s' % (say(a1 if len(fr) == 100 else None, a1 >= 55), say(a1 if len(fr) == 100 else None, a1 <= 52)))
    pr('J お試しの相談に出す | 250 回で 139 勝以上: %s(いいえなら終わり)' % say(j1, j1 is not None and j1 >= 139)); return '\n'.join(O), R
if __name__ == '__main__':
    g = lambda k, v: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else v; F = [x.rstrip('/') + '/' for x in sys.argv[1].split(',')]; DV = [] if sys.argv[2] == '-' else [x.rstrip('/') + '/' for x in sys.argv[2].split(',')]; d0, d1 = (dt.date.fromisoformat(g(*k)) for k in (('--from', '2027-01-04'), ('--to', '2028-06-30')))
    PX = {p: Px(p, F, DV) for p in ('EURUSD', 'USDCAD')}; end = dt.datetime.fromtimestamp((min(x.end for x in PX.values()) + B.T0) * 60, U); d1 = min(d1, end.date()); fp = g('--fridays', '/home/user/chien-monitor/theoption_validation/research/data/q303_fridays.csv'); old = list(csv.reader(open(fp)))[1:] if os.path.exists(fp) else []
    print('値の最後 %s UTC、Deriv で埋めた日 %s' % (end.strftime('%Y-%m-%d %H:%M'), {p: sum((d0 - dt.date(2012, 1, 1)).days <= k <= (d1 - dt.date(2012, 1, 1)).days for k in set((np.flatnonzero(x.src == 2) // 1440).tolist())) for p, x in PX.items()})); print(report(PX, d0, d1, [r for r in old if r[0] < str(d0)])[0])

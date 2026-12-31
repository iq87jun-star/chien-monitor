#!/usr/bin/env python3
"""Q263: 株が大きく上げた月の月末、ロンドン 16:00 の値決めの直後(16:02:00)に、EURUSD・AUDUSD の下と USDJPY の上を 5 分だけ買う形。登録文面(ideas.csv の Q263)どおり、計算は 1 回。
値・買える時間・除く日・幅の広い分の扱いは q250_burst.py の load・eligible の写し。Q245 と重なる回の印は q245_window_end.py と同じ(15:45 → 16:02 の |対数の差| が、同じ通貨の直前 250 回の中央値以上)。
使い方: python3 -I -B q263_month_end_short.py <q239_build_table.py の npz> <data/q224_london60_days.csv> <出力フォルダー>
文の読み方(計算の前に決めた): 「月末でない日」= 一覧に無い月〜金のロンドンの日の全部(祝日も外さない)、期間は比べる相手と同じ/買う時刻ごとに、読めない・幅が広い回だけを飛ばす/日 = ロンドンの日付。"""
import sys, os, csv, json, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); E0 = dt.datetime(2012, 1, 1, tzinfo=U); Z0 = D(2012, 1, 1); LDN = ZoneInfo('Europe/London'); nan = float('nan')
LEG = (('EURUSD', -1), ('AUDUSD', -1), ('USDJPY', 1)); ENT = (0, 1, 2, 3); LEN = (1, 3, 5); A0, B0, C0, A1 = D(2012, 1, 1), D(2015, 2, 16), D(2021, 1, 1), D(2026, 11, 30); GR = ('株高の月末', '株高でない月末', '月末でない日')
def load(f, p):
    """値(時刻 t に始まる足の始値、無ければ直前 10 分以内の終値、無ければ −1)・幅が広い分・最初の分(UTC、2012-01-01 から)"""
    Z = np.load(f); o, c = Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64); has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]
    w = Z[p + '_w'].astype(np.int64); med = float(np.median(w[(idx % 60 == 0) & (Z[p + '_s'] == 1)])) if (Z[p + '_s'] == 1).any() else 0; return v, w > 3 * med if med else np.zeros(len(o), bool), int(Z['t0']) - int(E0.timestamp()) // 60
def buyable(t):
    """8:00〜翌 4:50 JST(日曜 23:00 UTC〜金曜 19:50 UTC)で、買う分の JST の日付が 12/24・12/25・12/31・1/1 でない(q250_burst.py の eligible と同じ)"""
    m, wd, j = t % 1440, (t // 1440 + 6) % 7, Z0 + dt.timedelta(days=(t + 540) // 1440); return (m >= 1380 or m <= 1190) and not (wd == 5 or (wd == 6 and m < 1380) or (wd == 4 and m >= 1380)) and (j.month, j.day) not in ((12, 24), (12, 25), (12, 31), (1, 1))
def rows(f, days):
    """(ロンドンの日付, 日の種類, 通貨, 買う分, 長さ, 勝ち, 直前の動きとの関係, Q245 の大きい半分か)。関係 = 1 直前の動きの逆を買う、−1 同じ向きを買う、0 動きなし、None 読めない"""
    kind = {}
    for r in csv.DictReader(open(days, encoding='utf-8-sig', newline='')): kind[D.fromisoformat(r['ldn'])] = (0 if r['post'] == '1' else 1, r['fix_utc'])
    cal = []; d = A0
    while d <= A1:
        if d.weekday() < 5:
            u = dt.datetime(d.year, d.month, d.day, 16, tzinfo=LDN).astimezone(U); assert d not in kind or u.strftime('%H:%M') == kind[d][1]; cal.append((d, int((u - E0).total_seconds()) // 60, kind[d][0] if d in kind else 2))
        d += DAY
    R = []
    for p, s in LEG:
        v, wide, off = load(f, p); n = len(v); at = lambda t: int(v[t - off]) if 0 <= t - off < n else -1; bad = lambda t: 0 <= t - off < n and bool(wide[t - off]); H = []
        for d, t0, g in cal:
            a, b = at(t0 - 15), at(t0 + 2); rel = big = None
            if a >= 0 and b >= 0 and buyable(t0 + 2): x = abs(float(np.log(b / a))); big = len(H) >= 100 and x >= np.percentile(H[-250:], 50); H.append(x); rel = 0 if abs(b - a) < 2 else 1 if (b - a) * s < 0 else -1
            for e in ENT:
                t = t0 + e
                if not buyable(t) or at(t) < 0 or bad(t): continue
                for L in LEN:
                    if at(t + L) >= 0 and not bad(t + L): R.append((d, g, p, e, L, int(s * (at(t + L) - at(t)) >= 2), rel, bool(big)))
    return R, cal
def st(S):
    """回数・勝ち・勝率・分岐(通貨の回数で重みづけ)・日ごとにまとめた z(分岐に対して)"""
    if not S: return dict(n=0, w=0, p=nan, be=nan, z=nan, days=0)
    be = [1 / (1.95 if x[2] == 'USDJPY' and x[4] == 1 else 1.90) for x in S]; by = collections.defaultdict(float)
    for x, b in zip(S, be): by[x[0]] += x[5] - b
    q = sum(y * y for y in by.values()) ** .5; return dict(n=len(S), w=sum(x[5] for x in S), p=sum(x[5] for x in S) / len(S), be=sum(be) / len(S), z=sum(by.values()) / q if q else nan, days=len(by))
def main(f, days, out):
    R, cal = rows(f, days); J = {}; P_ = []; pr = P_.append; s1 = lambda x: '%.1f%%(%d/%d)' % (100 * x['p'], x['w'], x['n']) if x['n'] else '—(0)'; s2 = lambda x: s1(x) + ' z %.2f' % x['z']
    def sel(nm, a=B0, b=A1, **k):
        i = dict(g=1, p=2, e=3, L=4, rel=6, big=7); J[nm] = st([x for x in R if a <= x[0] <= b and all(x[i[q]] == y for q, y in k.items())]); return J[nm]
    m = sel('主', g=0, e=2, L=5); h1, h2 = sel('主 2015-02〜2020-12', b=C0 - DAY, g=0, e=2, L=5), sel('主 2021-01〜', a=C0, g=0, e=2, L=5); e1, e3 = sel('1 分早い 16:01', g=0, e=1, L=5), sel('1 分遅い 16:03', g=0, e=3, L=5); o = sel('月末でない日 16:02', g=2, e=2, L=5)
    k = {'(a) 分岐+5pt': m['p'] >= m['be'] + .05, '(b) z 2.5': m['z'] >= 2.5, '(c) 前半・後半とも分岐+2pt': h1['p'] >= h1['be'] + .02 and h2['p'] >= h2['be'] + .02, '(d) 16:01・16:03 とも分岐以上': e1['p'] >= e1['be'] and e3['p'] >= e3['be'], '(e) 月末でない日 +5pt': m['p'] - o['p'] >= .05}
    v = '合格(仮)' if all(k.values()) else '惜しい' if m['p'] >= m['be'] + .03 and m['z'] >= 2 else '不合格'; J['合否'] = {a: bool(b) for a, b in k.items()}; J['判定'] = v
    pr('== Q263 主: 株高の月末(post = 1)、ロンドン 16:02:00 に買い 5 分、EURUSD 下・AUDUSD 下・USDJPY 上、2015-02-16〜2026-11-30')
    pr('  %s 分岐 %.2f z %.2f(分岐に対して、日ごと) 日数 %d(1 年に %.1f 日・%.1f 本)' % (s1(m), 100 * m['be'], m['z'], m['days'], m['days'] / 11.79, m['n'] / 11.79)); pr('  前半 %s、後半 %s | 1 分早い %s、1 分遅い %s | 月末でない日 %s(差 %+.1fpt)' % (s2(h1), s2(h2), s2(e1), s2(e3), s2(o), 100 * (m['p'] - o['p'])))
    pr('  ' + ' '.join('%s %s' % (a, '○' if b else '×') for a, b in k.items()) + ' → ' + v); pr('  注: 合格しても年に 4 日ほど。本番の月末の脚(値決めの直後の 60 分ほか)と同じ日・同じ向きの賭けが重なる。')
    for g, nm in enumerate(GR):
        for a, lab in ((B0, '2015-02-16〜'), (A0, '2012〜')):
            pr('== 並べるだけ: %s %s 買う時刻 × 長さ' % (nm, lab)); [pr('  16:%02d  ' % e + ' | '.join('%d 分 %s' % (L, s2(sel('%s %s 16:%02d %d分' % (nm, lab, e, L), a=a, g=g, e=e, L=L))) for L in LEN)) for e in ENT]
    pr('== 並べるだけ: 主を通貨ごと(16:02 → 5 分)'); [pr('  %s %s | 2012〜 %s | 株高でない月末 %s | 月末でない日 %s' % (p, s2(sel('主 ' + p, p=p, g=0, e=2, L=5)), s1(sel('2012〜 ' + p, a=A0, p=p, g=0, e=2, L=5)), s1(sel('株高でない月末 ' + p, p=p, g=1, e=2, L=5)), s1(sel('月末でない日 ' + p, p=p, g=2, e=2, L=5)))) for p, _ in LEG]
    pr('== 並べるだけ: 主を年ごと(2012〜2015-02-15 は主の外)'); pr('  ' + ' '.join('%d:%s' % (y, s1(sel('年 %d' % y, a=D(y, 1, 1), b=min(D(y, 12, 31), A1), g=0, e=2, L=5))) for y in range(2012, 2027))); pr('  主の 2015 年(2-16〜) ' + s1(sel('年 2015 の主', b=D(2015, 12, 31), g=0, e=2, L=5)))
    pr('== 並べるだけ: 主を、直前 15:45 → 16:02 の動きとの関係で分ける(16:02 → 5 分)')
    for nm, q in (('動きの逆を買う(Q245 と同じ向き)', dict(rel=1)), ('  うち大きい半分(Q245 の取引そのもの)', dict(rel=1, big=True)), ('  うち小さい半分', dict(rel=1, big=False)), ('動きと同じ向きを買う', dict(rel=-1)), ('  うち大きい半分', dict(rel=-1, big=True)), ('動きなし(0.1 pip 未満)', dict(rel=0)), ('直前の値が読めない', dict(rel=None))):
        pr('  %-24s 株高の月末 %s | 2012〜 %s | 株高でない月末 %s | 月末でない日 %s' % (nm, s2(sel('関係 株高 ' + nm, g=0, e=2, L=5, **q)), s1(sel('関係 2012 ' + nm, a=A0, g=0, e=2, L=5, **q)), s1(sel('関係 株高でない ' + nm, g=1, e=2, L=5, **q)), s1(sel('関係 月末でない ' + nm, g=2, e=2, L=5, **q))))
    n = lambda g, a: sum(x[2] == g and x[0] >= a for x in cal); pr('== 日の数(除く日を引く前): 株高の月末 %d(2012〜 %d)、株高でない月末 %d(%d)、月末でない日 %d(%d)' % tuple(n(g, a) for g in (0, 1, 2) for a in (B0, A0)))
    used = {x[0] for x in R if x[1] == 0 and x[3] == 2 and x[4] == 5}; pr('  株高の月末で、買える回が 1 つも無い日: ' + (' '.join(str(x[0]) for x in cal if x[2] == 0 and x[0] not in used) or 'なし')); pr('  主の日ごと(E = EURUSD、A = AUDUSD、J = USDJPY。○ 勝ち × 負け − 無し): ' + ' '.join('%s%s' % (d, ''.join(c + {1: '○', 0: '×', None: '−'}[next((x[5] for x in R if x[0] == d and x[2] == p and x[3] == 2 and x[4] == 5), None)] for c, (p, _) in zip('EAJ', LEG))) for d in sorted(used) if d >= B0))
    t = '\n'.join(P_); print(t); os.makedirs(out, exist_ok=True); open(os.path.join(out, 'q263_out.txt'), 'w', encoding='utf-8').write(t + '\n'); json.dump(J, open(os.path.join(out, 'q263_cells.json'), 'w', encoding='utf-8'), ensure_ascii=False)
if __name__ == '__main__':
    if len(sys.argv) != 4: sys.exit(__doc__)
    main(*sys.argv[1:4])

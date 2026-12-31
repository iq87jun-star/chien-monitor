#!/usr/bin/env python3
"""Q253: 仲値の直後の下を、USDJPY のスプレッド型(5 分 5.0 倍・3 分 3.0 倍)で買うのは、素の上下(1.90 倍)より得か。登録文面(ideas.csv の Q253)と、記録の前に決めた読み方(追補428)どおり。実物のずれを 1 つも見ないうちに書いた。
--go を付けて動かすのは、5 分と 3 分の両方がゴトー日 5 日分そろった後に 1 回だけ(2 回目は止まる。結果は once/ に残る)。付けなければ、何日分そろったかだけを出す(ずれは出さない)。
使い方: python3 -I -B q253_judge.py <q239_build_table.py の npz(記録した日まで入ったもの。T1_YEAR=2028 で作り直す)> <gspc_daily.json> <to_live.py のある場所> <記録の standby フォルダー> [--go] [--try]
試し:   … --test <ずれ pip> (全部の回に同じずれを当てる。Q246 の表と同じ数が出るはず)。--try は、作り物の記録での試し
読み方: 線は上と下が別々に届くので、3 秒以内に届いた相手と組にする。組が 5 つ以上ある日だけを数える。9:55:00〜9:55:20 は、PC の時計のずれ(その日の「届いた時刻 − 値の時刻」の一番小さい値 − 0.1 秒)を直した時刻。ずれが 3 秒を超える日は使わない。
        M の 60 日は、値のある平日を新しい順に。直前 10 の平日のうち 4 日以上に値が無い日が 1 日でもあれば、表が足りないとして計算しない。60 日そろわない 2012 年初めの 15 回は外す(847 回)。2 割大きく = 1.2 × k × M を 0.1 pip に切り上げ。
        直近 3 年・24 か月の始まりは 2023-12-22・2024-12-22、終わりは Q246 の最後の回。倍率は 5.0・3.0・1.90 で数え、記録した倍率の真ん中がこれと違う時は、記録した倍率でも数えて、両方で満たした時だけ合格。"""
import sys, os, glob, math, collections, statistics as st, datetime as dt
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import short_files as F
from short_files import num, when
ARG = sys.argv[:]; HERE = os.path.dirname(os.path.abspath(__file__)); D = dt.date; DAY = dt.timedelta(days=1)
def defs(f, stop, argv):
    """登録済みの計算(Q239)の定義の部分だけを読み込む(同じ回・同じ値を使うため)"""
    s = open(os.path.join(HERE, f), encoding='utf-8').read(); g = {'__name__': 'defs'}; sys.argv = argv; exec(compile(s[:s.index(stop)], f, 'exec'), g); return g
PAY = {5: 5.0, 3: 3.0}; PLAIN = 1.90; P = (('全期間', D(2000, 1, 1), D(2099, 1, 1)), ('2019 年まで', D(2000, 1, 1), D(2020, 1, 1)), ('2020 年から', D(2020, 1, 1), D(2099, 1, 1)), ('直近 3 年', D(2023, 12, 22), D(2099, 1, 1)), ('直近 24 か月', D(2024, 12, 22), D(2099, 1, 1)))
def halves(root, gotobi):
    """ゴトー日ごと・長さごとの、9:55:00〜9:55:20 に届いた「上の線と下の線の間隔の半分」(pip)の真ん中と組の数。{(日, 長さ): (真ん中, 組の数)} と、時計のずれ {日: 秒}"""
    R = collections.defaultdict(list); O = {}; H = {}
    for f in sorted(glob.glob(os.path.join(root, 'short_fast_demo_*_fix*.csv'))):
        for r in F.read(f):
            t, u = when(r['recv_utc']), when(r['rate_at'])
            if not t: continue
            d = t.date()
            if u: O[d] = min(O.get(d, 1e9), (t - u).total_seconds())
            c = r['contract'].split('|'); k = num(r['strike'])
            if len(c) == 5 and c[0] == 'USDJPY' and c[3] == 'SPREAD' and c[2] in ('3M', '5M') and k is not None: R[(d, int(c[2][0]))].append((t, c[4], k))
    O = {d: round(v - .1, 2) for d, v in O.items() if gotobi(d)}
    for (d, n), x in R.items():
        if abs(O.get(d, 99)) > 3: continue
        last = {}; a = dt.datetime(d.year, d.month, d.day, 0, 55, tzinfo=F.UTC) + dt.timedelta(seconds=O[d]); z = []
        for t, side, k in sorted(x):
            last[side] = (t, k); o = last.get('LOW' if side == 'HIGH' else 'HIGH')
            if o and (t - o[0]).total_seconds() <= 3 and a <= t < a + dt.timedelta(seconds=20): z.append(abs(k - o[1]) / 2 / 0.01)
        if len(z) >= 5: H[(d, n)] = (st.median(z), len(z))
    return H, O
def payouts(root, days):
    """数える日の「仲値」の一覧にある USDJPY の下の倍率の真ん中。{(長さ, 型): 倍率}"""
    P = collections.defaultdict(list)
    for d in days:
        for r in F.both(root, f'short_payouts_demo_{d:%Y%m%d}_fix'):
            if r['asset'] == 'USDJPY' and r['dur'] in ('3M', '5M') and num(r['payout_low']): P[(int(r['dur'][0]), r['type'])].append(num(r['payout_low']))
    return {k: st.median(v) for k, v in P.items()}
def main():
    N = defs('q239_nakane_fd.py', 'def stat(S, k):', ARG[:4]); V, ix = N['V']['USDJPY'], N['ix']
    S = [(r[0], r[6]) for r in N['R'] if r[2] and r[1] == 'USDJPY' and r[3] + r[4]]   # Q246 の場面 A の USDJPY。動きは最小の桁(0.1 pip)の半分が単位
    def size(d, n):
        """その日の直前 60 の平日の、9:55 から n 分の動きの絶対値の中央値(pip)。60 日そろわなければ None"""
        x = []; q = d - DAY
        while len(x) < 60 and (d - q).days < 130 and ix(q, 0, 55) >= 0:
            if q.weekday() < 5:
                i = ix(q, 0, 55)
                if i + n < len(V) and V[i] >= 0 and V[i + n] >= 0: x.append(abs(int(V[i] - V[i + n])) / 20)
            q -= DAY
        return st.median(x) if len(x) == 60 else None
    def gap(d, n):
        """直前 10 の平日のうち、9:55 か 9:55 + n 分の値が無い日の数(表が記録の日まで届いているかを見る)"""
        w = [q for q in (d - DAY * j for j in range(1, 16)) if q.weekday() < 5][:10]; return sum(not (0 <= ix(q, 0, 55) and ix(q, 0, 55) + n < len(V) and V[ix(q, 0, 55)] >= 0 and V[ix(q, 0, 55) + n] >= 0) for q in w)
    def table(n, h, note, pay=None, plain=PLAIN):
        """h = 日ごとのずれ(0.1 pip の数)。長さ n 分の、期間ごとの勝率・期待値・平均 ÷ ぶれ"""
        pay = pay or PAY[n]
        o = {}
        for nm, a, b in P:
            T = [(m[n], h[d]) for d, m in S if a <= d < b and d in h]
            if len(T) < 30: print('  %-10s %4d 回(少なすぎる)' % (nm, len(T))); continue
            w = np.array([m >= 2 * (k + 1) for m, k in T]); w0 = np.array([m >= 2 for m, k in T]); x, y = pay * w - 1.0, plain * w0 - 1.0; r, r0 = x.mean() / x.std(), y.mean() / y.std(); o[nm] = (x.mean(), r, r0)
            print('  %-10s %4d 回 勝ち %3d = %5.1f%% 期待値 %+6.1f%% 平均÷ぶれ %+.3f z %+.1f | 素の上下 %5.1f%% %+6.1f%% %+.3f | 比 %.2f%s' % (nm, len(T), w.sum(), 100 * w.mean(), 100 * x.mean(), r, r * len(T) ** .5, 100 * w0.mean(), 100 * y.mean(), r0, r / r0 if r0 > 0 else float('nan'), note))
        return o
    if '--test' in ARG:
        g = float(ARG[ARG.index('--test') + 1])
        for n in (3, 5): print('試し: %d 分 %.1f 倍、全部の回にずれ %.1f pip' % (n, PAY[n], g)); table(n, {d: round(g * 10) for d, _ in S}, '')
        return
    root = ARG[4]; H, O = halves(root, N['L'].is_gotobi); days = {n: sorted(d for d, m in H if m == n) for n in (3, 5)}; last = np.flatnonzero(V >= 0)[-1]; print('値の表の最後: %s UTC' % (dt.datetime(2000, 1, 1) + dt.timedelta(minutes=int(last) - ix(D(2000, 1, 1), 0, 0))))
    print('ずれを読めたゴトー日: ' + ' / '.join('%d 分 %d 日(%s)' % (n, len(days[n]), ' '.join('%s[%d 組]' % (d, H[(d, n)][1]) for d in days[n])) for n in (5, 3))); print('PC の時計のずれ(秒): ' + ' '.join('%s %+.2f%s' % (d, v, '★使わない' if abs(v) > 3 else '') for d, v in sorted(O.items()))); F.skipped() and print('★ 使えない行: ' + F.skipped())
    bad = {n: ['%s(直前 10 平日のうち値なし %d)' % (d, gap(d, n)) for d in days[n] if size(d, n) is None or gap(d, n) > 3] for n in (5, 3)}
    for n in (5, 3):
        if bad[n]: print('%d 分: 値の表が足りない日 %s → 表を作り直してから' % (n, ' '.join(bad[n])))
    if any(bad.values()) or min(len(days[n]) for n in (5, 3)) < 5: print('まだ計算しない(両方の長さが 5 日ずつと、それを覆う値の表が要る)'); return
    if '--go' not in ARG: print('そろっている。値は出していない(--go を付けるのは 1 回だけ)'); return
    files = lambda: [ARG[1], ARG[2]] + sorted(glob.glob(os.path.join(root, 'short_fast_demo_*_fix*.csv')) + glob.glob(os.path.join(root, 'short_payouts_demo_*_fix*.csv')))
    with F.once('q253_spread', D(2027, 1, 29), files, '--try' in ARG) as start:
        start(); real = payouts(root, sorted({d for d, _ in H}))
        for n in (5, 3):
            q = [(d, H[(d, n)][0], size(d, n)) for d in days[n]]; k = st.median(a / m for d, a, m in q); print('\n== USDJPY %d 分 %.1f 倍: ' % (n, PAY[n]) + ' '.join('%s ずれ %.2f・値動き %.2f' % (d, a, m) for d, a, m in q) + ' → k = %.3f' % k); M = {d: size(d, n) for d, _ in S}; print('  直前 60 の平日がそろわず外した回: %d' % sum(m is None for m in M.values()))
            up = lambda f: {d: math.ceil(round(f * k * m * 10, 6)) for d, m in M.items() if m is not None}; ok = []; got = (real.get((n, 'SPREAD')), real.get((n, 'HIGHLOW'))); print('  記録した倍率の真ん中: スプレッド型 %s・素の上下 %s(登録は %.1f・%.2f)' % (*got, PAY[n], PLAIN)); use = [(PAY[n], PLAIN)] + ([(got[0] or PAY[n], got[1] or PLAIN)] if (got[0] or PAY[n], got[1] or PLAIN) != (PAY[n], PLAIN) else [])
            for pay, plain in use:
                print('  -- 倍率 %.2f(素 %.2f)' % (pay, plain)); a = table(n, up(1.0), '', pay, plain); print('  -- ずれを 2 割大きくした時'); c = table(n, up(1.2), '', pay, plain)
                A = len(a) == len(P) and all(v[0] > 0 for v in a.values()); B = all(nm in a and a[nm][1] >= 1.1 * a[nm][2] for nm in ('全期間', '直近 3 年')); C = all(nm in c and c[nm][0] > 0 for nm in ('全期間', '直近 3 年')); ok.append(A and B and C)
                print('  (a) 期待値が 5 つの期間とも 0 より上 %s / (b) 平均÷ぶれが素の 1.1 倍以上(全期間・直近 3 年) %s / (c) 2 割大きくしても 0 より上 %s' % tuple('○' if z else '×' for z in (A, B, C)))
            print('  → ' + ('お試し口座で買って確かめる案' if all(ok) else '素の上下のまま'))
        print('\n並べるだけと決めたもの(ほかの通貨と長さ・ロンドン 16:02・仲値の直前・USDJPY 30 秒)は、この道具では数えていない')
if __name__ == '__main__': main()

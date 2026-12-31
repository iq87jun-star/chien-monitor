#!/usr/bin/env python3
"""Q253: 仲値の直後の下を、USDJPY のスプレッド型(5 分 5.0 倍・3 分 3.0 倍)で買うのは、素の上下(1.90 倍)より得か。登録文面(ideas.csv の Q253)と、記録の前に決めた読み方(追補428)どおり。実物のずれを 1 つも見ないうちに書いた。
--go を付けて動かすのは、5 分と 3 分の両方がゴトー日 5 日分そろった後に 1 回だけ(2 回目は止まる。結果は once/ に残る)。付けなければ、何日分そろったかだけを出す(ずれは出さない)。
使い方: python3 -I -B q253_judge.py <2026-01-01 から記録した日までの値の表(q239_build_table.py の npz。T1_YEAR=2028、USDJPY だけでよい)> <to_live.py のある場所> <記録の standby フォルダー> [--go] [--drop 日,日] [--lost 日,日] [--unchecked] [--try]
過去の側 = data/q253_usdjpy.csv(USDJPY の平日ごとの 9:55 JST から 3 分・5 分の動きと、Q246 の場面 A の 862 回。q239_rows.py が、Q246 を数えた値の表から書き出した。700 MB の値の表を作り直さなくても数えられるように)。その後の日だけを、渡した表から足す。重なる日は、表の時刻がずれていないかを見るためだけに使い、1 日でも違えば数えない(過去の側を Deriv の足で埋めた日は比べない)
試し:   … --test <ずれ pip> (全部の回に同じずれを当てる。Q246 の表と同じ数が出るはず)。--try は、作り物の記録での試し(「作り物.txt」を置いたフォルダーだけ)
        --drop = 値の表をどうしても覆えない記録の日(取得元にも Deriv にも値が無い)を外す。画面に「値の表が足りない日」と出た日の全部とぴったり同じ日を書いた時だけ動き、残りが 5 日以上ある時だけ数える。外した日は結果に残す
        --lost = 仲値の記録があるはずなのに、線のずれを読めなかったゴトー日(記録が届いていない・時計の条件で使えない・組が 5 つに届かない)。最初に記録のある日から、数える日の前の日か 2/26 までを見る。画面に出た日の全部とぴったり同じ日を書いた時だけ数える(記録が届いていないだけなら、待ってから)。片方の長さだけ読めない日は、読めた長さでは数え、読めなかった長さだけで外す。外した日は、長さごとに結果に残す
        --unchecked = 値の表を過去の側と比べられない時(比べられる平日が 20 日に届かない)に、別の取得元の値と並べて時刻のずれが無いと確かめたうえで数える。比べられる表には使えない
読み方: 線は上と下が別々に届くので、3 秒以内に届いた相手と組にする(届いた順に見る。同じ時刻の行は、ファイルに書かれた順)。組が 5 つ以上ある日だけを数える。2/26 より後の記録は使わない。9:55:00〜9:55:20 は、PC の時計のずれ(その日の 9:54:50〜9:55:40 に届いた行の「届いた時刻 − 値の時刻」の、小さいほうから 1% の点 − 0.1 秒)を直した時刻。ずれが 3 秒を超える日と、その後(9:55:40 から)の行の同じ 1% の点が 1 秒より大きく違う日(途中で時計が直された)は使わない。
        M の 60 日は、値のある平日を新しい順に。直前 10 の平日のうち 4 日以上に値が無い記録の日、60 日そろえるのに平日 66 日より前までさかのぼる記録の日が 1 日でもあれば、表が足りないとして計算しない。過去の回は、登録の時と同じ 862 回で、60 日そろわずに外れるのが 2012 年初めの 15 回だけ(847 回)の時だけ数える(どこかの週が抜けた表では、回数か M が変わって答えが逆になりうるため)。2 割大きく = 1.2 × k × M を 0.1 pip に切り上げ。
        直近 3 年・24 か月の始まりは 2023-12-22・2024-12-22、終わりは Q246 の最後の回。倍率は 5.0・3.0・1.90 で数え、記録した倍率の真ん中がこれと違う時は、記録した倍率でも数えて、両方で満たした時だけ合格。真ん中は、どちらかの長さで数える日の一覧を全部まとめたもの。倍率の一覧が 1 日も無い長さがあれば数えない(無い日があれば名前を出し、ある日の真ん中を使う)。素の上下の勝ち = 0.1 pip 以上の下げ(Q239 と同じ)。"""
import sys, os, csv, glob, math, collections, statistics as st, datetime as dt
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import short_files as F
from short_files import num, when
ARG = sys.argv[:]; HERE = os.path.dirname(os.path.abspath(__file__)); D = dt.date; DAY = dt.timedelta(days=1); DATA = os.path.join(HERE, 'data', 'q253_usdjpy.csv'); LAST = D(2027, 2, 26)   # LAST = 記録を使う最後の日
def past():
    """{日: {3: 動き, 5: 動き}} と、Q246 の場面 A の USDJPY の回。動き = 始まり − 終わり(売値 + 買値の最小の桁 = 0.05 pip が単位)"""
    with open(DATA, encoding='utf-8', newline='') as f: r = [(D.fromisoformat(x['day']), {n: int(x['m%d' % n]) if x['m%d' % n] else None for n in (3, 5)}, x['round'] == '1') for x in csv.DictReader(f)]
    return {d: m for d, m, _ in r}, [(d, m) for d, m, g in r if g]
def same_source(d): return d < D(2026, 12, 28) and not D(2026, 5, 4) <= d <= D(2026, 8, 7)   # 過去の側のうち、Deriv の足で埋めた日を除く(値の表が FXCM だけから作られていれば、その日の動きは同じにならない)
def today(): return dt.datetime.now(F.JST).date()
def later(f, end, MV):
    """値の表から、end より後の平日の同じ動き(その分の始値。無ければ、10 分以内で一番新しい終値 = q239_nakane_fd.py と同じ)。戻り値 = {日: 動き}・最後に値のある時刻・過去の側と重なる日のうち (動きが違う日, 比べた日の数)(時刻がずれた表に気づくため)"""
    Z = np.load(f); T0 = int(Z['t0']); o, c = Z['USDJPY_o'], Z['USDJPY_c']; k = np.flatnonzero(o >= 0); at = lambda i: dt.datetime(1970, 1, 1) + dt.timedelta(minutes=int(i) + T0)
    if not len(k): return {}, None, ([], 0)
    def price(i): return next((int(o[i]) if not b else int(c[i - b]) for b in range(11) if 0 <= i - b < len(o) and o[i - b] >= 0), None) if i < len(o) else None
    out = {}; odd = []; n0 = 0; d = at(k[0]).date()
    while d <= at(k[-1]).date():
        if d.weekday() < 5:
            i = int(dt.datetime(d.year, d.month, d.day, 0, 55, tzinfo=F.UTC).timestamp()) // 60 - T0; e = price(i) if i >= 0 else None; m = {n: None if e is None or price(i + n) is None else e - price(i + n) for n in (3, 5)}; w = MV.get(d)
            if d > end: out[d] = m
            elif w and same_source(d) and None not in (*m.values(), *w.values()): n0 += 1; m == w or odd.append(d)
        d += DAY
    return out, at(k[-1]), (odd, n0)
PAY = {5: 5.0, 3: 3.0}; PLAIN = 1.90; P = (('全期間', D(2000, 1, 1), D(2099, 1, 1)), ('2019 年まで', D(2000, 1, 1), D(2020, 1, 1)), ('2020 年から', D(2020, 1, 1), D(2099, 1, 1)), ('直近 3 年', D(2023, 12, 22), D(2099, 1, 1)), ('直近 24 か月', D(2024, 12, 22), D(2099, 1, 1)))
def steady(o): return abs(o[0]) <= 3 and (o[1] is None or abs(o[1] - o[0]) <= 1)
def halves(root, gotobi):
    """ゴトー日ごと・長さごとの、9:55:00〜9:55:20 に届いた「上の線と下の線の間隔の半分」(pip)の真ん中と組の数。{(日, 長さ): (真ん中, 組の数)} と、時計のずれ {日: 秒}"""
    R = collections.defaultdict(list); W = collections.defaultdict(lambda: ([], [])); H = {}; point = lambda z: sorted(z)[len(z) // 100]   # 小さいほうから 1% の点(届いた時刻より先の時刻が付いた行が少し混ざっても、ずれない)
    for f in sorted(glob.glob(os.path.join(root, 'short_fast_demo_*_fix*.csv'))):
        for r in F.read(f):
            t, u = when(r['recv_utc']), when(r['rate_at'])
            if not t: continue
            d = t.date(); s = (t - dt.datetime(d.year, d.month, d.day, 0, 54, 50, tzinfo=F.UTC)).total_seconds()
            if u and s >= 0: W[d][s >= 50].append((t - u).total_seconds())
            c = r['contract'].split('|'); k = num(r['strike'])
            if len(c) == 5 and c[0] == 'USDJPY' and c[3] == 'SPREAD' and c[2] in ('3M', '5M') and k is not None: R[(d, int(c[2][0]))].append((t, c[4], k))
    O = {d: (round(point(a) - .1, 2), round(point(b) - .1, 2) if b else None) for d, (a, b) in W.items() if a and d <= LAST and gotobi(d)}   # 仲値の前後のずれと、その後のずれ
    for (d, n), x in R.items():
        if d not in O or not steady(O[d]): continue
        last = {}; a = dt.datetime(d.year, d.month, d.day, 0, 55, tzinfo=F.UTC) + dt.timedelta(seconds=O[d][0]); z = []
        for t, side, k in sorted(x, key=lambda r: r[0]):   # 同じ時刻の行は、書かれた順(届いた順)のまま
            last[side] = (t, k); o = last.get('LOW' if side == 'HIGH' else 'HIGH')
            if o and (t - o[0]).total_seconds() <= 3 and a <= t < a + dt.timedelta(seconds=20): z.append(abs(k - o[1]) / 2 / 0.01)
        if len(z) >= 5: H[(d, n)] = (st.median(z), len(z))
    return H, O
def payouts(root, days):
    """数える日の「仲値」の一覧にある USDJPY の下の倍率。{(長さ, 型): {日: [倍率]}}"""
    P = collections.defaultdict(lambda: collections.defaultdict(list))
    for d in days:
        for r in F.both(root, f'short_payouts_demo_{d:%Y%m%d}_fix'):
            if r['asset'] == 'USDJPY' and r['dur'] in ('3M', '5M') and num(r['payout_low']): P[(int(r['dur'][0]), r['type'])][d].append(num(r['payout_low']))
    return P
def main():
    MV, S = past(); first, end = min(MV), max(MV)
    def moves(d, n):
        """その日の直前 60 の平日(値のある日)の、9:55 から n 分の動きの絶対値の中央値(pip)と、そろえるのにさかのぼった平日の数。60 日そろわなければ None"""
        x = []; back = 0; q = d - DAY
        while len(x) < 60 and (d - q).days < 130 and q >= first:
            if q.weekday() < 5:
                m = MV.get(q, {}).get(n); back += 1
                if m is not None: x.append(abs(m) / 20)
            q -= DAY
        return (st.median(x) if len(x) == 60 else None), back
    size = lambda d, n: moves(d, n)[0]
    def gap(d, n):
        """直前 10 の平日のうち、9:55 か 9:55 + n 分の値が無い日の数(表が記録の日まで届いているかを見る)"""
        w = [q for q in (d - DAY * j for j in range(1, 16)) if q.weekday() < 5][:10]; return sum(MV.get(q, {}).get(n) is None for q in w)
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
    root = ARG[3]; sys.path.insert(0, ARG[2]); import to_live as L
    H, O = halves(root, L.is_gotobi); days = {n: sorted(d for d, m in H if m == n) for n in (3, 5)}; more, last, (odd, n0) = later(ARG[1], end, MV); MV.update(more); print('過去の側の最後: %s / 値の表の最後: %s UTC(足した平日 %d 日。過去の側と比べられる平日 %d 日のうち、動きが同じ %d 日)' % (end, last, len(more), n0, n0 - len(odd))); blind = n0 < 20; free = '--unchecked' in ARG
    if odd: print('★ 値の表が、過去の側と重なる日で違う(時刻がずれている・別の銘柄など): %s%s → 表を作り直してから。取得元が昔の値を書き換えたと確かめた時だけ、2026-12-31 からの表で' % (' '.join(map(str, odd[:10])), ' ほか %d 日' % (len(odd) - 10) if len(odd) > 10 else ''))
    if blind: print('★ 値の表の時刻がずれていないかを確かめられない(過去の側と比べられる平日が 20 日に届かない。2026-01-01 からの表なら確かめられる)')
    print('ずれを読めたゴトー日: ' + ' / '.join('%d 分 %d 日(%s)' % (n, len(days[n]), ' '.join('%s[%d 組]' % (d, H[(d, n)][1]) for d in days[n])) for n in (5, 3))); print('PC の時計のずれ(秒、仲値の前後 / その後): ' + ' '.join('%s %+.2f/%s%s' % (d, o[0], '-' if o[1] is None else '%+.2f' % o[1], '' if steady(o) else '★使わない') for d, o in sorted(O.items()))); F.skipped() and print('★ 使えない行: ' + F.skipped())
    seen = {dt.datetime.strptime(os.path.basename(f).split('_demo_')[1][:8], '%Y%m%d').date() for f in glob.glob(os.path.join(root, 'short_*_demo_*_fix*.csv'))}; edge = min(LAST, max(max(seen), today() - DAY)) if seen else None; due = [d for d in (min(seen) + DAY * j for j in range((edge - min(seen)).days + 1)) if d.weekday() < 5 and L.is_gotobi(d)] if seen else []; unread = {n: ' '.join(str(d) for d in due if (d, n) not in H) for n in (5, 3)}; dark = sorted({d for d in due for n in (5, 3) if (d, n) not in H}); lost_ok = sorted({D.fromisoformat(x) for x in ARG[ARG.index('--lost') + 1].split(',')}) if '--lost' in ARG else []
    if any(unread.values()): print('★ ずれを読めなかったゴトー日: ' + ' / '.join('%d 分 %s' % x for x in unread.items() if x[1]))
    lost = {n: sum(size(d, n) is None for d, _ in S) for n in (5, 3)}; same = len(S) == 862 and set(lost.values()) == {15}
    if not same: print('★ 過去の回が登録の時と違う: %d 回(862 回のはず)・60 日そろわず外れる回 %s(15 回ずつのはず)→ data/q253_usdjpy.csv を戻してから' % (len(S), ' '.join('%d 分 %d' % x for x in lost.items())))
    drop = sorted({dt.date.fromisoformat(x) for x in ARG[ARG.index('--drop') + 1].split(',')}) if '--drop' in ARG else []; bad = {}
    for n in (5, 3):
        for d in days[n]:
            m, back = moves(d, n)
            if m is None or gap(d, n) > 3 or back > 66: bad.setdefault(d, []).append('%d 分: 直前 10 平日のうち値なし %d・さかのぼった平日 %d%s' % (n, gap(d, n), back, '' if m is not None else '・60 日そろわない'))
    if bad: print('値の表が足りない日: ' + ' / '.join('%s(%s)' % (d, '、'.join(x)) for d, x in sorted(bad.items())))
    if drop and drop != sorted(bad): print('--drop の日(%s)が、値の表が足りない日と同じでない → 数えない' % ' '.join(map(str, drop))); return
    if bad and not drop: print('→ 表を作り直してから。取得元にも値が無いと確かめた時だけ --drop ' + ','.join(map(str, sorted(bad))))
    days = {n: [d for d in days[n] if d not in drop] for n in (5, 3)}; H = {k: v for k, v in H.items() if k[0] not in drop}; pay = payouts(root, sorted({d for d, _ in H})); none = ['%d 分の%s' % (n, w) for n in (5, 3) for t, w in (('SPREAD', 'スプレッド型'), ('HIGHLOW', '素の上下')) if not pay.get((n, t))]
    for n in (5, 3):
        x = [str(d) for d in days[n] if any(d not in pay.get((n, t), {}) for t in ('SPREAD', 'HIGHLOW'))]
        if x: print('★ 倍率の一覧が無い日(%d 分): %s' % (n, ' '.join(x)))
    if not same or odd or (bad and not drop) or min(len(days[n]) for n in (5, 3)) < 5: print('まだ計算しない(両方の長さが 5 日ずつと、それを覆う値の表が要る)'); return
    if none: print('数えない(倍率の一覧が 1 日も無い: %s)' % '、'.join(none)); return
    if blind != free: print('数えない: ' + ('値の表の時刻を確かめられない。2026-01-01 からの表が作れない時だけ、別の取得元の値と並べて確かめてから --unchecked' if blind else '--unchecked は、値の表を過去の側と比べられない時だけ')); return
    if dark != lost_ok: print('数えない: ' + ('--lost の日(%s)が、ずれを読めなかった日(%s)と同じでない' % (' '.join(map(str, lost_ok)), ' '.join(map(str, dark)) or 'なし') if lost_ok else 'ずれを読めなかったゴトー日がある。記録が届いていないだけなら待つ。待っても読めない時だけ --lost ' + ','.join(map(str, dark)))); return
    if '--go' not in ARG: print('そろっている。値は出していない(--go を付けるのは 1 回だけ)'); return
    files = lambda: [DATA, ARG[1]] + sorted(glob.glob(os.path.join(root, 'short_fast_demo_*_fix*.csv')) + glob.glob(os.path.join(root, 'short_payouts_demo_*_fix*.csv')))
    with F.once('q253_spread', D(2027, 1, 29), files, '--try' in ARG, made=[root]) as start:
        start(); real = {k: st.median([v for z in x.values() for v in z]) for k, x in pay.items()}; drop and print('外した日(値の表が覆えない): ' + ' '.join(map(str, drop))); dark and print('外した日(線のずれを読めなかった。片方の長さだけなら、読めた長さでは数える): ' + ' / '.join('%d 分 %s' % x for x in unread.items() if x[1]))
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

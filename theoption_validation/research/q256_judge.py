#!/usr/bin/env python3
"""Q256: 静かな土日の暗号資産の戻り(Q250・Q251・Q254・Q255)は、業者の値と倍率でも残るか。登録文面(ideas.csv の Q256)と、記録の前に決めた読み方(追補428)どおり。業者の値を 1 つも見ないうちに書いた。
使い方: python3 -I -B q256_judge.py pay <記録の standby フォルダー>                                              … (ア) 倍率。土日 4 日分から
        python3 -I -B q256_judge.py broker <取引所の 1 分足の zip の置き場(, で区切る)> <1 秒ごとの npz の置き場> <standby フォルダー> [--go]   … (イ) 業者の値。2027-03-01 から
        python3 -I -B q256_judge.py forward <取引所の 1 分足の zip の置き場> [--go]                                 … (ウ) 前向き。2027-06-28 から
        --go を付けなければ、日数・本数と、足りない材料だけを出す。--go は (イ)・(ウ) とも 1 回だけ(2 回目は止まる。結果は once/ に残る)。--try は作り物での試し(「作り物.txt」を置いた記録のフォルダー・1 つ目の zip の置き場だけ)
        --coin BTC(または ETH)は、(ア) でもう片方をやめた時。(イ) は (ア) を自分で確かめ、残った銘柄とぴったり同じでなければ数えない。(ウ) の --go には、必ず --coin BTC,ETH(または片方)を付ける
        --lost 日,日 は、倍率の一覧はあるのに分ごとの記録が無くなった土日を外す。画面に出た日の全部とぴったり同じ日を書いた時だけ動く(PC に残っているだけのこともあるので、次の土日まで待っても来ない時だけ)。外した日は結果に残す
業者の値 = to_short.py の「土日」の窓が残す short_min_demo_*.csv(分の頭から 0・2・5・10・30 秒の時点で最後に届いていた値。10 秒より古ければ空)。取引所の値 = fetch_crypto.py と fetch_crypto_1s.py(どちらも月ごと)
読み方: (イ) は、3 月の第 1 週に、2 月までの記録で 12 日・400 本(銘柄が 1 つなら 200 本)がそろっていれば数え、そろっていなければ 4 月の第 1 週に 3 月までの記録で数える。取引所の 1 秒ごとの値がある最後の月の終わりまでの、記録のある土日を全部使う。本数は、取引所の秒が無いものを除いた後の数。12 日に数えるのは、2 秒後の値のある分が 600 以上の日。PC の時計のずれ(clock_off_s)が 3 秒を超える行と、ずれが分からない行は使わない。取引所の側は「PC の秒 − ずれ(四捨五入)」の秒の値。
        (ア) を見るのは 2 回だけ: 2/1(1 月 31 日までの一覧)と、(イ) を数える日(その日までの全部の一覧)。どちらかで 1.85 に届かなければ、その銘柄はやめる。土日 4 日分に届かない回は見ない。上と下のどちらかが空の一覧は数えない。
        材料がそろわない時は数えない: 銘柄ごとに A が 100 本以上あること、1 秒ごとの値の終わりが銘柄で同じこと、終わってから 7 日を過ぎた月の 1 秒の値があること、倍率の一覧がある土日には分ごとの記録もあること、取引所の 1 分足が、要る期間のどの日も半分以上あること(要る期間 = 数える最初の日の 28 日と 30 分前から)、業者の値がそろう A のうち取引所の秒が無いものが 2% 以下であること。相関は、2 つの銘柄の土日の全部の分をまとめて 1 つ。
        銘柄が 1 つの時の線: (イ) は A 200 本以上(ほかは同じ)、(ウ) は 300 本以上で 55.0% 以上"""
import collections, datetime as dt, glob, os, statistics as st, sys, tempfile
import numpy as np
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import short_files as F
from short_files import num
import q254_unseen as Q; Q.T1 = int(dt.datetime(2028, 1, 1, tzinfo=Q.U).timestamp()) // 60; Q.N = Q.T1 - Q.T0; Q.ND = Q.N // 1440 + 2   # 表を 2027 年の終わりまで広げる(形・決まりは Q254 のまま)
import q255_quiet as K
COIN = {'BTC': 'XBTUSD', 'ETH': 'ETHUSD'}; OFF = ('r2', 'r0', 'r5', 'r10', 'r30'); SEC = dict(r0=0, r2=2, r5=5, r10=10, r30=30); D = dt.date
day = lambda T: (T + 60) // 1440; date = lambda d: Q.Z0 + dt.timedelta(days=int(d)); minute = lambda *a: int(dt.datetime(*a, tzinfo=Q.U).timestamp()) // 60 - Q.T0; D0, D1 = ((D(2027, m, d) - Q.Z0).days for m, d in ((1, 2), (6, 27)))
def rows(root, pat):
    for f in sorted(glob.glob(os.path.join(root, pat))): yield from F.read(f)
def lists(root):
    """{(銘柄, 長さ): {日: [土日の一覧ごとの、上と下の低いほうの倍率]}}"""
    P = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows(root, 'short_payouts_demo_*_wk*.csv'):
        x = num(r['payout_high']), num(r['payout_low'])
        if r['type'] == 'HIGHLOW' and r['asset'] in COIN.values() and all(x): P[(r['asset'], r['dur'])][r['day']].append(min(x))
    return P
def middle(x): return st.median(st.median(v) for v in x.values())   # 日ごとの真ん中の値の、真ん中の値
def looks(x): return [('2/1', {d: v for d, v in x.items() if d <= '2027-01-31'}), ('いま', x)]   # (ア) を見る 2 回
def enough(x): return len(x) >= 4 and all(middle(y) >= 1.85 - 1e-9 for _, y in looks(x) if len(y) >= 4)   # (ア)。どちらの回も 1.85 以上
def pay(root, coins):
    P = lists(root); seen = {os.path.basename(f)[15:23] for f in glob.glob(os.path.join(root, 'short_min_demo_*.csv'))}; mid = lambda k: middle(P[k]); early = dt.datetime.now(F.JST).date() < D(2027, 2, 1)
    for a in (COIN[c] for c in coins):
        x = P[(a, '5M')]; lack = sorted(d for d in seen if '%s-%s-%s' % (d[:4], d[4:6], d[6:]) not in x); word = 'まだ足りない(土日 4 日分から)' if len(x) < 4 else '真ん中 ' + '・'.join('%s %.3f' % (w, middle(y)) for w, y in looks(x) if len(y) >= 4) + (' → まだ決めない(見るのは 2/1 と、(イ) を数える日)' if early else ' → ○(1.85 以上)' if enough(x) else ' → ×(2/1 の回で 1.85 に届かなかった。この銘柄は、この後の値にかかわらずやめる)' if not enough(dict(looks(x)[0][1])) and len(looks(x)[0][1]) >= 4 else ' → ×((イ) をきょう数えるなら、この銘柄はやめる。きょう数えないなら、まだ決まらない)')
        print('(ア) %s 5 分の倍率(上と下の低いほう): %d 日 %s | 日ごと %s | 並べるだけ: %s%s' % (a, len(x), word, ' '.join('%s %.2f' % (d[5:], st.median(v)) for d, v in sorted(x.items())), ' '.join('%s %.2f' % (d, mid((a, d))) for d in ('3M', '1M') if P[(a, d)]), ' | ★ 分ごとの記録はあるのに倍率の一覧が無い日 ' + ' '.join(lack) if lack else ''))
    F.skipped() and print('★ 使えない行: ' + F.skipped())
def signals(src, coins):
    """取引所の 1 分足から、Q254 の決まりで A・B の土日の取引を作る。{(銘柄, 形): (分, 動きの向き, 比, 勝ち)} と、1 分ごとの値"""
    with tempfile.TemporaryDirectory() as t: Q.table(src, os.path.join(t, 'z.npz'), ','.join(coins)); Z = np.load(os.path.join(t, 'z.npz')); Z = {k: Z[k] for k in Z.files}
    R, V = {}, {}
    for c in coins:
        v = V[c] = Q.value(Z[c + '_o'], Z[c + '_c']); r = np.zeros(len(v)); g = (v[1:] >= 0) & (v[:-1] >= 0); r[1:][g] = np.abs(np.log(v[1:][g] / v[:-1][g])); s = np.r_[0.0, np.cumsum(r)]; mean = lambda T, k: (s[T - K.BACK + 1] - s[T - K.BACK + 1 - k]) / k
        for nm, (W, p, L) in list(Q.SHAPE.items())[:2]:
            T, sg, e, x = Q.trades(v, W, p, L, 0); k = ((day(T) + 1) % 7 >= 5) & (T > K.LONG + K.BACK); T, sg, e, x = T[k], sg[k], e[k], x[k]
            with np.errstate(divide='ignore', invalid='ignore'): R[(c, nm[0])] = (T, sg, mean(T, K.DAY) / mean(T, K.LONG), -sg * (x - e) >= 10**6)   # 取引所の値の勝ち = 0.01 以上
    return R, V
def lacking(v, a, b):
    """分 a〜b のうち、取引所の 1 分足が半分より少ない日(世界標準時)"""
    return [str(date(d)) for d in range(a // 1440, b // 1440 + 1) for z in [v[max(a, d * 1440):min(b, d * 1440 + 1439) + 1]] if (z >= 0).mean() < .5]
def brief(x): return ' '.join(x[:6]) + (' … %s(%d 日)' % (x[-1], len(x)) if len(x) > 6 else '')
def seconds(root, c):
    """時刻 t(秒)に出ていた値 = その秒の始まりの値。無ければ 10 秒前まで。と、置いてある最後の秒の次"""
    O = []
    for f in sorted(glob.glob(os.path.join(root, c + 'USDT-1s-*.npz'))): z = np.load(f); O.append((int(z['t0']), z['o']))
    def at(t):
        for a, o in O:
            if a <= t < a + len(o):
                for j in range(int(t) - a, max(-1, int(t) - a - 11), -1):
                    if o[j] >= 0: return int(o[j])
        return None
    return at, max((a + len(o) for a, o in O), default=0)
def broker(src, s1, root, coins, go, trial, lost=()):
    AT = {c: seconds(s1, c) for c in coins}; end = min(x[1] for x in AT.values()) // 60 - Q.T0; B = {}; off = collections.defaultdict(list); cut = collections.Counter(); after = set()
    for r in rows(root, 'short_min_demo_*.csv'):
        t = F.when(r['minute_utc']); z = num(r['clock_off_s']); a = r['asset']
        if not t or a not in [COIN[c] for c in coins]: continue
        m = int(t.timestamp()) // 60 - Q.T0; d = day(m)
        if (d + 1) % 7 < 5: continue
        if m + 6 >= end: after.add(d); continue   # 取引所の秒がまだ無い所は、数えない
        if z is not None: off[d].append(z)
        if z is None or abs(z) > 3: cut[d] += 1; continue
        if (a, m) not in B or num(r['r2']) is not None: B[(a, m)] = r
    pt = lambda a, m, k: num((B.get((a, m)) or {}).get(k)); H = lambda x: 100 * np.mean(x) if len(x) else float('nan'); full = collections.Counter(day(m) for m in {m for (a, m), r in B.items() if num(r['r2']) is not None}); days = sorted(d for d, n in full.items() if n >= 600); need = 400 if len(coins) == 2 else 200
    print('記録のある土日 %d 日・そのうち 600 分以上の日 %d 日(%s)' % (len(full), len(days), ' '.join('%s[%d 分]' % (str(date(d))[5:], full[d]) for d in sorted(full))))
    if after: print('取引所の 1 秒ごとの値がまだ無いので数えない日: ' + ' '.join(str(date(d)) for d in sorted(after)))
    print('PC の時計のずれ(秒、日ごとの真ん中・一番大きいもの): ' + ' '.join('%s %+.2f・%.2f' % (str(date(d))[5:], st.median(x), max(map(abs, x))) for d, x in sorted(off.items()))); cut and print('★ ずれが 3 秒を超えるか分からないので使わない行: ' + ' '.join('%s %d 行' % (date(d), n) for d, n in sorted(cut.items()))); F.skipped() and print('★ 使えない行: ' + F.skipped())
    if not B: print('→ まだ足りない(記録が無い)'); return
    first, last = min(m for _, m in B), max(m for _, m in B); first = int(day(first)) * 1440 - 60; R, V = signals(src, coins); hole = {c: lacking(V[c], first - K.LONG - 30, last + 5) for c in coins}; got, miss = 0, []
    X = collections.defaultdict(list)   # (形, 時点, 銘柄) → (業者の勝ち, 取引所の勝ち, 静かか, 差の 5 分の間の変わり方〔1 万分のいくつか〕)
    for c in coins:
        a = COIN[c]
        for f in 'AB':
            for m, sg, q in zip(*(x.tolist() for x in R[(c, f)][:3])):
                for k in OFF:
                    e, x = pt(a, m, k), pt(a, m + 5, k)
                    if e is None or x is None: continue
                    u, w = (AT[c][0]((Q.T0 + i) * 60 + SEC[k] - round(num(B[(a, i)]['clock_off_s']))) for i in (m, m + 5)); got += (f, k) == ('A', 'r2')   # PC の時計のずれを直して、取引所の同じ秒
                    if u is None or w is None: (f, k) == ('A', 'r2') and miss.append(m); continue
                    X[(f, k, c)].append((-sg * (x - e) > 1e-9, -sg * (w - u) >= 1, q <= K.LINE, 1e4 * ((x / w * 100 - 1) - (e / u * 100 - 1))))
    A = [y for c in coins for y in X[('A', 'r2', c)]]; each = {c: len(X[('A', 'r2', c)]) for c in coins}; P = lists(root); good = [c for c in COIN if enough(P[(COIN[c], '5M')])]; why = ['(ア) で残った銘柄(%s)と、数える銘柄(%s)が違う' % ('・'.join(good) or 'なし', '・'.join(coins))] if good != coins else []; why += ['%s の A が 100 本に届かない(%d 本)' % x for x in each.items() if x[1] < 100]
    have = {os.path.basename(f)[15:23] for f in glob.glob(os.path.join(root, 'short_min_demo_*.csv'))}; void = sorted({d for x in P.values() for d in x if d.replace('-', '') not in have and (D.fromisoformat(d) - Q.Z0).days < day(end)})   # 記録の途中のファイルは PC に残り、次の土日の始まりに届く
    if void != sorted(lost): why.append('--lost の日(%s)が、分ごとの記録が無い日(%s)と違う' % (' '.join(lost), ' '.join(void) or 'なし') if lost else '倍率の一覧はあるのに、分ごとの記録が無い日 %s(次の土日まで待っても来なければ --lost %s)' % (' '.join(void), ','.join(void)))
    if len({x[1] for x in AT.values()}) > 1: why.append('1 秒ごとの値の終わりが銘柄で違う(%s)' % ' / '.join('%s %s' % (c, dt.datetime.fromtimestamp(x[1], F.UTC).strftime('%Y-%m-%d')) for c, x in AT.items()))
    now = dt.datetime.now(F.JST).date(); late = sorted({(d.year, d.month) for d in map(date, after) if now >= (d.replace(day=1) + dt.timedelta(days=32)).replace(day=1) + dt.timedelta(days=7)}); late and why.append('もう出ているはずの月の 1 秒ごとの値が無い(%s)' % ' '.join('%d-%02d' % x for x in late)); ok = len(days) >= 12 and len(A) >= need and not any(hole.values()) and 50 * len(miss) <= got
    print('業者の値がそろう A の取引 %d 本・そのうち取引所の秒が無いもの %d 本%s・数えられるもの %d 本(%s。線は 12 日・%d 本)' % (got, len(miss), '(%s)' % ' '.join(sorted({str(date(m // 1440))[:7] for m in miss})) if miss else '', len(A), '・'.join('%s %d' % x for x in each.items()), need)); [print('★ %s の 1 分足が足りない日(世界標準時): %s' % (c, brief(h))) for c, h in hole.items() if h]
    if not ok: print('→ 数えない。' + ('取引所の材料を足してから' if any(hole.values()) or 50 * len(miss) > got else 'まだ足りない。2027-03-31 までの記録でそろわなければ「確かめられず」で終わり'))
    if why: print('→ 数えない: ' + ' / '.join(why))
    if not ok or why: return
    if not go: print('そろっている。値は出していない(--go を付けるのは 1 回だけ)'); return
    def show(nm, z): print('  %-22s %5d 本 業者 %.2f%% 取引所 %.2f%% 差 %+.2fpt 一致 %.1f%% | 静か %d 本 業者 %.2f%% 取引所 %.2f%% / 荒れ %d 本 業者 %.2f%% 取引所 %.2f%% | 差の変わり方のぶれ %.2f(1 万分の)' % (nm, len(z), H([y[0] for y in z]), H([y[1] for y in z]), H([y[0] for y in z]) - H([y[1] for y in z]), H([y[0] == y[1] for y in z]), *(v for g in (True, False) for v in (sum(y[2] == g for y in z), H([y[0] for y in z if y[2] == g]), H([y[1] for y in z if y[2] == g]))), np.std([y[3] for y in z]) if z else 0))
    with F.once('q256_broker', D(2027, 3, 1), lambda: [f for p in [os.path.join(root, 'short_min_demo_*.csv'), os.path.join(s1, '*.npz')] + [os.path.join(x, '*.zip') for x in src.split(',')] for f in sorted(glob.glob(p))], trial, made=[root]) as start:
        start(); lost and print('外した日(分ごとの記録が無くなった): ' + ' '.join(lost)); print('(イ) A を 2 秒後の値で(%s)' % '・'.join(coins)); show('全部', A)
        for c in coins: show(c, X[('A', 'r2', c)])
        print('  並べるだけ'); [show('A %s 秒後' % k[1:], [y for c in coins for y in X[('A', k, c)]]) for k in OFF[1:]]; show('B 2 秒後', [y for c in coins for y in X[('B', 'r2', c)]]); C = {}
        for lag in range(-3, 4):   # 業者の 1 分ごとの動きと、lag 分前の取引所の動き(lag が 1 以上で高ければ、業者が遅れている)
            p, q = [], []
            for c in coins:
                for (z, m) in B:
                    if z != COIN[c]: continue
                    e, x = pt(z, m, 'r0'), pt(z, m + 1, 'r0'); i = m - lag
                    if None in (e, x) or min(V[c][i], V[c][i + 1]) < 0: continue
                    p.append(np.log(x / e)); q.append(np.log(V[c][i + 1] / V[c][i]))
            C[lag] = float(np.corrcoef(p, q)[0, 1]) if len(p) > 100 else float('nan')
        print('  1 分ごとの動きの相関(業者が何分遅れているか): ' + ' '.join('%+d 分 %.3f' % x for x in C.items())); n, same, wb, we = len(A), sum(y[0] == y[1] for y in A), sum(y[0] for y in A), sum(y[1] for y in A)
        z = (10 * same >= 9 * n, 1000 * (wb - we) >= -15 * n, all(C[0] > v for k, v in C.items() if k)); print('  (a) 一致 %.1f%% %s / (b) 差 %+.2fpt %s / (c) 同じ分で一番高い %s → %s' % (100 * same / n, '○' if z[0] else '×', 100 * (wb - we) / n, '○' if z[1] else '×', '○' if z[2] else '×', '合格' if all(z) else '不合格'))
def forward(src, coins, go, trial):
    R, V = signals(src, coins); hole = {c: lacking(V[c], minute(2026, 12, 4, 22, 30), minute(2027, 6, 27, 19, 55)) for c in coins}; need, line = (600, 540) if len(coins) == 2 else (300, 550); Z = {f: [(w, q <= K.LINE) for c in coins for T, sg, q, w in zip(*(x.tolist() for x in R[(c, f)])) if D0 <= day(T) <= D1] for f in 'AB'}
    for f in 'AB': print('%s: 2027-01-02 からの土日 %d 本・うち静か %d 本(勝率は出していない)' % (f, len(Z[f]), sum(q for _, q in Z[f])))
    [print('★ %s の 1 分足が足りない日(世界標準時): %s' % (c, brief(h))) for c, h in hole.items() if h]
    if any(hole.values()): print('→ 数えない。取引所の材料を足してから'); return
    if not go: print('そろっている(%s)。--go を付けるのは、2027-06-28 から 1 回だけ' % '・'.join(coins)); return
    with F.once('q256_forward', D(2027, 6, 28), lambda: [f for x in src.split(',') for f in sorted(glob.glob(os.path.join(x, '*.zip')))], trial, made=src.split(',')[:1]) as start:
        start(); print('(ウ) 銘柄: ' + '・'.join(coins))
        for f in 'AB':
            x, y = ([w for w, q in Z[f] if q == g] for g in (True, False)); n, k = len(x), sum(x); word = '(並べるだけ)' if f == 'B' else ' → ' + ('本数が足りない(%d 本から)。確かめられず' % need if n < need else '合格' if 1000 * k >= line * n else '不合格')
            print('(ウ) %s 静か %d 本 %d 勝ち %.2f%%%s | 荒れ %d 本 %.2f%%' % (f, n, k, 100 * k / max(1, n), word, len(y), 100 * sum(y) / max(1, len(y))))
if __name__ == '__main__':
    a = sys.argv[1:]
    def take(k):
        if k not in a: return []
        i = a.index(k); v = a[i + 1].split(','); del a[i:i + 2]; return v
    named = take('--coin'); lost = sorted({str(D.fromisoformat(x)) for x in take('--lost')}); assert set(named) <= set(COIN), '--coin は BTC か ETH'; coins = [c for c in COIN if c in named] or list(COIN); go, trial = '--go' in a, '--try' in a; a = [x for x in a if x not in ('--go', '--try')]
    if a[0] == 'forward' and go and not named: sys.exit('(ウ) は、数える銘柄を --coin BTC,ETH(または片方)で書いてから')
    {'pay': lambda: pay(a[1], coins), 'broker': lambda: broker(a[1], a[2], a[3], coins, go, trial, lost), 'forward': lambda: forward(a[1], coins, go, trial)}[a[0]]()

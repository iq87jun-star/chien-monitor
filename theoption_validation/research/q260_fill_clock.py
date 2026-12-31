#!/usr/bin/env python3
"""Q260(診断): ザオプションの建値は、注文を受けた時刻の値か、返事が来る頃(約 1 秒後)の値か。実口座とお試しで同じか。登録文面(ideas.csv の Q260)どおり。
使い方: python3 -I -B q260_fill_clock.py <ティックの置き場> … [--skip <先に見た件の番号の一覧(非公開の JSON)。[建てか判定, 実口座かお試し, 番号] の並び>] --trades <取引の一覧(非公開の CSV。名前に demo があればお試し)> …
金額の列は読まない。値 = Deriv の公開のティック(その時刻か直前の最後のティック)。単位は pip、+ が買い手に不利"""
import sys, csv, json, glob, os, bisect, random, collections, datetime as dt, statistics as st
A = sys.argv[1:]; i = A.index('--trades'); FILES = A[i + 1:]; head = A[:i]; j = head.index('--skip') if '--skip' in head else len(head); TICKS = head[:j]; SKIP = {tuple(x) for f in head[j + 1:] for x in json.load(open(f, encoding='utf-8'))}
ep = lambda s: (lambda d: (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).timestamp())(dt.datetime.fromisoformat(s.strip().replace('Z', '+00:00'))); PIP = lambda p: .01 if p.endswith('JPY') else .0001
def load(ds):
    T = collections.defaultdict(list)
    for d in ds:
        for f in sorted(glob.glob(os.path.join(d, 'frx*.jsonl'))):
            for l in open(f):
                o = json.loads(l)
                if o['times']: T[o['s'][3:]].append((o['times'], [float(x) for x in o['prices']]))
    return T
def at(T, p, t):
    for w in T[p]:
        if w[0][0] <= t <= w[0][-1] + 5: return w[1][bisect.bisect_right(w[0], t) - 1]
ok = lambda T, p, t: at(T, p, t - 4) is not None and at(T, p, t + 4) is not None
N = load(TICKS); X = [k / 2 for k in range(-6, 9)]; R = {}; gone = collections.Counter()
for f in FILES:
    src = 'お試し' if 'demo' in os.path.basename(f) else '実口座'
    for r in csv.DictReader(open(f, encoding='utf-8-sig')):
        if r['expiration_strike']: R[src, r['trade_action_id']] = (r['asset'], 1 if r['selection'].upper().startswith('H') else -1, ep(r['start_time']), float(r['strike']), ep(r['expiration_time']), float(r['expiration_strike']))
E, J = [], []
for (src, num), (p, s, t, k, u, v) in R.items():
    for lab, L, z, val in (('建て', E, t, k), ('判定', J, u, v)):
        if (lab, src, num) in SKIP: gone[lab, src, '先に見た'] += 1
        elif not ok(N, p, z): gone[lab, src, '値が無い'] += 1
        else: L.append((src, p, s, z, val, dt.datetime.fromtimestamp(z, dt.timezone.utc).date()))
print('取引 %d 件(%s)' % (len(R), dict(collections.Counter(k[0] for k in R)))); print('外した件:', '、'.join('%s・%s・%s %d' % (*k, v) for k, v in sorted(gone.items())) or 'なし')
mean = lambda v: sum(v) / len(v)
def boot(L, f, n=5000):   # 日ごとのかたまりの取り直し
    G = collections.defaultdict(list); [G[r[5]].append(r) for r in L]; K = sorted(G); rnd = random.Random(260); o = []
    for _ in range(n):
        try: o.append(f([r for k in rnd.choices(K, k=len(K)) for r in G[k]]))
        except ZeroDivisionError: pass
    o.sort(); return o[int(.025 * len(o))], o[int(.975 * len(o))], len(K)
def table(nm, L):
    if not L: return
    o = []; print('\n%s: %d 件' % (nm, len(L)))
    for x in X: v = [abs(r[4] - at(N, r[1], r[3] + x)) / PIP(r[1]) for r in L]; o.append((mean(v), st.median(v), x))
    print('  ずらす秒  ' + ' '.join('%+5.1f' % x for _, _, x in o)); print('  差の平均  ' + ' '.join('%5.2f' % m for m, _, _ in o)); print('  真ん中    ' + ' '.join('%5.2f' % m for _, m, _ in o)); print('  平均がいちばん小さい: %+.1f 秒' % min(o)[2])
def slope(L): a = [((at(N, r[1], r[3] + 1.2) - at(N, r[1], r[3])) / PIP(r[1]), (r[4] - at(N, r[1], r[3])) / PIP(r[1])) for r in L]; return sum(u * v for u, v in a) / sum(u * u for u, v in a)
def near(L): q = [(abs(r[4] - at(N, r[1], r[3] + 1.2)) / PIP(r[1]), abs(r[4] - at(N, r[1], r[3])) / PIP(r[1])) for r in L if abs(at(N, r[1], r[3] + 1.2) - at(N, r[1], r[3])) / PIP(r[1]) >= .2 - 1e-9]; return sum(a < b - 1e-9 for a, b in q), sum(b < a - 1e-9 for a, b in q), len(q)
dis = lambda r: r[2] * (r[4] - at(N, r[1], r[3] + 1.2)) / PIP(r[1]); jdis = lambda r: -r[2] * (r[4] - at(N, r[1], r[3])) / PIP(r[1])
for nm, L in (('建値、全部', E), ('建値、実口座', [r for r in E if r[0] == '実口座']), ('建値、お試し', [r for r in E if r[0] == 'お試し'])):
    table(nm, L)
    if L: b = slope(L); lo, hi, n = boot(L, slope); a, c, q = near(L); print('  傾き b = %.2f(95%% %.2f〜%.2f、%d 日)| 1.2 秒で 0.2 pip 以上動いた %d 件のうち、建値が 1.2 秒後に近い %d・注文の時刻に近い %d・同じ %d(%.0f%%)' % (b, lo, hi, n, q, a, c, q - a - c, 100 * a / q if q else 0))
print('\n不利(+ が買い手に不利)')
for nm, L, f in (('建て(1.2 秒後の値と比べて)', E, dis), ('判定(同じ秒の値と比べて)', J, jdis)):
    for cut in (False, True):
        q = [r for r in L if not cut or abs(f(r)) <= 1]; o = []
        for src in ('実口座', 'お試し'):
            z = [r for r in q if r[0] == src]
            if z: lo, hi, n = boot(z, lambda y: mean([f(r) for r in y])); o.append('%s %+.3f(95%% %+.3f〜%+.3f、%d 件 %d 日)' % (src, mean([f(r) for r in z]), lo, hi, len(z), n))
        if len(o) == 2: g = lambda y: mean([f(r) for r in y if r[0] == '実口座']) - mean([f(r) for r in y if r[0] == 'お試し']); lo, hi, n = boot(q, g); o.append('差 %+.3f(%+.3f〜%+.3f)' % (g(q), lo, hi))
        print('  %s%s: %s' % (nm, '、差が 1 pip を超える %d 件を除く' % (len(L) - len(q)) if cut else '', ' | '.join(o)))
table('判定の値、全部', J)

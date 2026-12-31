#!/usr/bin/env python3
"""Q259(診断): 実口座の「値が動いた」(コード 213)の断り方は、買い手に有利に動いた時へ片寄っているか。片寄っているなら、買えた分の勝率はどこまで下がるか。登録文面(ideas.csv の Q259)どおり。
使い方: python3 -I -B q259_refusal_bias.py <実口座の注文の一覧(非公開の json。1 件 = day・leg・pair・s〔上 +1 / 下 −1〕・t〔送った時刻、UTC の秒〕・ok・src)> <data/q239_rounds.csv> <ティックの置き場(仲値の日。deriv/tick_fetch2.py の出力)> [ほかの置き場 …]
値は Deriv の公開のティック(約 1 秒ごと)。ある時刻の値 = その時刻か直前の最後のティック。+ が買い手に有利な動き。単位は pip"""
import sys, csv, json, math, bisect, random, collections, glob, os, datetime as dt
ARG = sys.argv[1:]; T = collections.defaultdict(list); PIP = lambda p: .01 if p.endswith('JPY') else .0001; UTC = dt.timezone.utc
for d in ARG[2:]:
    for f in sorted(glob.glob(os.path.join(d, 'frx*.jsonl'))):
        for l in open(f):
            o = json.loads(l)
            if o['times']: T[o['s'][3:]].append((o['times'], [float(x) for x in o['prices']]))
def win(p, t): return next((w for w in T[p] if w[0][0] <= t <= w[0][-1] + 20), None)
def at(p, t): w = win(p, t); i = bisect.bisect_right(w[0], t) - 1; assert i >= 0 and t - w[0][i] <= 20, (p, t); return w[1][i]
def path(p, a, b): w = win(p, a); return [w[1][max(bisect.bisect_right(w[0], a) - 1, 0)]] + w[1][bisect.bisect_right(w[0], a):bisect.bisect_right(w[0], b)]   # a の時の値と、その後 b までのティック
def F(o, k): return round(o['s'] * (at(o['pair'], o['t'] + k) - at(o['pair'], o['t'])) / PIP(o['pair']), 3)
def B(o): return round(o['s'] * (at(o['pair'], o['t']) - at(o['pair'], o['t'] - 5)) / PIP(o['pair']), 3)
def width(p, t): v = path(p, t - 5, t); return round((max(v) - min(v)) / PIP(p), 3)
def ahead(p, t, s, k): v = path(p, t, t + k); return round(max(s * (x - v[0]) for x in v) / PIP(p), 3)   # 送った後 k 秒の間に、いちばん有利へ動いた幅
RULES = {('値幅', 0, d): (lambda p, t, s, d=d: width(p, t) >= d) for d in (.3, .5, 1.)}
for k in (1, 2, 3):
    for d in (.1, .3, .5):
        RULES['有利', k, d] = lambda p, t, s, k=k, d=d: ahead(p, t, s, k) >= d; RULES['不利', k, d] = lambda p, t, s, k=k, d=d: ahead(p, t, -s, k) >= d; RULES['両方', k, d] = lambda p, t, s, k=k, d=d: max(ahead(p, t, s, k), ahead(p, t, -s, k)) >= d
ll = lambda n, r: 0. if r in (0, n) else r * math.log(r / n) + (n - r) * math.log(1 - r / n)   # n 回のうち r 回が断られた時の対数尤度(割合は同じ回から)
def fit(X, rule):
    n1 = r1 = n0 = r0 = 0
    for o in X:
        if RULES[rule](o['pair'], o['t'], o['s']): n1 += 1; r1 += not o['ok']
        else: n0 += 1; r0 += not o['ok']
    return ll(n1, r1) + ll(n0, r0), (n1, r1), (n0, r0)
name = lambda r: '%s%s %.1f pip 以上' % (r[0], '' if r[0] == '値幅' else ' %d 秒の間に' % r[1], r[2])
def test(X, nm, draws=20000):
    mean = lambda v: sum(v) / len(v); print('\n== %s: %d 回(断られた %d・通った %d)、日と脚のかたまり %d' % (nm, len(X), sum(not o['ok'] for o in X), sum(o['ok'] for o in X), len({(o['day'], o['leg']) for o in X})))
    G = collections.defaultdict(list); [G[o['day'], o['leg']].append(o) for o in X]; G = list(G.values())
    for lab, f in (('F(1)', lambda o: F(o, 1)), ('F(2)', lambda o: F(o, 2)), ('F(3)', lambda o: F(o, 3)), ('B(前の 5 秒)', B)):
        V = [[(f(o), o['ok']) for o in g] for g in G]; no = [v for g in V for v, k in g if not k]; ok = [v for g in V for v, k in g if k]; D = mean(no) - mean(ok); rnd = random.Random(259); a = b = 0; nn, nk = len(no), len(ok)
        for _ in range(draws):   # a = 向きの入れ替え(かたまりごとに s を裏返す)、b = かたまりの中で、断られた・通ったの札を入れ替える
            x = y = 0.
            for g in V:
                e = rnd.random() < .5; q = [k for v, k in g]; h = q[:]; rnd.shuffle(h)
                for (v, k), z in zip(g, h): x += (-v if e else v) * (1 / nn if not k else -1 / nk); y += v * (1 / nn if not z else -1 / nk)
            a += x >= D - 1e-12; b += y >= D - 1e-12
        print('  %-10s 断られた回 %+.2f・通った回 %+.2f・差 %+.2f pip | 偶然でこれ以上になる確率: 向きの入れ替え %.1f%%・札の入れ替え %.1f%%' % (lab, mean(no), mean(ok), D, 100 * a / draws, 100 * b / draws))
    q = [(B(o), o['ok']) for o in X if width(o['pair'], o['t']) >= .5]
    for lab, c in (('+(買う向き)', lambda v: v > 0), ('−(逆向き)', lambda v: v < 0), ('0', lambda v: v == 0)): z = [k for v, k in q if c(v)]; print('  値幅 0.5 pip 以上の %d 回のうち、前の 5 秒が %s: %d 回、断られた %d(%s)' % (len(q), lab, len(z), sum(not k for k in z), '%.0f%%' % (100 * sum(not k for k in z) / len(z)) if z else '-'))
    R = sorted(((fit(X, r), r) for r in RULES), key=lambda x: -x[0][0]); print('  当てはまり(対数尤度。決まり無し = %.2f)' % ll(len(X), sum(not o['ok'] for o in X)))
    best = {}
    for (v, a, b), r in R: best.setdefault(r[0], (v, r, a, b))
    for f, (v, r, a, b) in sorted(best.items(), key=lambda x: -x[1][0]): print('    %-28s %.2f  当てはまる時 %d/%d・当てはまらない時 %d/%d が断られた' % (name(r), v, a[1], a[0], b[1], b[0]))
    return best
X = json.load(open(ARG[0])); no = [o for o in X if not (win(o['pair'], o['t'] - 5) and win(o['pair'], o['t'] + 3))]; X = [o for o in X if o not in no]; print('値が無くて外した回: %d(%s)' % (len(no), '、'.join('%s %s %s' % (o['day'], o['leg'], '通った' if o['ok'] else '断られた') for o in no)))
bf = test([o for o in X if o['src'] == '仲値'], '仲値の 6 日'); test(X, '全部の回'); test([o for o in X if o['src'] != '仲値'], '仲値のほか(登録には無い内訳)')
# 決まりの下で、59 日・165 本を買った時(乱数は使わず、分かれ道を確率のまま全部たどる)
P3 = ('USDJPY', 'EURJPY', 'GBPJPY'); GAP, LAT = 1200, .9; DAY = collections.OrderedDict()
for r in csv.DictReader(open(ARG[1], encoding='utf-8')):
    z = int(dt.datetime.fromisoformat(r['day'] + 'T00:55:00+00:00').timestamp()); w = win(r['pair'], z)
    if w and len(w[0]) >= 200: DAY.setdefault((r['day'], z), []).append(r['pair'])
NOW = {k: [p for p in P3 if win(p, k[1]) and len(win(p, k[1])[0]) >= 200] for k in DAY}   # いまの仲値は、足す脚の予定に関係なく毎回 5 本。値のある通貨だけ勝敗を数える
allr = sum(o['src'] == '仲値' and not o['ok'] for o in X) / sum(o['src'] == '仲値' for o in X)   # 値の無い 2 通貨の断られる割合 = 仲値の回の全体
def run(how, rule, hi, lo, n, C={}):
    """how = いまだけ / 手前(9:54:40 から 9:54:52 の手前まで)/ 加わる(9:54:44.8 から出し、いまの 5 本が 9:54:52 に加わる。短い脚は 9:55:10 まで)。戻り値 = 足す脚の (予定, 買えた, 勝ち)・いまの脚の (予定, 買えた, 勝ち)"""
    a = [0., 0., 0.]; b = [0., 0., 0.]; start, stop = {'いまだけ': (-8000, -99999), '手前': (-20000, -8001), '加わる': (-15200, 10000)}[how]
    for (d, z), ps in DAY.items():
        S = tuple(('短', p) for p in ps) if how != 'いまだけ' else (); N = tuple(('今', p) for p in NOW[d, z] + ['CHFJPY', 'CADJPY']); a[0] += len(S); b[0] += len(NOW[d, z]); st = {(how == 'いまだけ', N if how == 'いまだけ' else S): 1.}; t = start
        while t <= 30000:
            new = collections.defaultdict(float)
            for (full, q), w in st.items():
                q = tuple(o for o in q if o[0] == '今' or t <= stop)
                if not full and t >= -8000: full, q = True, q + N
                if not q: new[full, ()] += w; continue
                k = q[0]; u = z + t / 1000
                if k[1] in P3:
                    c = (rule, d, k[1], t)
                    if c not in C: C[c] = RULES[rule](k[1], u, -1) if rule else False
                    r = hi if C[c] else lo
                else: r = allr
                f = w * (1 - r)
                if f: new[full, q[1:]] += f
                if r: new[full, q[1:] + (k,)] += w * r
                if k[1] in P3 and f: e = at(k[1], u + LAT); x = at(k[1], u + LAT + n * 60 if k[0] == '短' else z + 600); h = a if k[0] == '短' else b; h[1] += f; h[2] += f * (round((e - x) / PIP(k[1]), 3) >= .1)
            st = new; t += GAP
    return a, b
print('\n== 決まりの下で、直近 1 年の %d 日・%d 本を買った時(1 分の線 55.3%%・3 分の線 55.8%%。下がり方の線は 5.9pt・7.2pt)' % (len(DAY), sum(map(len, DAY.values()))))
full = {(h, n): run(h, None, 0., 0., n) for h in ('手前', '加わる') for n in (1, 3)}; now = run('いまだけ', None, 0., 0., 1)[1]
print('断られない時: ' + ' / '.join('%s %d 分 %.1f%%' % (h, n, 100 * a[2] / a[1]) for (h, n), (a, b) in full.items()) + ' / いまの仲値 %.1f%%' % (100 * now[2] / now[1]))
def show(rule, hi, lo, nm):
    o = []
    for h in ('手前', '加わる'):
        for n in (1, 3): a, b = run(h, rule, hi, lo, n); g = full[h, n][0]; o.append('%s %d 分 買えた %.0f%%・勝率 %.1f%%(%+.1f)' % (h, n, 100 * a[1] / a[0], 100 * a[2] / a[1], 100 * a[2] / a[1] - 100 * g[2] / g[1]))
    b = run('いまだけ', rule, hi, lo, 1)[1]; print('  %-44s %s | いまの仲値 買えた %.0f%%・勝率 %.1f%%(%+.1f)' % (nm, ' / '.join(o), 100 * b[1] / b[0], 100 * b[2] / b[1], 100 * b[2] / b[1] - 100 * now[2] / now[1]))
show(None, allr, allr, '片寄り無し、いつも同じ割合で断る(登録の外)')
for f in ('値幅', '両方', '有利', '不利'): v, r, a, b = bf[f]; show(r, a[1] / a[0] if a[0] else allr, b[1] / b[0] if b[0] else allr, name(r) + '(実際の割合)')
for k in (1, 2, 3):
    for d in (.1, .5): show(('有利', k, d), 1., 0., name(('有利', k, d)) + 'なら必ず断る')

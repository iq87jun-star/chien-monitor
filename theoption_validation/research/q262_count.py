#!/usr/bin/env python3
"""Q262 の 3 段目: 型の答えから「買う回」を選んで数える。登録文面(ideas.csv の Q262)どおり、計算は 1 回。
買う回 = |答え − 50%| が、同じ型の列(甲か乙 × 長さ。通貨はまとめて)の直前 60 日(区切りの日で、その日より前だけ)の答えの上位 1% の点以上の時、答えの向き。知っている時刻(日本 9:45〜10:06・8:50〜9:06、ロンドン 15:40〜16:10)の回は、線の計算には入れ、買う回には数えない。
直前 60 日の答えは、前の年の型が先の年に出した答えをそのまま使う(1 年目の最初の 60 日だけは、その年の型が前の年の終わりに出した答え)。勝ち = 買った向きに 0.1 pip(乙は 0.01)以上。
使い方: python -I -B q262_count.py <q262_table.py の出力> <q262_fit.py の出力> <Deriv の足のフォルダー(使わない時は -)> <出力 txt>   (答えのある年・長さだけを数える)"""
import sys, os, re, gzip, json, glob, datetime as dt
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from q250_burst import FX, CR, Z0, be
D = dt.date; ND = (D(2027, 1, 1) - Z0).days + 2; dn = lambda *a: (D(*a) - Z0).days; END = {'fx': dn(2026, 12, 22), 'cr': dn(2026, 12, 1)}; W3 = {'fx': dn(2023, 12, 22), 'cr': dn(2023, 12, 1)}; W1 = {'fx': dn(2025, 12, 22), 'cr': dn(2025, 12, 1)}; NEED = {'fx': 7, 'cr': 5}
KN = {'fx': '甲(為替 7)', 'cr': '乙(BTC・ETH)'}; PCT = (97, 99, 99.7); KW = {1: '日本 9:45〜10:06', 2: '日本 8:50〜9:06', 3: 'ロンドン 15:40〜16:10'}; year = np.array([(Z0 + dt.timedelta(days=i)).year for i in range(ND)])
def S(w, b, d):
    """(回数, 勝ち, 勝率%, 分岐%, 日ごとにまとめた z〔分岐に対して〕)"""
    n = len(w)
    if not n: return 0, 0, float('nan'), float('nan'), float('nan')
    v = np.bincount(d, w - b, minlength=ND); q = float((v * v).sum()); return n, int(w.sum()), 100 * float(w.mean()), 100 * float(b.mean()), float(v.sum() / q ** .5) if q else float('nan')
def load(kind, tab, ans, L):
    P = FX if kind == 'fx' else CR; ys = sorted(int(m[1]) for m in (re.fullmatch(r'%s_(\d{4})_%d\.npz' % (kind, L), f) for f in os.listdir(ans)) if m); C = {}; R = {}; imp = []
    M = {p: {k: v[k] for k in ('t', 'day', 'e', 'x%d' % L, 'd0', 'd%d' % L, 'w1', 'kw', 'A', 'jm', 'src', 'u')} for p in P for v in [np.load(os.path.join(tab, p + '_m.npz'))]}
    for y in ys:
        Q = np.load(os.path.join(ans, '%s_%d_%d.npz' % (kind, y, L))); imp.append((Q['gain'] / Q['gain'].sum(), Q['split'] / Q['split'].sum()))
        for i, p in enumerate(P):
            a, b = Q['i_' + p]; m = M[p]; d = m['day'][a:b].astype(np.int64); g = d < END[kind]; c = dict(p=Q['p_' + p].astype(float), day=d, sy=np.full(b - a, i), mdl=np.full(b - a, y), pre=d < dn(y, 1, 1), **{k: m[k][a:b] for k in ('t', 'e', 'd0', 'w1', 'kw', 'A', 'jm', 'src')}, x=m['x%d' % L][a:b], dl=m['d%d' % L][a:b]); [C.setdefault(k, []).append(v[g]) for k, v in c.items()]
    C = {k: np.concatenate(v) for k, v in C.items()}; C['a'] = np.abs(C['p'] - .5); C['s'] = np.sign(C['p'] - .5).astype(np.int64); C['u'] = int(M[P[0]]['u']); C['be'] = np.array([be(p, L) for p in P])[C['sy']]; return P, ys, C, imp
def line(day, a, days, back=None):
    """区切りの日ごとに、その前の 60 日の答えの上位 3%・1%・0.3% の点(back = 60 日の代わりに、答えのある日の数)"""
    o = np.argsort(day, kind='stable'); d, a = day[o], a[o]; R = np.full((3, ND), np.inf); have = np.unique(d)
    for y in days:
        lo = y - 60 if back is None else (have[max(0, np.searchsorted(have, y) - back)]); i, j = np.searchsorted(d, (lo, y))
        if j > i: R[:, y] = np.percentile(a[i:j], PCT)
    return R
def deriv(root, p):
    """公開の 1 分足の始値(買値 + 売値の整数にそろえる)を、2012-01-01 からの分の配列に"""
    K = 1000 if p.endswith('JPY') else 100000; o = np.full((ND + 1) * 1440, -1, np.int64); e0 = int(dt.datetime(2012, 1, 1, tzinfo=dt.timezone.utc).timestamp()) // 60; n = 0
    for f in sorted(glob.glob(os.path.join(root, 'frx' + p, '*.json.gz'))):
        n += 1
        for k in json.load(gzip.open(f, 'rt')): o[k['epoch'] // 60 - e0] = 2 * round(float(k['open']) * K)
    return o, n
def main(tab, ans, der, out):
    P_ = []; pr = lambda *a: P_.append(' '.join(map(str, a))); fm = lambda r: '%.2f%%(%d/%d)' % (r[2], r[1], r[0]) if r[0] else '—(0)'; DV = {}; SUM = []; JS = {}
    for kind in ('fx', 'cr'):
        nf = os.path.join(tab, 'names_%s.txt' % kind); names = open(nf, encoding='utf-8').read().split() if os.path.exists(nf) else []
        for L in (1, 3, 5):
            if not glob.glob(os.path.join(ans, '%s_*_%d.npz' % (kind, L))): continue
            P, ys, C, imp = load(kind, tab, ans, L); u = C['u']; oos = ~C['pre']; days = np.unique(C['day'][oos]); C['w'] = (C['s'] * (C['x'].astype(np.int64) - C['e']) >= u).astype(float); C['tie'] = np.abs(C['x'].astype(np.int64) - C['e']) < u; C['w2'] = (C['s'] * (C['dl'].astype(np.int64) - C['d0']) >= u).astype(float); late = (C['d0'] >= 0) & (C['dl'] >= 0) & ~C['w1']; read = oos & (C['x'] >= 0) & (C['s'] != 0); first = C['mdl'] == ys[0]
            chain = oos | (C['pre'] & first); TH = line(C['day'][chain], C['a'][chain], days); T = lambda k: S(C['w'][k], C['be'][k], C['day'][k]); T2 = lambda k: S(C['w2'][k[late[k]]], C['be'][k[late[k]]], C['day'][k[late[k]]])
            pick = lambda th, q=1: np.flatnonzero(read & (C['a'] >= th[q][C['day']])); al = pick(TH); k = al[C['kw'][al] == 0]; r = T(k); r2 = T2(k); d = C['day'][k]; yr = {y: T(k[year[d] == y]) for y in ys}; y2 = {y: T2(k[year[d] == y]) for y in ys}; r3, r1 = T(k[d >= W3[kind]]), T(k[d >= W1[kind]]); ok = sum(v[0] > 0 and v[2] >= v[3] for v in yr.values()); f = None
            if kind == 'fx' and 2026 in ys and der != '-':
                j = k[year[d] == 2026]; a = b = own = own_a = own_b = same = 0; N_ = len(j); miss = {}
                for i, p in enumerate(P):
                    q = j[C['sy'][j] == i]
                    if p not in DV: DV[p] = deriv(der, p)
                    o, nd = DV[p]; t = C['t'][q].astype(np.int64); g = (o[t] >= 0) & (o[t + L] >= 0); wd = C['s'][q] * (o[t + L] - o[t]) >= 2; wf = C['w'][q] > 0; own_ = g & (C['src'][q] == 1); a += int((wf & g).sum()); b += int((wd & g).sum()); own += int(own_.sum()); own_a += int((wf & own_).sum()); own_b += int((wd & own_).sum()); same += int(((wd == wf) & own_).sum()); miss[p] = '%d/%d' % (int(g.sum()), len(q)); f = [f[0] + int(g.sum())] if f else [int(g.sum())]
                f = dict(n=N_, judged=f[0], tab=100 * a / max(1, f[0]), der=100 * b / max(1, f[0]), own=own, own_tab=100 * own_a / max(1, own), own_der=100 * own_b / max(1, own), same=100 * same / max(1, own), by=miss)
            A = dict(a=r[2] >= r[3] + 3 and r[0] >= 2000, b=r[4] >= 4, c=ok >= NEED[kind], d=r3[2] >= r3[3] + 1 and r1[2] >= r1[3], e=r2[2] >= r2[3] + 1)
            if f: A['f'] = abs(f['tab'] - f['der']) <= 1.5
            ver = '合格(仮)' if all(A.values()) and (kind == 'cr' or f) else '惜しい' if r[2] >= r[3] + 2 and r[4] >= 3 else '不合格'; nm = '%s %d 分' % (KN[kind], L); SUM.append('%s: %s、分岐 %.2f%%(差 %+.2fpt)、z %.2f、分岐以上の年 %d/%d、直近 3 年 %s、直近 12 か月 %s、1 分遅れ %s(差 %+.2fpt)%s → %s → %s' % (nm, fm(r), r[3], r[2] - r[3], r[4], ok, len(ys), fm(r3), fm(r1), fm(r2), r2[2] - r2[3], '、2026 年の判定し直し %.2f → %.2f%%(%d/%d 回)' % (f['tab'], f['der'], f['judged'], f['n']) if f else '', ' '.join('(%s)%s' % (x, '○' if v else '×') for x, v in A.items()), ver))
            JS[nm] = dict(all=r, late=r2, y3=r3, y1=r1, years=yr, years_late=y2, crit={x: bool(v) for x, v in A.items()}, deriv=f, verdict=ver)
            pr('=' * 8, SUM[-1]); w = C['w'][k]; pr('  数えた時刻 %d(知っている時刻の外で上位 1%% に入った回 %d、同値 %.1f%%、同値を除いた勝率 %.2f%%)、買った日 %d 日、上へ %s・下へ %s、型の見込み %.2f%%' % (int(read.sum()), len(k), 100 * C['tie'][k].mean(), 100 * w.sum() / max(1, (~C['tie'][k]).sum()), len(np.unique(d)), fm(T(k[C['s'][k] > 0])), fm(T(k[C['s'][k] < 0])), 100 * (.5 + C['a'][k].mean())))
            if kind == 'cr': pr('  1.80 倍(分岐 55.56%%)との差 %+.2fpt → + 3pt を%s' % (r[2] - 100 / 1.8, '超える' if r[2] >= 100 / 1.8 + 3 else '超えない'))
            pr('  年ごと(1 分遅れ): ' + ' / '.join('%d %s(%.2f)' % (y, fm(yr[y]), y2[y][2]) for y in ys) + ' | 1 分遅れの直近 3 年 %s、直近 12 か月 %s' % (fm(T2(k[d >= W3[kind]])), fm(T2(k[d >= W1[kind]])))); pr('  銘柄ごと: ' + ' / '.join('%s %s' % (p, fm(T(k[C['sy'][k] == i]))) for i, p in enumerate(P)))
            h = (C['jm'][k] // 60 - 8) % 24; pr('  時刻ごと(JST): ' + ' / '.join('%d時 %s' % (x + 8, fm(T(k[h == x]))) for x in range(21)))
            for q, x in ((0, '上位 3%'), (2, '上位 0.3%')): j = pick(TH, q); j = j[C['kw'][j] == 0]; z = C['day'][j]; v = T(j); pr('  %s: %s(差 %+.2fpt、z %.2f)、直近 3 年 %s、直近 12 か月 %s、1 分遅れ %s、年 %s' % (x, fm(v), v[2] - v[3], v[4], fm(T(j[z >= W3[kind]])), fm(T(j[z >= W1[kind]])), fm(T2(j)), ' '.join('%.1f' % T(j[year[z] == y])[2] for y in ys)))
            j = al[C['kw'][al] > 0]; pr('  知っている時刻の中(上位 1%%): %s、z %.2f | ' % (fm(T(j)), T(j)[4]) + ' / '.join('%s %s' % (x, fm(T(j[C['kw'][j] == i]))) for i, x in KW.items()) + ' | 線を超えた回のうち知っている時刻 %.1f%%(全部の時刻では %.1f%%)' % (100 * len(j) / max(1, len(al)), 100 * (C['kw'][read] > 0).mean()))
            m = C['A'][k] == C['s'][k]; m2 = C['A'][k] == -C['s'][k]; v, v2, v3 = T(k[m]), T(k[~m]), T(k[m2]); z = d >= W3[kind]; pr('  直前 15 分の大きい動きの戻り(Q254 の A)と重なる回 %.1f%%: %s(直近 3 年 %s)| 重ならない回: %s(差 %+.2fpt、z %.2f、直近 3 年 %s、1 分遅れ %s)| うち大きい動きの続く側 %s | A の側が起きている時刻は全体の %.1f%%' % (100 * m.mean(), fm(v), fm(T(k[m & z])), fm(v2), v2[2] - v2[3], v2[4], fm(T(k[~m & z])), fm(T2(k[~m])), fm(v3), 100 * (C['A'][read] != 0).mean()))
            j = np.flatnonzero(read & (C['kw'] == 0) & (C['A'] != 0)); v = S((C['A'][j] * (C['x'][j].astype(np.int64) - C['e'][j]) >= u).astype(float), C['be'][j], C['day'][j]); pr('  (参考)同じ時刻・同じ年で A の戻る側を全部買うと %s' % fm(v))
            j = np.flatnonzero(read & (C['kw'] == 0)); pr('  (参考)答えの向きに全部の時刻で買うと %s、同値 %.1f%%' % (fm(T(j)), 100 * C['tie'][j].mean()))
            g, s = np.mean([x[0] for x in imp], 0), np.mean([x[1] for x in imp], 0); pr('  効きの大きい手がかり 15(利得の割合 / 分けた回数の割合): ' + '、'.join('%s %.1f/%.1f%%' % (names[i], 100 * g[i], 100 * s[i]) for i in np.argsort(-g)[:15])); pr('  分けた回数の多い 15: ' + '、'.join('%s %.1f%%' % (names[i], 100 * s[i]) for i in np.argsort(-s)[:15]))
            if f: pr('  2026 年の %d 回を Deriv の公開の 1 分足で判定し直し: 数えられた %d 回(通貨ごと %s)で、表 %.2f%% → Deriv %.2f%%(差 %+.2fpt)。FXCM の足がある日だけ %d 回: %.2f → %.2f%%、勝ち負けの一致 %.1f%%' % (f['n'], f['judged'], ' '.join('%s %s' % x for x in f['by'].items()), f['tab'], f['der'], f['der'] - f['tab'], f['own'], f['own_tab'], f['own_der'], f['same']))
            # 文面の読み方を替えた時(線の決め方だけ。型は同じ)
            RD = {}; X = lambda th: (lambda j: j[C['kw'][j] == 0])(pick(th)); same = np.full((3, ND), np.inf)
            for y in ys: g = C['mdl'] == y; q = np.unique(C['day'][g & oos]); same[:, q] = line(C['day'][g], C['a'][g], q)[:, q]
            RD['60 日を、その年の型だけの答えで(年の初めは学んだ年の答え)'] = X(same); RD['1 年目の最初の 60 日は買わない'] = k[d >= dn(ys[0], 1, 1) + 60]; g = chain & (C['kw'] == 0); RD['線の計算からも知っている時刻を外す'] = X(line(C['day'][g], C['a'][g], days)); RD['直前 60 日を、答えのある日で 60 日'] = X(line(C['day'][chain], C['a'][chain], days, 60)); W_ = []
            for i in range(len(P)): g = chain & (C['sy'] == i); th = line(C['day'][g], C['a'][g], days); j = X(th); W_.append(j[C['sy'][j] == i])
            RD['銘柄ごとに上位 1%'] = np.concatenate(W_)
            pr('  読み方を替えた時: ' + ' / '.join('%s %s(差 %+.2fpt、z %.2f、1 分遅れ %+.2fpt)' % (x, fm(T(j)), T(j)[2] - T(j)[3], T(j)[4], T2(j)[2] - T2(j)[3]) for x, j in RD.items())); JS[nm]['readings'] = {x: T(j) for x, j in RD.items()}
            np.savez_compressed(out[:-4] + '_picks_%s_%d.npz' % (kind, L), **{x: C[x][al] for x in ('t', 'day', 'sy', 'p', 's', 'e', 'x', 'd0', 'dl', 'w1', 'kw', 'A', 'src', 'w')})
    t = '\n'.join(['== まとめ'] + SUM + [''] + P_); print(t); open(out, 'w', encoding='utf-8').write(t + '\n'); json.dump(JS, open(out[:-4] + '.json', 'w', encoding='utf-8'), ensure_ascii=False)
if __name__ == '__main__': main(*sys.argv[1:5])

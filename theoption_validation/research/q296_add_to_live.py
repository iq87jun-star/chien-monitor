#!/usr/bin/env python3
"""Q296 の続き(登録文の「合格した後」): 確かめを通った形を、いまの本番の全部に足した時の 1 年の利益と最大の落ち込みを、2 つの期間で比べる(P24)。発注・設定には触らない。
登録の文に額と期間の終わりを書いていなかったので、結果を見る前にここで決める: 判定は Q294 と同じ「1 日に、仲値の 1 本の半分の額」。4 分の 1 と 1 本の額は並べるだけ。期間は 2017-08-18〜2021-12-30 と 2022-01-01〜2026-08-28(本番の全部の脚の値がそろう終わり)。
判定(登録どおり): 2 つの期間の両方で「利益 ÷ 落ち込み」がいまのまま以上 → お試し口座の候補として持ち主に出す。どちらかで下がる → 記録だけ。
使い方: python3 -I -B q296_add_to_live.py <2003〜2011 年の表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所> <cr2.npz> <一覧.csv> <2 段目の結果>"""
import sys, os, csv, datetime as dt
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, q293_old_candidates as C, q296_crypto22 as X
D = dt.date
def main():
    tab, F, res = sys.argv[6], sys.argv[7], open(sys.argv[8], encoding='utf-8').read().splitlines(); ok = {l.split(' | ')[0].strip() for l in res if l.endswith('合格(仮)')}; Q = [x for x in csv.DictReader(open(F, encoding='utf-8')) if x['name'] in ok]
    live = C.live(True); days = X.alldays(X.O0, C.N9); T = X.build(tab, days); P = (('2017-08〜2021', X.O0, X.O1), ('2022〜2026-08', X.N0, C.N9)); base = [C.path(live, a, b) for _, a, b in P]
    print('いまのまま(単位 = 仲値の 1 本の額、半分にする決まり込み): ' + ' | '.join('%s 1 年 %.0f・落ち込み %.0f(比 %.2f)' % (p[0], *b, b[0] / b[1]) for p, b in zip(P, base)))
    for x in Q:
        r, good, S = T[x['coin'], int(x['minute'])]; side = int(x['side']); k = good & (S[x['cond']] == int(x['state'])); B = [(d, x['coin'], 0 if a == 0 else 1 if a == side else -1, X.BE, side) for d, a, b in zip(days, r, k) if b]; ok = []
        print('%s: %d 本' % (x['name'], len(B)))
        for w in (.5, .25, 1.):
            o = []
            for (nm, a, b), q in zip(P, base):
                e = C.extra([y for y in B if a <= y[0] <= b], 0., w); y = dict(live)
                for d, v in e.items(): y[d] = y.get(d, 0.) + v
                r2 = C.path(y, a, b); f = (r2[0] / r2[1]) / (q[0] / q[1]); ds = sorted(d for d in e if live.get(d, 0.)); o.append('%s 1 年 %+.1f・落ち込み %+.1f・落ち込みあたり ×%.2f(本番の賭けもあった %d 日の損益の連動 %+.2f)' % (nm, r2[0] - q[0], r2[1] - q[1], f, len(ds), np.corrcoef([e[d] for d in ds], [live[d] for d in ds])[0, 1])); ok += [round(f, 4) >= 1] if w == .5 else []
            print('  1 日に %.2f 本ぶん%s: %s' % (w, '【判定】' if w == .5 else '', ' | '.join(o)))
        print('  → %s' % ('お試しの候補' if all(ok) else '記録だけ'))
if __name__ == '__main__': main()

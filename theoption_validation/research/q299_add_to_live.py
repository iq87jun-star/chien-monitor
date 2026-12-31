#!/usr/bin/env python3
"""Q299 の登録した確かめ(合格した後の (2)): 月末のロンドン 16:02 の戻りを、いまの本番の全部に足した時の 1 年の利益と最大の落ち込み(P24)。発注・設定には触らない。
1 晩の合計を「仲値の 1 本の額」にして、その晩に買う通貨で等分する【判定】。0.5 本ぶん・2 本ぶんは並べるだけ。本番の脚と反対向きに同時に持つ回は買わない。
登録の文に判定の線と期間の分け方を書いていなかったので、結果を見る前にここで決める: Q296・Q297 と同じ「2 つの期間の両方で、利益 ÷ 落ち込みがいまのまま以上」。期間は 2015-02-16〜2020-12-31 と 2021-01-01〜2026-08-28(本番の全部の脚の値がそろう終わり)。判定は甲(夜に買える 6 通貨)。乙と、甲 + 乙、買うのが 1 分遅れた時は並べるだけ。
使い方: python3 -I -B q299_add_to_live.py <2003〜2011 年の表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所> <18 通貨の npz,…> <data/q224_london60_days.csv>"""
import sys, os
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); A = sys.argv[:]
import datetime as dt, numpy as np, q293_old_candidates as Q
F0 = os.path.join(HERE, 'q299_month_end_long.py'); src = open(F0, encoding='utf-8').read(); G = {'__file__': F0, '__name__': 'q299'}; sys.argv = ['x', A[2], A[6], A[7]]; exec(compile(src[:src.index("if '--count' in sys.argv")], F0, 'exec'), G); sys.argv = A
D = dt.date; P = (('2015-02〜2020', D(2015, 2, 16), D(2020, 12, 31)), ('2021〜2026-08', D(2021, 1, 1), Q.N9)); live = Q.live(True); base = [Q.path(live, a, b) for _, a, b in P]
print('いまのまま(単位 = 仲値の 1 本の額、半分にする決まり込み): ' + ' | '.join('%s 1 年 %.0f・落ち込み %.0f(比 %.2f)' % (p[0], *b, b[0] / b[1]) for p, b in zip(P, base)))
def bets(ps, **o): return [(x[0], p, 1 if x[1] else -1, x[2]) for p in ps for x in G['T']('A', p, **o) if G['free'](x)]
for nm, ps, o in (('甲 6 通貨', G['NIGHT'], {}), ('甲 6 通貨、1 分遅い', G['NIGHT'], dict(late=1)), ('乙 9 通貨', G['NOSHORT'], {}), ('甲 + 乙 15 通貨', G['NIGHT'] + G['NOSHORT'], {})):
    B = bets(ps, **o); print('%s: %d 本・%d 日(1 日 %.1f 本)' % (nm, len(B), len({x[0] for x in B}), len(B) / len({x[0] for x in B}))); ok = []
    for w in (1., .5, 2.):
        r = []
        for (n, a, b), q in zip(P, base):
            e = Q.extra([y for y in B if a <= y[0] <= b], 0., w); y = dict(live)
            for d, v in e.items(): y[d] = y.get(d, 0.) + v
            z = Q.path(y, a, b); f = (z[0] / z[1]) / (q[0] / q[1]); ds = sorted(d for d in e if live.get(d, 0.)); r.append('%s 1 年 %+.1f・落ち込み %+.1f・落ち込みあたり ×%.3f(1 晩の損益: 負けた晩 %d/%d、本番の賭けもあった %d 日の連動 %+.2f)' % (n, z[0] - q[0], z[1] - q[1], f, sum(v < 0 for v in e.values()), len(e), len(ds), np.corrcoef([e[d] for d in ds], [live[d] for d in ds])[0, 1])); ok += [round(f, 4) >= 1] if w == 1. and nm == '甲 6 通貨' else []
        print('  1 晩に %.1f 本ぶん%s: %s' % (w, '【判定】' if ok and w == 1. else '', ' | '.join(r)))
    if ok: print('  → %s' % ('足す候補に残す' if all(ok) else '記録だけ'))

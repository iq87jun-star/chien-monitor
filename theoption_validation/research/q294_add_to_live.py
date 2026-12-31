#!/usr/bin/env python3
"""Q294 の続き(登録文の「合格した後」): 確かめを通った形を、いまの本番の全部に足した時の 1 年の利益と最大の落ち込みを、2 つの時代で比べる(P24)。発注・設定には触らない。
登録の文に額を書いていなかったので、結果を見る前にここで決める: 判定は、Q293 の表と同じ「1 日に、仲値の 1 本の半分の額」。4 分の 1 と 1 本の額は並べるだけ。
両建て(同じ通貨で反対の向きを同時に持つ)になる回は数えない: 円の通貨の上を 9:55 より前に買う形は、その通貨に仲値の下が出るゴトー日を除く。月末の脚(ドルの組)とは重ならない。
判定(登録どおり): 2 つの時代の両方で「利益 ÷ 落ち込み」がいまのまま以上 → お試し口座の候補。どちらかで下がる → 記録だけ。
使い方: python3 -I -B q294_add_to_live.py <古い表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所> <一覧.csv> <2 段目の結果>"""
import sys, os, csv
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, q293_old_candidates as C, q294_two_stage as Q
L = C.L; NK = ('USDJPY', 'EURJPY', 'GBPJPY', 'CHFJPY', 'CADJPY')
def bets(x, M, days, st):
    prod, p, m, side = x['product'], x['pair'], int(x['minute']), int(x['side']); r, ok = Q.outcome(M, p, prod, m); k = ok & (Q.signals(M, p, m, days, st)[x['cond']] == int(x['state'])); out = []
    for d, a, b in zip(days, r, k):
        if b and not (p in NK and side == 1 and m < 595 and L.is_gotobi(d)): out.append((d, p, 0 if a == 0 else 1 if a == side else -1, Q.BE[prod], side))
    return out
def main():
    F, res = sys.argv[6], open(sys.argv[7], encoding='utf-8').read().splitlines(); ok = {l.split(' | ')[0].strip() for l in res if l.endswith('合格(仮)')}; X = [x for x in csv.DictReader(open(F, encoding='utf-8')) if x['name'] in ok]
    sides = []
    for nm, new, a, b, tie in (('古い側', False, C.O0, C.O1, .5), ('新しい側', True, C.N0, C.N9, 0.)):
        Q.ST = Q.stocks(None if new else sys.argv[4]); days = Q.weekdays(a, b); M = Q.table(sys.argv[2:4] if new else sys.argv[1].split(','), days); st = np.array([Q.ST(d) for d in days]); sides.append((nm, C.live(new), a, b, tie, {x['name']: bets(x, M, days, st) for x in X})); del M
    base = [C.path(s[1], s[2], s[3]) for s in sides]; print('いまのまま(単位 = 仲値の 1 本の額、半分にする決まり込み): ' + ' | '.join('%s 1 年 %.0f・落ち込み %.0f(比 %.2f)' % (s[0], *b, b[0] / b[1]) for s, b in zip(sides, base)))
    def show(nm, pick, judge=True):
        good = []
        for w in (.5, .25, 1.):
            o = []
            for s, q in zip(sides, base):
                e = {}
                for n in pick:
                    for d, v in C.extra(s[5][n], s[4], w / len(pick)).items(): e[d] = e.get(d, 0.) + v
                y = dict(s[1])
                for d, v in e.items(): y[d] = y.get(d, 0.) + v
                r = C.path(y, s[2], s[3]); f = (r[0] / r[1]) / (q[0] / q[1]); ds = sorted(e); c = np.corrcoef([e[d] for d in ds], [s[1].get(d, 0.) for d in ds])[0, 1]; o.append('%s 1 年 %+.1f・落ち込み %+.1f・落ち込みあたり ×%.2f(同じ日の本番との連動 %+.2f)' % (s[0], r[0] - q[0], r[1] - q[1], f, c)); good.append((w, f))
            print('  %s・1 日に %.2f 本ぶん%s: %s' % (nm, w, '【判定】' if w == .5 else '', ' | '.join(o)))
        if judge: print('    → %s' % ('お試しの候補' if all(round(f, 4) >= 1 for w, f in good if w == .5) else '記録だけ'))
    for x in X: print('%s: 古い側 %d 本、新しい側 %d 本' % (x['name'], len(sides[0][5][x['name']]), len(sides[1][5][x['name']]))); show(x['name'], [x['name']])
    if len(X) > 1: print('通った形を全部、合わせて同じ額(並べるだけ)'); show('全部', [x['name'] for x in X], False)
if __name__ == '__main__': main()

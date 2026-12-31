#!/usr/bin/env python3
"""Q301 の登録した確かめ(合格した後): 新しく通った形を、いまの本番の全部に足した時の 1 年の利益と最大の落ち込み(P24・P35)。発注・設定には触らない。
登録の文どおり、1 日の合計を「仲値の 1 本の半分の額」にする【判定】。2 つの期間 = 見つける期間 2012-01-02〜2019-12-31 と、答え合わせ 2020-01-01〜2026-08-28(本番の全部の脚の値がそろう終わり)の両方で、利益 ÷ 落ち込みがいまのまま以上なら候補に残す。4 分の 1・1 本の額は並べるだけ。
通ったセルから 1 つを選ばない: 同じ動きのセルは全部を合わせ(同じ通貨・買う分・判定の分の取引は 1 本と数える)、その日の本数で等分する。並べるだけの 3 つ(ユーロドルだけ、金曜 12:50 の 1 本だけ、条件なしで毎日 12:40 の 1 本)は、足し方の目安で、判定には使わない。
あわせて P24・P35 のために出すもの: いまの額を一律に上げて同じだけ利益を増やした時の落ち込み、本番の悪い日の勝率、でたらめな賭け(同じ日・同じ本数・分岐ちょうどの勝率)を足した時に線を通る割合。
使い方: python3 -I -B q301_add_to_live.py <2003〜2011 年の表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所> <18 通貨の npz,…> <q301_passed.json>"""
import sys, os, json, datetime as dt
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); A = sys.argv[:]
import numpy as np, q293_old_candidates as Q, q301_late_scan as S; C = S.Q
D = dt.date; E = D(2012, 1, 1); P = (('2012〜2019', D(2012, 1, 2), D(2019, 12, 31)), ('2020〜2026-08', D(2020, 1, 1), Q.N9)); live = Q.live(True); base = [Q.path(live, a, b) for _, a, b in P]
F = [A[2]] + A[6].split(','); sys.path.insert(0, A[5]); import to_live
SL = {ck: C.slots(tz, to_live.is_gotobi) for ck, tz in C.CLK}; cells = [tuple(k) for k in json.load(open(A[7]))['passed']]; cells = [k for k in cells if not S.known(k, S.OFF)]; PX = {}
def trades(k):
    """1 つのセルの取引 = {(通貨, 買う分, 判定の分): (UTC の日, 通貨, ±1/0, 分岐)}。数え方は総当たりと同じ"""
    p, ck, s, L, c, dr = k
    if p not in PX: PX[p] = S.Px(F, p)
    X = PX[p]; T, SS, W, UD, G = SL[ck]; e, cond = C.conditions(X.v, T, SS, W, G, ck == 'JST'); x = X.v[T + L]; i = np.flatnonzero((SS == s) & cond[c] & (e >= 0) & (x >= 0) & ~X.wide[T] & ~X.wide[T + L]); m = (x - e)[i] * (1 if dr == '上' else -1); b = S.be(p, s, L)
    return {(p, int(T[j]), int(T[j]) + L): (E + dt.timedelta(int(UD[j])), p, 1 if q >= 2 else 0 if q > -2 else -1, b) for j, q in zip(i, m)}
def union(ks): u = {}; [u.update(trades(k)) for k in ks]; return sorted(u.values(), key=lambda r: (r[0], r[1]))
eur = [k for k in cells if k[5] == '下' and k[0] in ('EURUSD', 'EURAUD')]; hm = lambda h, m: (60 * h + m) // 5
G = [('A ユーロ安(13:00 ロンドンの前)、通った %d セル全部' % len(eur), eur, 1), ('B EURGBP 9:00 ロンドン', [k for k in cells if k[0] == 'EURGBP'], 1), ('C EURAUD NY 15:00(5 分の下げの後)', [k for k in cells if k[0] == 'EURAUD' and k[5] == '上' and C.CN[k[4]] == '直前5分 下げ'], 1), ('D CADJPY 18:00 ロンドン(別の業者の値が無い)', [k for k in cells if k[0] == 'CADJPY'], 0),
     ('A のうちユーロドルだけ', [k for k in eur if k[0] == 'EURUSD'], 0), ('A の目安: 金曜の 12:50 → 13:00 の 1 本だけ', [('EURUSD', 'ロンドン', hm(12, 50), 10, C.CN.index('曜日 金'), '下')], 0), ('A の目安: 毎日 12:40 → 13:00 の 1 本(条件なし)', [('EURUSD', 'ロンドン', hm(12, 40), 20, 0, '下')], 0)]
print('いまのまま(単位 = 仲値の 1 本の額、半分にする決まり込み): ' + ' | '.join('%s 1 年 %.0f・落ち込み %.0f(比 %.2f)' % (p[0], *b, b[0] / b[1]) for p, b in zip(P, base)))
def add(e, a, b): y = dict(live); [y.__setitem__(d, y.get(d, 0.) + v) for d, v in e.items()]; return Q.path(y, a, b)
for nm, ks, judge in G:
    B = union(ks)
    if not B: continue
    w = lambda R: '%.1f%%(%d)' % (100 * np.mean([r[2] > 0 for r in R]), len(R)); in2 = [[r for r in B if a <= r[0] <= b] for _, a, b in P]; dd = [len({r[0] for r in R}) for R in in2]
    print('%s: %d セル。%s' % (nm, len(ks), ' | '.join('%s %s・%d 日(1 日 %.1f 本)' % (p[0], w(R), n, len(R) / max(1, n)) for p, R, n in zip(P, in2, dd))))
    ok = []
    for u in (.5, .25, 1.):
        o = []
        for (n, a, b), q, R in zip(P, base, in2):
            e = Q.extra(R, 0., u); r = add(e, a, b); f = (r[0] / r[1]) / (q[0] / q[1]); up = r[0] / q[0]; ds = sorted(d for d in e if live.get(d, 0.)); ok += [round(f, 4) >= 1] if u == .5 else []
            g = Q.path({d: up * v for d, v in live.items()}, a, b, half=up * 5100 / 367); o.append('%s 1 年 %+.1f・落ち込み %+.1f・落ち込みあたり ×%.3f(同じ利益を額の一律 ×%.3f で出すと、落ち込み %+.1f)連動 %+.2f(%d 日)' % (n, r[0] - q[0], r[1] - q[1], f, up, g[1] - q[1], np.corrcoef([e[d] for d in ds], [live[d] for d in ds])[0, 1], len(ds)))
        print('  1 日に %.2f 本ぶん%s: %s' % (u, '【判定】' if judge and u == .5 else '', ' | '.join(o)))
    if judge:
        z = []
        for k in range(200):
            rg = np.random.default_rng(1000 + k); z.append(all(round((lambda r: (r[0] / r[1]) / (q[0] / q[1]))(add(Q.extra([(x[0], x[1], 1 if rg.random() < x[3] else -1, x[3]) for x in R], 0., .5), a, b)), 4) >= 1 for (_, a, b), q, R in zip(P, base, in2)))
        print('  → %s(もうけの無いでたらめな賭けでも、この線は %.0f%% が通る)' % ('足す候補に残す' if all(ok) else '記録だけ', 100 * np.mean(z)))
    lv = sorted((v, d) for d, v in live.items() if P[1][1] <= d <= P[1][2] and v); bad = {d for _, d in lv[:len(lv) // 20]}; print('  本番の悪い 5%% の日(2020〜)の勝率 %s、ほかの日 %s' % (w([r for r in in2[1] if r[0] in bad]) if any(r[0] in bad for r in in2[1]) else '—', w([r for r in in2[1] if r[0] not in bad])))

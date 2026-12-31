#!/usr/bin/env python3
"""Q302 の登録した確かめ(合格した後): 新しく通った形を、いまの本番の全部に足した時の 1 年の利益と最大の落ち込み(P24・P35)。発注・設定には触らない。
登録の文どおり、1 日の合計を「仲値の 1 本の半分の額」にする【判定】。2 つの期間 = 2020-01-01〜2023-12-31 と 2024-01-01〜2026-08-28 の両方で、利益 ÷ 落ち込みがいまのまま以上なら候補に残す。4 分の 1・1 本の額は並べるだけ。
通ったセルから 1 つを選ばない: 同じ動きのセルは全部を合わせ(同じ通貨・買う分・判定の分の取引は 1 本と数える)、その日の本数で等分する。「目安」と書いた組は並べるだけ。
あわせて出すもの: 額を一律に上げて同じだけ利益を増やした時の落ち込み、本番の悪い日の勝率、でたらめな賭け(同じ日・同じ本数・分岐ちょうどの勝率)で線を通る割合、勝率を低めに見た時(--p で指定した勝率になるように、勝ちを後ろから落とすのではなく、でたらめに間引いて 200 回の真ん中)。
使い方: python3 -I -B q302_add_to_live.py <2003〜2011 年の表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所> <18 通貨の npz,…> <q302_passed.json>"""
import sys, os, json, datetime as dt
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); A = sys.argv[:]
import numpy as np, q293_old_candidates as Q, q302_new_born as S; C = S.Q; L1 = S.L1
D = dt.date; E = D(2012, 1, 1); P = (('2020〜2023', D(2020, 1, 1), D(2023, 12, 31)), ('2024〜2026-08', D(2024, 1, 1), Q.N9)); live = Q.live(True); base = [Q.path(live, a, b) for _, a, b in P]
F = [A[2]] + A[6].split(','); sys.path.insert(0, A[5]); import to_live
SL = {ck: C.slots(tz, to_live.is_gotobi) for ck, tz in C.CLK}; cells = [tuple(k) for k in json.load(open(A[7]))['passed']]; cells = [k for k in cells if not S.known(k)]; PX = {}
def trades(k):
    """1 つのセルの取引 = {(通貨, 買う分, 判定の分): (UTC の日, 通貨, ±1/0, 分岐)}。数え方は総当たりと同じ"""
    p, ck, s, kd, L, c, dr = k
    if p not in PX: PX[p] = L1.Px(F, p)
    X = PX[p]; T, SS, W, UD, G = SL[ck]; e, cond = C.conditions(X.v, T, SS, W, G, ck == 'JST'); x = X.v[T + L]; i = np.flatnonzero((SS == s) & cond[c] & (e >= 0) & (x >= 0) & ~X.wide[T] & ~X.wide[T + L]); m = (x - e)[i] * (1 if dr == '上' else -1); b = S.be(p, s, L, kd)
    return {(p, int(T[j]), int(T[j]) + L): (E + dt.timedelta(int(UD[j])), p, 1 if q >= 2 else 0 if q > -2 else -1, b) for j, q in zip(i, m)}
def union(ks): u = {}; [u.update(trades(k)) for k in ks]; return sorted(u.values(), key=lambda r: (r[0], r[1]))
g1 = [k for k in cells if k[0] == 'EURUSD']; h1 = [k for k in cells if k[0] == 'USDCAD' and k[1] == 'ロンドン']; f1 = [k for k in cells if k[0] == 'USDCAD' and k[1] == 'JST']; hm = lambda h, m: (60 * h + m) // 5
G = [('G ユーロドル 13:00 ロンドンの直後の上(%d セル)' % len(g1), g1, 1), ('H ドルカナダ NY 正午の前 5 分の下(%d セル)' % len(h1), h1, 1), ('F ドルカナダ 8:00 JST の戻り(%d セル)' % len(f1), f1, 1), ('G と H の両方', g1 + h1, 0),
     ('G の目安: 条件なし(毎日)', [('EURUSD', 'ロンドン', hm(13, 0), 'FD', 5, 0, '上')], 0), ('H の目安: NY の時計で毎日 11:55 → 12:00', [('USDCAD', 'NY', hm(11, 55), 'FE', 5, 0, '下')], 0), ('H の目安: NY の時計で毎日 11:50 → 12:00', [('USDCAD', 'NY', hm(11, 50), 'FE', 10, 0, '下')], 0)]
print('いまのまま(単位 = 仲値の 1 本の額、半分にする決まり込み): ' + ' | '.join('%s 1 年 %.0f・落ち込み %.0f(比 %.2f)' % (p[0], *b, b[0] / b[1]) for p, b in zip(P, base)))
def add(e, a, b): y = dict(live); [y.__setitem__(d, y.get(d, 0.) + v) for d, v in e.items()]; return Q.path(y, a, b)
for nm, ks, judge in G:
    B = union(ks)
    if not B: continue
    w = lambda R: '%.1f%%(%d)' % (100 * np.mean([r[2] > 0 for r in R]), len(R)); in2 = [[r for r in B if a <= r[0] <= b] for _, a, b in P]; dd = [len({r[0] for r in R}) for R in in2]
    print('%s: %s' % (nm, ' | '.join('%s %s・%d 日(1 日 %.1f 本)' % (p[0], w(R), n, len(R) / max(1, n)) for p, R, n in zip(P, in2, dd))))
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
    for ps in (.55, .57):
        o = []
        for (n, a, b), q, R in zip(P, base, in2):
            Z = []
            for k in range(200): rg = np.random.default_rng(5000 + k); r = add(Q.extra([(x[0], x[1], 1 if rg.random() < ps else -1, x[3]) for x in R], 0., .5), a, b); Z.append((r[0] - q[0], (r[0] / r[1]) / (q[0] / q[1])))
            Z = np.array(Z); o.append('%s 1 年 %+.1f・落ち込みあたり ×%.3f(1 を割る %.0f%%)' % (n, np.median(Z[:, 0]), np.median(Z[:, 1]), 100 * (Z[:, 1] < 1).mean()))
        print('  勝率が %.0f%% なら(0.50 本ぶん、くじ 200 回の真ん中): %s' % (100 * ps, ' | '.join(o)))
    lv = sorted((v, d) for d, v in live.items() if P[0][1] <= d <= P[1][2] and v); bad = {d for _, d in lv[:len(lv) // 20]}; R = in2[0] + in2[1]; print('  本番の悪い 5%% の日(2020〜)の勝率 %s、ほかの日 %s' % (w([r for r in R if r[0] in bad]) if any(r[0] in bad for r in R) else '—', w([r for r in R if r[0] not in bad])))

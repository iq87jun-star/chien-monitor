#!/usr/bin/env python3
"""Q305(診断): 仲値の CHFJPY・CADJPY の下が、業者の番号 210(その銘柄の受け付ける量がいっぱい)で断られた時、その 1 本ぶんをどの買い方に回すか。登録文面(ideas.csv の Q305)どおり。発注は変えない。
値・暦・条件は q293_old_candidates.py(2012 年からの側)と同じ。1 本ぶん = 断られた 1 本の額。日ごとの値 = その日の、断られた 1 本ぶんあたりの損益。
使い方: python3 -I -B q305_nk_fallback.py <古い表 npz,…> <fd7.npz> <o2.npz> <French の zip> <to_live.py のある場所>"""
import sys, os, datetime as dt
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, q293_old_candidates as Q
D = dt.date; T = Q.Tab(True); v = T.v; N0, N1, MID, Y3, Y1 = D(2012, 1, 2), D(2026, 12, 21), D(2019, 7, 1), D(2023, 12, 22), D(2025, 12, 22)
MAJ, REF, ALT = ('USDJPY', 'EURJPY', 'GBPJPY'), ('CHFJPY', 'CADJPY'), ('AUDJPY', 'NZDJPY'); P15, P60 = .85, .90
pl = lambda a, b, k: None if a is None or b is None else (k if b - a <= -2 else -1.)       # 下。0.1 pip 以上下がれば勝ち
rows = []                                                                                  # 1 日 = {名前: 1 本ぶんの損益}
for d in Q.days(N0, N1):
    if not Q.L.is_gotobi(d): continue
    t = T.jst(d, 9, 55); up = Q.M.spx_up(d); ok, px = {}, {}
    for p in MAJ + REF + ALT:
        a, b = v(p, t - 25), v(p, t); px[p] = b; ok[p] = None not in (a, b, up) and (b - a >= 1) + bool(up) >= 1
    ref = [p for p in REF if ok[p] and v(p, t + 10) is not None and v(p, t + 5) is not None]
    if not ref: continue
    r = {'日': d, '本数': len(ref)}; m = lambda x: float(np.mean(x)) if x and None not in x else None
    for tag, k in (('', 0), ('・1 分遅れ', 1)):
        g = lambda p, h, q: pl(v(p, t + k), v(p, t + h), q); r['もとの 2 本' + tag] = m([g(p, 10, P15) for p in ref]); mj = [p for p in MAJ if ok[p]]
        r['い 3 通貨へ上乗せ' + tag] = m([g(p, 10, P15) for p in mj]); r['ろ 同じ通貨の 1 時間' + tag] = m([g(p, 5, P60) for p in ref]); r['は 豪ドル円' + tag] = g('AUDJPY', 10, P15) if ok['AUDJPY'] else None; r['に NZ ドル円' + tag] = g('NZDJPY', 10, P15) if ok['NZDJPY'] else None
    r['3 通貨の合計'] = sum(x for p in MAJ if ok[p] for x in [pl(px[p], v(p, t + 10), P15)] if x is not None); rows.append(r)
SPAN = (('全期間', N0, N1), ('〜2019-06', N0, MID - Q.DAY), ('2019-07〜', MID, N1), ('直近 3 年', Y3, N1), ('直近 12 か月', Y1, N1)); W = ('もとの 2 本', 'い 3 通貨へ上乗せ', 'ろ 同じ通貨の 1 時間', 'は 豪ドル円', 'に NZ ドル円'); pay = lambda w: P60 if w.startswith('ろ') else P15
print('断られる 2 通貨(CHFJPY・CADJPY)に回があった日 %d(1 年に %.0f 日)、本数 %d(1 年に %.0f 本)' % (len(rows), len(rows) / ((N1 - N0).days / 365.25), sum(r['本数'] for r in rows), sum(r['本数'] for r in rows) / ((N1 - N0).days / 365.25)))
S = {}
for tag in ('', '・1 分遅れ'):
    print('\n== %s。1 本ぶんの損益の平均(賭け金に対する %%)、かっこ内 = 勝率に直した数・日数' % ('9:55:00 に回せた時' if not tag else '1 分遅れて 9:56:00 に回した時'))
    for w in W:
        o = []
        for n, a, b in SPAN:
            x = np.array([r[w + tag] for r in rows if a <= r['日'] <= b and r[w + tag] is not None]); S[w + tag, n] = x; o.append('%s %+.1f%%(%.1f%%・%d 日)' % (n, 100 * x.mean(), 100 * (1 + x.mean()) / (1 + pay(w)), len(x)))
        k = pay(w); z = [S[w + tag, n].mean() - .03 * (1 + k) > 0 for n in ('全期間', '〜2019-06', '2019-07〜')] + [S[w + tag, '直近 3 年'].mean() >= 0]
        q = np.array([(r[w + tag], r['もとの 2 本' + tag]) for r in rows if None not in (r[w + tag], r['もとの 2 本' + tag])]); e = q[:, 0] - q[:, 1]; print('  %-12s %s' % (w, ' | '.join(o))); print('     3pt 低くても全期間・前半・後半でプラス、直近 3 年は分岐以上: %s → %s | もとの 2 本との差 %+.1f%%(誤差 %.1f、%d 日)| 回せない日 %d' % ('・'.join('○' if x else '×' for x in z), '使える' if all(z) else '使わない', 100 * e.mean(), 100 * e.std(ddof=1) / len(e) ** .5, len(e), len(rows) - len(S[w + tag, '全期間'])))
print('\n== 1 日の損益のぶれ(予定の 3 通貨 + 断られた 2 通貨の枠を、どう使ったか。1 本 = 1)')
base = np.array([r['3 通貨の合計'] for r in rows]); worst = lambda x: float(np.sort(x)[:max(1, len(x) // 20)].mean())
for w in (None,) + W: x = base + (0 if w is None else np.array([r['本数'] * (r[w] if r[w] is not None else 0.) for r in rows])); print('  %-14s 平均 %+.2f・標準偏差 %.2f・悪い 5%% の日の平均 %+.2f' % ('回さない' if w is None else w, x.mean(), x.std(ddof=1), worst(x)))
print('\n== 1 年の損益(何本ぶんか): 断られる本数を 10・50・110 本と置いた時。かっこ = 勝率が 3pt 低い時')
for w in W: m, k = S[w, '全期間'].mean(), pay(w); print('  %-12s %s' % (w, ' | '.join('%d 本 %+.1f(%+.1f)' % (n, n * m, n * (m - .03 * (1 + k))) for n in (10, 50, 110))))
if '--pairs' in sys.argv: pass

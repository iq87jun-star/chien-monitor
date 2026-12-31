#!/usr/bin/env python3
"""Q246: 短期の「スプレッド」型(買った値から不利な側へ少し離れた線を超えたら勝ち。倍率は 30 秒 2.3、1 分 2.2、3 分 2.05〔USDJPY 3.0〕、5 分 2.0〔USDJPY 5.0〕)は、線のずれが何 pip までなら素の上下より得か。登録文面(ideas.csv の Q246)どおり、計算は 1 回。
ずれは 0.1 pip(= 最小の桁 1 つ)きざみで 0〜15 pip。勝ち = 買った向きに「ずれ + 最小の桁 1 つ」以上動いた時。h1 = 素の上下と期待値が同じになるずれ(それ以下なら得)、h0 = 期待値が 0 になるずれ。
使い方: python3 -I -B q246_spread_line.py <7 通貨の npz> <gspc_daily.json> <to_live.py のある場所> <仲値のティックのフォルダー> [<ロンドンのティックのフォルダー>]"""
import sys, os, json, bisect, datetime as dt
sys.dont_write_bytecode = True
import numpy as np
from zoneinfo import ZoneInfo
ARG = sys.argv[:]; HERE = os.path.dirname(os.path.abspath(__file__)); D = dt.date
def defs(f, stop, argv):
    """登録済みの計算(Q239・Q245)の定義の部分だけを読み込む(同じ回・同じ値を使うため)"""
    s = open(os.path.join(HERE, f), encoding='utf-8').read(); g = {'__name__': 'defs'}; sys.argv = argv; exec(compile(s[:s.index(stop)].replace("; P18 = tuple(sorted(p for p in X if p not in P7)); assert len(P18) == 18", ''), f, 'exec'), g); return g
N = defs('q239_nakane_fd.py', 'def stat(S, k):', ARG[:4]); W = defs('q245_window_end.py', 'def st(S, be=BE):', ['x', ARG[1], ARG[1]])
W36 = D(2023, 12, 22); PAY0 = lambda p, n: {30: 2.0 if p == 'USDJPY' else 1.95, 60: 1.95 if p == 'USDJPY' else 1.9}.get(n, 1.9); PAYS = lambda p, n: {30: 2.3, 60: 2.2, 180: 3.0 if p == 'USDJPY' else 2.05, 300: 5.0 if p == 'USDJPY' else 2.0}[n]
H = np.arange(0, 151); HS = (0, 2, 3, 5, 8, 10, 15, 20, 30, 50)
def line(nm, S, n):
    """S = [(日, 通貨, 買った向きの動き〔最小の桁の 2 倍を単位にした整数〕)]。期待値 = 倍率 × 勝率 − 1 の、本数の平均"""
    for gr, f in (('USDJPY', lambda p: p == 'USDJPY'), ('ほか', lambda p: p != 'USDJPY')):
        for pe, a in (('全', D(2000, 1, 1)), ('3 年', W36)):
            T = [(p, m) for d, p, m in S if f(p) and d >= a]
            if len(T) < 30: continue
            m = np.array([x[1] for x in T]); pay, pay0 = PAYS(T[0][0], n), PAY0(T[0][0], n); ps = np.array([(m >= 2 * (h + 1)).mean() for h in H]); ev = pay * ps - 1; ev0 = pay0 * ps[0] - 1; h1 = H[ev >= ev0]; h0 = H[ev >= 0]
            print('  %-14s %3d 秒 %-6s %-4s %5d 回 | 素 %.1f%% × %.2f = %+5.1f%% | スプレッド %.2f 倍 h1 %s h0 %s | ' % (nm, n, gr, pe, len(T), 100 * ps[0], pay0, 100 * ev0, pay, '%.1f pip' % (h1.max() / 10) if len(h1) else 'なし', '%.1f pip' % (h0.max() / 10) if len(h0) else 'なし') + ' '.join('%.1f:%.0f%%/%+.0f' % (h / 10, 100 * ps[h], 100 * ev[h]) for h in HS))
print('列: ずれ(pip):勝率/期待値(賭け金 100 あたり)')
print('== (A) 仲値の直後の下(Q239 と同じ回)')
M = [r for r in N['R'] if r[2] and r[1] in N['P3'] and r[3] + r[4]]
for n in (1, 3, 5): line('仲値の直後の下', [(r[0], r[1], r[6][n]) for r in M], 60 * n)
print('== (B) 仲値の直前の上(Q240 と同じ回)'); V, ix = N['V'], N['ix']; G = [q for q in N['Q'] if q[2] and q[1] in N['P3']]
for n in (1, 3, 5): line('仲値の直前の上', [(q[0], q[1], int(V[q[1]][ix(q[0], 0, 54)] - V[q[1]][ix(q[0], 0, 54) - n])) for q in G], 60 * n)
print('== (C) ロンドン 16:02 の逆(Q245 と同じ回)'); X, L2 = W['X'], W['days']('Europe/London', 16, 2); T2 = dict(L2)
for n in (1, 3, 5):
    S = []
    for p in W['P7']:
        v = X[p][0]
        for d, w, q, big in W['trades'](p, L2, 17, n):
            if big and d >= W['B0']: t = T2[d]; g = 1 if v[t] > v[t - 17] else -1; S.append((d, p, int(-g * (v[t + n] - v[t])))); assert (S[-1][2] >= 2) == bool(w)
    line('ロンドン 16:02', S, 60 * n)
def ticks(fold, pairs):
    K = {}
    for p in pairs:
        f = os.path.join(fold, 'frx' + p + '.jsonl'); k = 1000 if p.endswith('JPY') else 100000
        if os.path.exists(f):
            for l in open(f):
                o = json.loads(l)
                if len(o['times']) >= 200: K[(p, o['a'])] = (o['times'], [2 * round(float(x) * k) for x in o['prices']], o['b'])
    return K
def at(q, t): i = bisect.bisect_right(q[0], t) - 1; return None if i < 0 or t - q[0][i] > 20 else q[1][i]
print('== 30 秒の商品(Deriv の公開のティック、直近 1 年。1 分も同じ回で並べる。買う時刻は定刻の 3 秒前と 3 秒後)'); K = ticks(ARG[4], N['P3']); C = {(r[0], r[1]) for r in M}
for off in (-3, 3):
    for n in (30, 60):
        S = []
        for (p, a), q in K.items():
            b = dt.datetime.fromtimestamp(a + 1000, dt.timezone.utc); b = int(dt.datetime(b.year, b.month, b.day, 0, 55, tzinfo=dt.timezone.utc).timestamp()); d = dt.datetime.fromtimestamp(b, dt.timezone.utc).date()
            if (d, p) not in C: continue
            e, x = at(q, b + off), at(q, b + off + n)
            if None not in (e, x): S.append((d, p, e - x))
        line('仲値の直後%+d秒' % off, S, n)
if len(ARG) > 5:
    K = ticks(ARG[5], W['P7'])
    for off in (0, 3):
        for n in (30, 60):
            S = []
            for p in W['P7']:
                v = X[p][0]
                for d, w, q0, big in W['trades'](p, L2, 17, 5):
                    b = int(W['E0'].timestamp()) + 60 * T2[d]; q = K.get((p, b - 120 - 915))
                    if big and q:
                        g = 1 if v[T2[d]] > v[T2[d] - 17] else -1; e, x = at(q, b + off), at(q, b + off + n)
                        if None not in (e, x): S.append((d, p, -g * (x - e)))
            line('ロンドン%+d秒' % off, S, n)
print('== (2) 参考: 向きの優位を使わない時に、USDJPY のスプレッド型の期待値が 0 になるずれ(直近 3 年、上と下の勝率の平均 = 1 ÷ 倍率)'); v = X['USDJPY'][0]; goto = N['L'].is_gotobi
for nm, tz, h, m, f in (('ゴトー日 9:55', 'Asia/Tokyo', 9, 55, goto), ('ほかの平日 9:55', 'Asia/Tokyo', 9, 55, lambda d: not goto(d)), ('12:00 JST', 'Asia/Tokyo', 12, 0, None), ('15:00 JST', 'Asia/Tokyo', 15, 0, None), ('17:00 JST', 'Asia/Tokyo', 17, 0, None), ('ロンドン 16:00', 'Europe/London', 16, 0, None), ('NY 8:30', 'America/New_York', 8, 30, None), ('NY 10:00', 'America/New_York', 10, 0, None), ('NY 12:00', 'America/New_York', 12, 0, None)):
    o = []
    for n, pay in ((5, 5.0), (3, 3.0), (1, 2.2)):
        x = np.array([v[t + n] - v[t] for d, t in W['days'](tz, h, m) if d >= W36 and (f is None or f(d)) and v[t] >= 0 and v[t + n] >= 0]); ps = np.array([((x >= 2 * (k + 1)).mean() + (x <= -2 * (k + 1)).mean()) / 2 for k in H]); a = H[pay * ps >= 1]; o.append('%d 分(%.1f 倍)%s・ぶれ %.1f pip' % (n, pay, '%.1f pip' % (a.max() / 10) if len(a) else 'なし', x.std() / 20))
    print('  %-16s %4d 回 ' % (nm, len(x)) + ' | '.join(o))

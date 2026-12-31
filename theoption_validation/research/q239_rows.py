#!/usr/bin/env python3
"""Q257 の (d) と Q253 を数える時の、過去の側の材料を、小さな表 2 つにして残す(値の表は 700 MB で、置いておけない。作り直しには 15 年分の取得が要り、2026-05〜08 の穴を埋めた Deriv の足は 1 年ほどで取れなくなる)。
使い方: python3 -I -B q239_rows.py <q239_build_table.py の npz> <gspc_daily.json> <to_live.py のある場所> <出力フォルダー>   (data/ に置いてあるものは、2026-12-31 に、Q239〜Q246 を数えたのと同じ値の表から書き出した)
  q239_rounds.csv = Q239 の形の 2,591 回(ゴトー日の 9:55 JST から 1 分・3 分の動き。3 通貨・条件 1 つ以上)
  q253_usdjpy.csv = USDJPY の、値のある平日ごとの、9:55 から 3 分・5 分の動きと、Q246 の場面 A の回かどうか(862 回)
動き = 始まり − 終わり(下がればプラス)。単位は「売値 + 買値」の最小の桁 = 0.05 pip。値そのもの(価格)は残さない。"""
import sys, os, csv, datetime as dt
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); A = sys.argv[1:]
def defs(f, stop, argv):
    """登録済みの計算(Q239)の定義の部分だけを読み込む(同じ回・同じ値を使うため)"""
    s = open(os.path.join(HERE, f), encoding='utf-8').read(); g = {'__name__': 'defs'}; sys.argv = argv; exec(compile(s[:s.index(stop)], f, 'exec'), g); return g
N = defs('q239_nakane_fd.py', 'def stat(S, k):', [''] + A[:3]); V, ix = N['V']['USDJPY'], N['ix']; R = [(r[0], r[1], r[6]) for r in N['R'] if r[2] and r[1] in N['P3'] and r[3] + r[4]]; print('Q239 の回', len(R), '1 分の勝ち', sum(x[1] >= 2 for *_, x in R), '3 分の勝ち', sum(x[3] >= 2 for *_, x in R))
with open(os.path.join(A[3], 'q239_rounds.csv'), 'w', newline='') as f: w = csv.writer(f, lineterminator='\n'); w.writerow(['day', 'pair', 'm1', 'm3']); [w.writerow([d, p, x[1], x[3]]) for d, p, x in R]
S = {d: x for d, p, x in R if p == 'USDJPY'}; n = 0; d = dt.date(2012, 1, 2); last = None
with open(os.path.join(A[3], 'q253_usdjpy.csv'), 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(['day', 'm3', 'm5', 'round'])
    while d < dt.date(2027, 1, 1):
        if d.weekday() < 5:
            i = ix(d, 0, 55); a, b, c = V[i], V[i + 3], V[i + 5]; m = [int(a - x) if a >= 0 and x >= 0 else '' for x in (b, c)]
            if m != ['', '']: w.writerow([d, *m, int(d in S)]); last = d
            assert d not in S or (S[d][3], S[d][5]) == tuple(m), d
            n += d in S
        d += dt.timedelta(days=1)
print('USDJPY の回', n, len(S), '最後の日', last)

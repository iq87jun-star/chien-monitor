#!/usr/bin/env python3
"""台帳 Q257 の (d): 実測した不利 D と倍率の真ん中 m を過去の各回に当てて、Q239 の形(仲値の直後の下、条件 1 つ以上、USDJPY・EURJPY・GBPJPY)の勝率を数え直す。実物を 1 本も買わないうちに書いた(2026-12-31)。計算は 2027-02-26 の後に 1 回だけ。
線: 長さごとに、全期間と直近 3 年の両方とも「m の分岐 + 3pt」以上。D がマイナスなら 0 と置く。○ の長さが 1 つでもあれば (d) は ○ で、合格はその長さだけ。○ が無くて × があれば ×、どちらも「確かめられず」なら「確かめられず」(この時は数えない)。
答え: (a)(b)(c)(e)(d) に × が 1 つでもあれば不合格、全部 ○ なら合格、ほかは「確かめられず」(合格にしない)。「Q257(為替)の答え」の行に出す(どちらの長さも (d) が「確かめられず」の時は、数えずに答えだけを出す)。
使い方: python3 -B q257_recount.py [--go]
  そのまま = 材料の確かめだけ(D 0・m 1.90。Q239 の表と同じ 2,591 回・1 分 1,588 勝ち・3 分 1,639 勝ちになること)
  --go = その確かめが合う時だけ、once/q257_fx.txt(q257_judge.py fx --go の結果)の「(d)」の行から D と m を読んで、1 回だけ数える。手では入れられない。結果は once/q257_recount.txt に残る
材料 = data/q239_rounds.csv(過去の 2,591 回の、9:55 JST から 1 分・3 分の動き。q239_rows.py が、Q239 を数えた値の表から書き出した。700 MB の値の表を作り直さなくても数えられるように)"""
import sys, os, re, csv, datetime as dt
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import short_files as F
D = dt.date; Y3 = D(2023, 12, 22); FIRST = D(2027, 2, 27); SAME = (2591, 1588, 1639); DATA = os.path.join(HERE, 'data', 'q239_rounds.csv')   # SAME = Q239 の表の回数と、1 分・3 分の勝ち
def rounds():
    with open(DATA, encoding='utf-8', newline='') as f: return [(D.fromisoformat(r['day']), r['pair'], {1: int(r['m1']), 3: int(r['m3'])}) for r in csv.DictReader(f)]   # 動き = 始まり − 終わり(売値 + 買値の最小の桁。2 = 真ん中の値で 0.001 円)
def won(R, n, dpip): return sum(r[2][n] - 20 * dpip >= 2 for r in R)   # 1 pip = 0.01 円 = 整数で 20
def count(R, n, dpip, m):
    dpip = max(0.0, dpip); need = 100 / m + 3; out = [(nm, won(S, n, dpip), len(S)) for nm, S in (('全期間', R), ('直近 3 年', [r for r in R if r[0] >= Y3]))]; ok = all(100 * w / k >= need for _, w, k in out)
    print('(d) %d 分: D %.4f pip・m %s → 線 %.2f%% | ' % (n, dpip, m, need) + ' | '.join('%s %.2f%%(%d/%d)' % (nm, 100 * w / k, w, k) for nm, w, k in out) + ' → ' + ('○' if ok else '×')); return ok
def main(a, folder=None):
    go = '--go' in a; assert not [x for x in a if x != '--go'], '使い方は、このファイルの先頭'; p = os.path.join(folder or os.path.join(HERE, 'once'), 'q257_fx.txt'); z = []; mark = []
    if go:
        if not os.path.exists(p): sys.exit('まだ数えない: 先に q257_judge.py fx --go(once/q257_fx.txt が無い)')
        with open(p, encoding='utf-8') as f: t = f.read()
        z = [re.findall(r'(?<!\S)([13]):(-?\d+\.\d+):(\d+(?:\.\d+)?)(?!\S)', l) for l in t.splitlines() if l.startswith('(d) q257_recount.py が読む値:')]; mark = re.findall(r'^\(a\)\(b\)\(c\)\(e\) のまとめ: (不合格|合格|確かめられず)', t, re.M)
        if len(mark) != 1: sys.exit('q257_fx.txt に「(a)(b)(c)(e) のまとめ」の行が無い。数えない')
        if len(z) != 1: sys.exit('q257_fx.txt に「(d) q257_recount.py が読む値」の行が無い。数えない')
        if not z[0]: print('Q257(為替)の答え: (a)(b)(c)(e) は%s・(d) は確かめられず → %s' % (mark[0], '不合格' if mark[0] == '不合格' else '確かめられず(合格にしない)')); sys.exit('(d) に入れる値が無い(どちらの長さも「確かめられず」)。数えない')
    R = rounds(); same = (len(R), won(R, 1, 0), won(R, 3, 0)); print('確かめ(D 0): %d 回・1 分 %d 勝ち・3 分 %d 勝ち → %s' % (*same, 'Q239 の表と同じ' if same == SAME else 'Q239 の表(%d・%d・%d)と違う' % SAME))
    if same != SAME: sys.exit('数えない。data/q239_rounds.csv を戻してから')
    if go:
        with F.once('q257_recount', FIRST, lambda: [DATA, p], folder=folder) as start:
            start(); good = [n for n, d, m in z[0] if count(R, int(n), float(d), float(m))]; print('Q257(為替)の答え: (a)(b)(c)(e) は%s・(d) は %s → %s' % (mark[0], '○' if good else '×', '不合格' if mark[0] == '不合格' or not good else '合格(%s)' % '・'.join('%s 分' % n for n in good) if mark[0] == '合格' else '確かめられず(合格にしない)'))
if __name__ == '__main__': main(sys.argv[1:])

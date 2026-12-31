#!/usr/bin/env python3
"""短期の商品(FD = 買った時から数える契約)の倍率を、商品一覧の記録(probe_demo_YYYYMMDD_HHMM.jsonl。自宅の PC が平日に残すもの。非公開)から読み、ファイルごとに並べる
使い方: python3 -I -B q275_payout_list.py <記録.jsonl> …(古い順)。2 つ以上渡すと、最初と最後で変わった契約を最後に出す
値は contracts の流れの 1 契約ごとの JSON(payout_multiplier)。残高などのほかの欄は読まない・出さない"""
import sys, json, collections
sys.dont_write_bytecode = True
L = {'15S': 0, '30S': 1, '1M': 2, '60S': 2, '3M': 3, '5M': 4}
def read(f):
    C = {}
    for l in open(f, encoding='utf-8', errors='replace'):
        try: fr = json.loads(l).get('frame')
        except (ValueError, AttributeError): continue
        if not isinstance(fr, dict) or fr.get('stream') != 'contracts' or 'values' not in fr: continue
        v = fr['values'].get('contract')
        try: c = json.loads(v) if isinstance(v, str) else v
        except ValueError: continue
        if isinstance(c, dict) and c.get('name') and c.get('payout_multiplier') is not None: C[c['name']] = float(c['payout_multiplier'])
    return C
if __name__ == '__main__':
    A = [(f, read(f)) for f in sys.argv[1:]]
    for f, C in A:
        T = collections.defaultdict(lambda: collections.defaultdict(set))
        for n, m in C.items():
            p = n.split('|')
            if len(p) >= 5 and p[1] == 'FD': T[p[3], p[2]][m].add(p[0])
        print('==', f, '契約', len(C), '短期', sum(n.split('|')[1:2] == ['FD'] for n in C))
        for k in sorted(T, key=lambda z: (z[0], L.get(z[1], 9))): print('  %-8s %-4s' % k, ' | '.join('%.2f: %s' % (m, ','.join(sorted(a))) for m, a in sorted(T[k].items())))
    if len(A) > 1:
        a, b = A[0][1], A[-1][1]; D = sorted((n, a[n], b[n]) for n in a.keys() & b.keys() if a[n] != b[n]); s = [d for d in D if d[0].split('|')[1:2] == ['FD']]
        print('== 最初と最後で倍率が違う契約: 短期', len(s), '・ほか', len(D) - len(s), '(両方にある契約', len(a.keys() & b.keys()), ')')
        for n, x, y in s: print('  %s %.2f → %.2f' % (n, x, y))

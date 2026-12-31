#!/usr/bin/env python3
"""Q258 の下見(登録の外。合否には使わない): 仲値の直後の短い脚を本番に足す時、並べ方ごとに、短い脚が何割買えるか、いまの仲値の脚の見込みがどれだけ変わるか。
模型 = 注文は 1.2 秒に 1 本。断られる割合は実口座の 46 回(追補331): 直前 5 秒の値幅が 0.5 pip 以上なら 81%、未満なら 20%。建値は送って 0.9 秒後の値。断られた注文は列の最後へ回る。乱数は使わず、買える・断られるの分かれ道を確率のまま全部たどる。
  いまの脚は 5 通貨。CHFJPY・CADJPY は値を置いていないので順番だけを取り(いつも「動いている時」の割合で断られる)、見込みは 3 通貨で出す。
使い方: python3 -I -B q258_order_sim.py <ティックの置き場(deriv/tick_fetch2.py の出力。frxUSDJPY.jsonl など)> <data/q239_rounds.csv> [値が動いている時に断られる割合。既定 0.81。仲値の 6 日の実績は 0.66]"""
import sys, csv, json, bisect, collections, datetime as dt
P3 = ('USDJPY', 'EURJPY', 'GBPJPY'); T = {}; LAT, GAP, NOW = 900, 1200, -8000; PH = float(sys.argv[3]) if len(sys.argv) > 3 else .81   # ミリ秒。0 = 9:55:00 JST
for p in P3:
    for l in open('%s/frx%s.jsonl' % (sys.argv[1], p)):
        o = json.loads(l)
        if len(o['times']) >= 200: d = dt.datetime.fromtimestamp(o['a'] + 1000, dt.timezone.utc).date(); z = int(dt.datetime(d.year, d.month, d.day, 0, 55, tzinfo=dt.timezone.utc).timestamp()); T[d.isoformat(), p] = [(t - z) * 1000 for t in o['times']], [round(float(x) * 1000) for x in o['prices']]
DAY = collections.defaultdict(list); [DAY[r['day']].append(r['pair']) for r in csv.DictReader(open(sys.argv[2], encoding='utf-8')) if (r['day'], r['pair']) in T]
def at(k, s): t, x = T[k]; i = bisect.bisect_right(t, s) - 1; assert i >= 0 and s - t[i] <= 20000, (k, s); return x[i]
def refuse(k, s):
    if k[1] not in P3: return PH
    t, x = T[k]; v = x[max(bisect.bisect_right(t, s - 5000) - 1, 0):bisect.bisect_right(t, s)]; return PH if max(v) - min(v) >= 5 else .20
def run(how, start=NOW, stop=0, n=60):
    """how = なし / 混ぜる(短い脚を先頭に、1 本の列) / 加わる(短い脚から始め、いまの脚が −8 秒で列の後ろに加わる) / 前だけ(−8 秒の手前でやめる) / 後だけ(いまの脚が全部終わってから)。start = 短い脚を出し始める時刻、stop = 短い脚をあきらめる時刻"""
    a = collections.Counter()
    for d, ps in sorted(DAY.items()):
        S = tuple(('短', p) for p in ps) if how != 'なし' else (); C = tuple(('今', p) for p in ps + ['CHFJPY', 'CADJPY']); a['短 予定'] += len(S); a['今 予定'] += len(ps); a['日'] += 1
        st = {(how in ('なし', '混ぜる'), S + C if how == '混ぜる' else C if how in ('なし', '後だけ') else S): 1.}; t = NOW if how in ('なし', '後だけ') else start   # 最初の値 = もう全部そろったか
        while t <= 30000:
            new = collections.defaultdict(float)
            for (full, q), w in st.items():
                q = tuple(o for o in q if o[0] == '今' or t <= stop)
                if not full:
                    if how == '後だけ': full, q = (True, S if t <= stop else ()) if not q else (False, q)
                    elif t >= NOW: full, q = True, q + C
                if not q: new[full, ()] += w; continue
                k, r = q[0], refuse((d, q[0][1]), t); f = w * (1 - r); new[full, q[1:]] += f; new[full, q[1:] + (k,)] += w * r
                if k[1] in P3:
                    m = n * 1000 if k[0] == '短' else 0; e = at((d, k[1]), t + LAT); won = e - at((d, k[1]), t + LAT + m if m else 600000) >= 1; up = 1.85 if not m else 1.95 if n == 60 and k[1] == 'USDJPY' else 1.90
                    a[k[0] + ' 約定'] += f; a[k[0] + ' 勝ち'] += f * won; a[k[0] + ' 損益'] += f * (up * won - 1)
            st = new; t += GAP
    return a
if __name__ == '__main__':
    base = run('なし'); print('%d 日・%d 本。いまの仲値だけ: 約定 %.0f%%・勝率 %.1f%%・予定 1 本あたり %+.3f' % (base['日'], base['今 予定'], 100 * base['今 約定'] / base['今 予定'], 100 * base['今 勝ち'] / base['今 約定'], base['今 損益'] / base['今 予定']))
    for how, s, e in (('混ぜる', -11600, 10000), ('加わる', -15200, 10000), ('前だけ', -15200, NOW - 1), ('前だけ', -20000, NOW - 1), ('前だけ', -26000, NOW - 1), ('後だけ', NOW, 20000)):
        for n in (60, 180): a = run(how, s, e, n); print('%s %+.1f 秒〜%+.1f 秒 %d 分: 短い脚 約定 %.0f%%・勝率 %.1f%%・予定 1 本あたり %+.3f | いまの仲値 %+.3f(差 %+.3f、勝ち %+.1f 本)' % (how, s / 1000, e / 1000, n // 60, 100 * a['短 約定'] / a['短 予定'], 100 * a['短 勝ち'] / a['短 約定'], a['短 損益'] / a['短 予定'], a['今 損益'] / a['今 予定'], (a['今 損益'] - base['今 損益']) / a['今 予定'], a['今 勝ち'] - base['今 勝ち']))

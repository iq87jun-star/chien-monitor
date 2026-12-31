#!/usr/bin/env python3
"""Q247 の (A4) 約定の確かめ: Deriv の公開のティックで、シドニー 9:55 に下を買う時刻を遅らせた時の勝率を数える(2026-04-06〜10-02、AUDJPY・AUDUSD。シドニーの月曜は Deriv が開く前なので入らない)。発注はしない。
値の決まり: 時刻 t の値 = t 以前の最後のティック(20 秒より古ければ数えない)。勝ち = 最小の桁で 1 つ以上下がった時だけ。判定 = 買った時から 5 分後(短期の商品、分岐 52.63%)と、10:00:00 ちょうど(15 分の商品、分岐 54.05%)。
並べるだけ: 1・3 分後の判定、買う直前 5 秒の値の幅が 0.5 pip 以上の割合(本番の拒否の型、Q172)、9:55:00 からの平均の動き。
使い方: python3 -I -B q247_ticks.py <ティックのフォルダー>"""
import sys, os, json, bisect, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
SY = ZoneInfo('Australia/Sydney'); K = {}; bad = 0
for p in ('AUDJPY', 'AUDUSD'):
    k = 1000 if p.endswith('JPY') else 100000
    for l in open(os.path.join(sys.argv[1], 'frx' + p + '.jsonl')):
        o = json.loads(l); d = dt.datetime.fromtimestamp(o['a'] + 65, SY); assert (d.hour, d.minute, d.second) == (9, 55, 0), d
        if len(o['times']) < 200: bad += 1; continue
        K[(p, d.date())] = (o['a'] + 65, o['times'], [round(float(x) * k) for x in o['prices']])
def at(k, sec):
    b, t, x = K[k]; i = bisect.bisect_right(t, b + sec) - 1; return None if i < 0 or b + sec - t[i] > 20 else x[i]
def rng(k, sec):
    b, t, x = K[k]; i, j = bisect.bisect_left(t, b + sec - 5), bisect.bisect_right(t, b + sec); return max(x[i:j]) - min(x[i:j]) if j > i else None
def sh(S, be): n = len(S); w = sum(S); return '%.1f%%(%d/%d)' % (100 * w / n, w, n) + ('○' if w / n >= be else '×')
days = sorted({d for _, d in K}); print('日', len(days), days[0], '〜', days[-1], '| 回', len(K), '| ティックの足りない窓', bad); OFF = (-10, -5, -3, 0, 1, 3, 5, 10, 20, 30)
def tab(nm, f, be, ps=('AUDJPY', 'AUDUSD')): print('  %-26s ' % nm + ' | '.join('%+d秒 %s' % (o, sh([int(a - b >= 1) for k in K if k[0] in ps for a, b in [f(k, o)] if a is not None and b is not None], be)) for o in OFF))
tab('5 分後(1.90)', lambda k, o: (at(k, o), at(k, o + 300)), 1 / 1.9); tab('10:00:00 の判定(1.85)', lambda k, o: (at(k, o), at(k, 300)), 1 / 1.85)
for n in (60, 180): tab('%d 分後(並べるだけ)' % (n // 60), lambda k, o: (at(k, o), at(k, o + n)), 1 / 1.9)
for p in ('AUDJPY', 'AUDUSD'): tab(p + ' 5 分後', lambda k, o: (at(k, o), at(k, o + 300)), 1 / 1.9, (p,))
for o in (0, 1, 3, 5, 10): r = [rng(k, o) for k in K]; r = [x for x in r if x is not None]; print('  直前 5 秒の幅が 0.5 pip 以上 %+d秒 %.0f%%(中央値 %.1f pip、%d)' % (o, 100 * sum(x >= 5 for x in r) / len(r), sorted(r)[len(r) // 2] / 10, len(r)))
for p in ('AUDJPY', 'AUDUSD'): print('  9:55:00 からの平均の動き(pip) %s ' % p + ' '.join('%+d秒 %+.2f' % (q, sum(v) / len(v) / 10) for q in (-60, -30, 5, 10, 30, 60, 120, 150, 180, 240, 270, 300, 330, 360, 420, 480, 600, 900) for v in [[at(k, q) - at(k, 0) for k in K if k[0] == p and at(k, q) is not None and at(k, 0) is not None]] if v))

#!/usr/bin/env python3
"""Q241 の約定の確かめのうち、もう分かっている時刻(仲値・ロンドン 16:00・シドニー 9:55・NZDJPY の受渡日の段)に入らない 2 セル: GBPJPY 9:30 JST の 3 分の上(直前 5 分 下げ)、GBPJPY ロンドン 0:00 の 3 分の下(直前 60 分 上げ)。Deriv の公開のティック(2025-12-29〜2026-12-24)で、買う時刻を遅らせた時の勝率を並べる(登録は 1 秒と 3 秒)。条件に当たる回は Deriv の 1 分足で選んである。
値の決まり: 時刻 t の値 = t 以前の最後のティック(20 秒より古ければ数えない)。勝ち = 最小の桁で 1 つ以上動いた時だけ。分岐 52.63%。
使い方: python3 -I -B q241_ticks.py <ティックのフォルダー>"""
import sys, os, json, bisect, datetime as dt
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
J = ZoneInfo('Asia/Tokyo'); L = ZoneInfo('Europe/London'); K = []; bad = 0
for l in open(os.path.join(sys.argv[1], 'frxGBPJPY.jsonl')):
    o = json.loads(l); b = o['a'] + 20; j, u = dt.datetime.fromtimestamp(b, J), dt.datetime.fromtimestamp(b, L); c = 'A' if (j.hour, j.minute) == (9, 30) else 'B' if (u.hour, u.minute) == (0, 0) else None; assert c, (j, u)
    if len(o['times']) < 60: bad += 1; continue
    K.append((c, b, j.hour, o['times'], [round(float(x) * 1000) for x in o['prices']]))
def at(k, sec): t = k[3]; i = bisect.bisect_right(t, k[1] + sec) - 1; return None if i < 0 or k[1] + sec - t[i] > 20 else k[4][i]
print('ティックの足りない窓', bad)
for nm, f, sg in (('9:30 JST 3 分の上', lambda k: k[0] == 'A', 1), ('ロンドン 0:00 3 分の下', lambda k: k[0] == 'B', -1), ('  うち 9:00 JST(冬)', lambda k: k[0] == 'B' and k[2] == 9, -1), ('  うち 8:00 JST(夏)', lambda k: k[0] == 'B' and k[2] == 8, -1)):
    G = [k for k in K if f(k)]
    for n in (180, 60, 300):
        r = []
        for o in (0, 1, 3, 5, 10, 30):
            S = [int(sg * (b - a) >= 1) for k in G for a, b in [(at(k, o), at(k, o + n))] if a is not None and b is not None]; r.append('%+d秒 %.1f%%(%d/%d)' % (o, 100 * sum(S) / max(1, len(S)), sum(S), len(S)))
        print('  %-22s %d 分後 ' % (nm, n // 60) + ' | '.join(r))

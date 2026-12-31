#!/usr/bin/env python3
"""Q239・Q240 の脚の 1 本ずつを json に書き出す(q239_portfolio.py 用)。定義は q239_nakane_fd.py のものをそのまま使う。
使い方: python3 -I -B q239_export_legs.py <7 通貨の npz> <gspc_daily.json> <to_live.py のある場所> <出力 json>"""
import sys, json, os
sys.dont_write_bytecode = True
ARG = sys.argv[:]; src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'q239_nakane_fd.py'), encoding='utf-8').read(); src = src[:src.index("def stat(S, k):")]; sys.argv = ARG[:4]; exec(compile(src, 'defs', 'exec')); out = {}
M = [r for r in R if r[2] and r[1] in P3 and r[3] + r[4]]; out['仲値の直前の上 9:49→5分'] = [[str(q[0]), int(q[5][5]), .9] for q in Q if q[2] and q[1] in P3]
for n in (1, 3, 5): out['仲値の直後の下 %d分' % n] = [[str(r[0]), int(r[5][n]), PAY(r[1], n) - 1] for r in M]
json.dump(out, open(ARG[4], 'w'), ensure_ascii=False); print({k: (len(v), '%.1f%%' % (100 * sum(x[1] for x in v) / len(v))) for k, v in out.items()})

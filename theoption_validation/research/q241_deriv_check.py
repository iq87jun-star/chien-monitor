#!/usr/bin/env python3
"""Q241 の「別の出どころ」の確かめ: 通ったセルを、Deriv の公開の 1 分足(2025-12-29〜2026-12-24)だけで条件も勝ち負けも数え直し、FXCM の同じ回と比べる。
登録の線: Deriv の側の勝率が分岐以上、かつ FXCM の同じ回と勝ち負けが 80% 以上一致。FXCM が Deriv で埋まっている日は、一致の計算から外す。
使い方: python3 -I -B q241_deriv_check.py <FXCM の npz> <Deriv だけの npz> <to_live.py のある場所> <q241_passed.json> <出力 json>"""
import sys, os, json, datetime as dt
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import q241_fd_scan as Q
F, V, OPS, PAS, OUT = sys.argv[1:6]; sys.path.insert(0, OPS); import to_live
D = dt.date; d0, d1 = (D(2025, 12, 29) - D(2012, 1, 1)).days, (D(2026, 12, 24) - D(2012, 1, 1)).days
J = json.load(open(PAS)); cells = [tuple(k) for k in J['passed']]; thin = [tuple(k) for k in J['thin'] if tuple(k) not in cells]; SL = {ck: Q.slots(tz, to_live.is_gotobi) for ck, tz in Q.CLK}
ZF, ZV = np.load(F), np.load(V); out = []; cache = {}
def px(z, p):
    o, c = z[p + '_o'].astype(np.int64), z[p + '_c'].astype(np.int64); has = o >= 0; idx = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]; return v
def get(p, ck):
    if (p, ck) in cache: return cache[(p, ck)]
    if ('v', p) not in cache:
        for k in [k for k in cache if k[0] == 'v' or k[0] != p]: del cache[k]
        w = ZF[p + '_w'].astype(np.int64); s = ZF[p + '_s']; med = float(np.median(w[(np.arange(len(w)) % 60 == 0) & (s == 1)])); cache[('v', p)] = (px(ZF, p), px(ZV, p), w > 3 * med, s)
    vf, vd, wide, src = cache[('v', p)]; T, S, W, UD, G = SL[ck]; k = (UD >= d0) & (UD <= d1); T, S, W, G = T[k], S[k], W[k], G[k]; r = []
    for v in (vf, vd):
        e = v[T]; ev = e >= 0; sg = {}
        for q in (5, 15, 60): x = v[T - q]; ok = ev & (x >= 0); df = np.where(ok, e - x, 0); sg[q] = np.where(df >= 2, 1, np.where(df <= -2, -1, 0))
        r.append((e, [ev] + [ev & (W == w) for w in range(5)] + [sg[q] == s for q in (5, 15, 60) for s in (1, -1)] + [None] * 4 + [ev & G]))
    cache[(p, ck)] = (T, S, r, vf, vd, wide, src); return cache[(p, ck)]
for tag, L_ in (('通過', cells), ('薄い段', thin)):
    for k in sorted(L_, key=lambda k: (k[0], k[1], k[2])):
        p, ck, s, L, c, dr = k
        if p == 'NZDJPY': out.append(dict(k=list(k), tag=tag, wait=True)); continue
        T, S, ((ef, Cf), (ed, Cd)), vf, vd, wide, src = get(p, ck); on = S == s; sg = 1 if dr == '上' else -1; xf, xd = vf[T + L], vd[T + L]
        md = on & Cd[c] & (ed >= 0) & (xd >= 0); wd = sg * (xd - ed) >= 2; mf = on & Cf[c] & (ef >= 0) & (xf >= 0) & ~wide[T] & ~wide[T + L]; wf = sg * (xf - ef) >= 2
        own = (src[T] == 1) & (src[T + L] == 1); both = md & mf & own; a = md & on; out.append(dict(k=list(k), tag=tag, nd=int(md.sum()), wd=int((wd & md).sum()), nf=int((mf & own).sum()), wf=int((wf & mf & own).sum()), nb=int(both.sum()), agree=int(((wd == wf) & both).sum()), cond_only=int((mf & own & ~md).sum())))
json.dump(out, open(OUT, 'w'), ensure_ascii=False); ok = lambda r: not r.get('wait') and r['nd'] and r['wd'] / r['nd'] >= Q.be(r['k'][0], r['k'][3]) and r['nb'] and r['agree'] / r['nb'] >= .8
for tag in ('通過', '薄い段'):
    R = [r for r in out if r['tag'] == tag]; W = [r for r in R if r.get('wait')]; A = [r for r in R if ok(r)]; print('== %s %d: 確かめも通過 %d、落ちた %d、確かめ待ち(NZDJPY)%d' % (tag, len(R), len(A), len(R) - len(A) - len(W), len(W)))
    if len(R) > len(W): T_ = [r for r in R if not r.get('wait')]; print('   合計: Deriv 側 %.1f%%(%d)、一致 %.1f%%(%d)' % (100 * sum(r['wd'] for r in T_) / sum(r['nd'] for r in T_), sum(r['nd'] for r in T_), 100 * sum(r['agree'] for r in T_) / sum(r['nb'] for r in T_), sum(r['nb'] for r in T_)))
    for r in sorted(R, key=lambda r: (r['k'][1], r['k'][2], r['k'][0], r['k'][3])):
        if r.get('wait'): continue
        p, ck, s, L, c, dr = r['k']; print('  %s %s %s %s %d分 %s → %s | Deriv %.1f%%(%d) FXCM 自身の日 %.1f%%(%d) 一致 %.1f%%(%d)' % ('○' if ok(r) else '×', ck, Q.hm(s), p, L, Q.CN[c], dr, 100 * r['wd'] / max(1, r['nd']), r['nd'], 100 * r['wf'] / max(1, r['nf']), r['nf'], 100 * r['agree'] / max(1, r['nb']), r['nb']))

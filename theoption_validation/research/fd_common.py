#!/usr/bin/env python3
"""Q286〜Q289 で共通に使う部品: 1 分の値の表の読み込み、時計、数え方。単独では動かさない。
表は 2 つ。(1) q239_build_table.py の npz = 2012 年からの FXCM の 1 分足(買値 + 売値の整数。1 pip = 20)。(2) q247_hist_table.py の npz = 2003〜2011 年の HistData の 1 分足(買値だけの整数。1 pip = 10)。
値の決まり: at() = その分に始まる足の始値、無ければ直前 10 分以内の最後の足の終値、無ければ無し(Q241 と同じ)。before() = その分より前に始まった最後の足の終値(10 分以内)= その時刻の直前の最後の値。"""
import datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
D = dt.date; U = dt.timezone.utc; DAY = dt.timedelta(days=1); JST, LDN, NYC, SYD = (ZoneInfo(z) for z in ('Asia/Tokyo', 'Europe/London', 'America/New_York', 'Australia/Sydney'))
class Bars:
    """1 通貨の 1 分の値。tick = 0.1 pip にあたる整数の大きさ"""
    def __init__(s, npz, p, walk=None):
        Z = np.load(npz); o, c = Z[p + '_o'].astype(np.int64), Z[p + '_c'].astype(np.int64); s.t0 = int(Z['t0']); s.n = len(o); s.tick = 2 if p + '_w' in Z.files else 1; i = np.arange(s.n); has = o >= 0
        if walk is not None:                                                            # 試し運転: 1 分ごとの動きの向きをでたらめに置き換える(どの足があるかは変えない)
            f = np.where(has, c, 0); q = np.maximum.accumulate(np.where(has, i, 0)); f = np.where(has[q], c[q], c[has][0]); r = f[0] + np.cumsum(np.diff(f, prepend=f[0]) * walk.choice((-1, 1), s.n)); r = r - r.min() + 1000; o = np.where(has, np.r_[r[0], r[:-1]], -1); c = np.where(has, r, -1)
        last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; near = i - prev <= 10; s.v = np.where(has, o, np.where(near, c[np.maximum(prev, 0)], -1)); s.b = np.where(near, c[np.maximum(prev, 0)], -1); s.has = has
        s.wide = Z[p + '_w'] > 3 * float(np.median(Z[p + '_w'][(i % 60 == 0) & (Z[p + '_s'] == 1)])) if s.tick == 2 else np.zeros(s.n, bool); s.src = Z[p + '_s'] if s.tick == 2 else has.astype(np.int8)
    def ix(s, d, hh, mm, tz): return int(dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=tz).timestamp()) // 60 - s.t0
    def at(s, i): return int(s.v[i]) if 0 <= i < s.n else -1
    def before(s, i): return int(s.b[i]) if 0 <= i < s.n else -1
def weekdays(a, b):
    while a <= b:
        if a.weekday() < 5: yield a
        a += DAY
def rate(S, be):
    """S = [(日, 勝ち 1/0)]。注文ごとの勝率と、日でまとめた誤差(pt)・z(分岐に対して)"""
    n = len(S)
    if not n: return dict(n=0, w=0, d=0, p=float('nan'), se=float('nan'), z=float('nan'))
    w = sum(x[1] for x in S); q = w / n; y = {}
    for d, x in S: y[d] = y.get(d, 0.0) + x - q
    se = sum(v * v for v in y.values()) ** .5 / n; return dict(n=n, w=w, d=len(y), p=100 * q, se=100 * se, z=(q - be) / se if se else float('nan'))
def daily(S, be):
    """1 日の値 = その日の勝ちの平均。日の値の平均(%)と z(分岐に対して、標準偏差は n − 1)"""
    y = {}
    for d, x in S: y.setdefault(d, []).append(x)
    v = np.array([np.mean(x) for x in y.values()]); n = len(v)
    if not n: return dict(n=0, w=0, d=0, p=float('nan'), se=float('nan'), z=float('nan'))
    se = v.std(ddof=1) / n ** .5 if n > 1 else float('nan'); return dict(n=len(S), w=sum(x[1] for x in S), d=n, p=100 * v.mean(), se=100 * se, z=(v.mean() - be) / se if se else float('nan'))
def gap(A, B):
    """2 つの組の勝率の差(pt)、誤差、z。どちらも日でまとめた誤差"""
    a, b = rate(A, 0), rate(B, 0); se = (a['se'] ** 2 + b['se'] ** 2) ** .5; return a['p'] - b['p'], se, (a['p'] - b['p']) / se if se else float('nan')

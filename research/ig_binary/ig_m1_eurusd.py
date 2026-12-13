"""EURUSD 07:00 の回(NY 17:00)「開始までに下げた → HIGH」を詳しく見る(1 分足)。
入る遅れ(0〜10 分)、年ごと、GBPUSD HIGH と同じ日に出る割合、値段の差が広い場合。
使い方: python3 -I ig_m1_eurusd.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]; sys.argv = sys.argv[:1]
import m1
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY, CUT = dt.timedelta(minutes=1), dt.timedelta(days=1), dt.date(2021, 7, 1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def pnl(a, b, sig, Hh, pip=.0001):
    K = round(a / pip / (10 / 3)) * (10 / 3) * pip
    return (100 if b >= K - 1e-9 else 0) - min(100.0, 100 * N(math.log(a / K) / sig) + Hh)
def line(lab, v):
    n = len(v); pl = [x[1] for x in v]; m = sum(pl) / n; A = [x[1] for x in v if x[0] < CUT]; B = [x[1] for x in v if x[0] >= CUT]
    yr = collections.defaultdict(float)
    for x in v: yr[x[0].year] += x[1]
    print("  %s: n%d(月 %.1f 回)勝率 %.1f%% 1回 %+.1f pt t%.1f(前半 %+.1f / 後半 %+.1f)赤字の年 %d/%d"
          % (lab, n, n / 131, 100 * sum(p > 0 for p in pl) / n, m, m / (statistics.pstdev(pl) / math.sqrt(n)), sum(A) / len(A), sum(B) / len(B), sum(y < 0 for y in yr.values()), len(yr)))
    return yr
a_ = m1.load(D, "EURUSD"); g_ = m1.load(D, "GBPUSD"); KS = (0, 1, 2, 3, 5, 10)
for L, big in ((15, False), (5, False), (15, True), (60, False)):
    hist = {k: [] for k in KS}; mv = []; res = {(k, H): [] for k in KS for H in (6.7, 10.0)}; gm = []; both = [0, 0]
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); a, q, b = m1.at(a_, s), m1.at(a_, s - L * MN), m1.at(a_, s + 120 * MN)
            if a and q and b:
                x = math.log(a / q); ok = x < 0 and (not big or (len(mv) >= 60 and -x > statistics.median(mv[-60:])))
                ga, gq = m1.at(g_, s), m1.at(g_, s - 60 * MN); gs = False
                if ga and gq:
                    gx = math.log(ga / gq); gs = len(gm) >= 60 and gx < 0 and -gx > statistics.median(gm[-60:]); gm.append(abs(gx))
                if ok and len(hist[0]) >= 60: both[0] += 1; both[1] += gs
                for k in KS:
                    e = m1.at(a_, s + k * MN)
                    if not e: continue
                    if ok and len(hist[k]) >= 60:
                        for H in (6.7, 10.0): res[(k, H)].append((d, pnl(e, b, statistics.pstdev(hist[k][-60:]), H)))
                    hist[k].append(math.log(b / e))
                mv.append(abs(x))
        d += DAY
    print("■ 開始の %d 分前から下げた%s → HIGH | GBPUSD HIGH と同じ日 %.0f%%" % (L, "(中央値より大)" if big else "", 100 * both[1] / both[0]))
    for k in KS: yr = line("%2d 分後" % k, res[(k, 6.7)]); 
    line(" 2 分後・差 10", res[(2, 10.0)])
    yr = collections.defaultdict(float)
    for dd, p in res[(2, 6.7)]: yr[dd.year] += p
    print("  年ごと(2 分後、pt): " + " ".join("%d:%+.0f" % (y, yr[y]) for y in sorted(yr)))

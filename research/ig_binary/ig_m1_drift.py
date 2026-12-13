"""07:00 の回(NY 17:00〜19:00)に、合図と関係なく値が一方向へ動く癖があるかを見る(1 分足の中値)。
合図なしで毎日 HIGH / LOW を買った場合の成績(差 6.7)、値動きの平均、年ごとの向き。
候補の成績を「毎日の癖の分」と「合図の分」に分ける: 合図の日 と 合図でない日 の同じ向きの成績を並べる。
使い方: python3 -I ig_m1_drift.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]; sys.argv = sys.argv[:1]
import m1
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY = dt.timedelta(minutes=1), dt.timedelta(days=1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def tt(v): m = sum(v) / len(v); return m, m / (statistics.pstdev(v) / math.sqrt(len(v)))
CAND = {"USDJPY": (240, "LOW", False), "GBPJPY": (60, "LOW", True), "GBPUSD": (60, "HIGH", True), "EURUSD": (15, "HIGH", False)}
for pair, pip in (("USDJPY", .01), ("GBPJPY", .01), ("EURJPY", .01), ("AUDJPY", .01), ("EURUSD", .0001), ("GBPUSD", .0001), ("AUDUSD", .0001)):
    a_ = m1.load(D, pair); out = []
    for k in (0, 2, 30):
        hist = []; hi = []; mvp = []; yr = collections.defaultdict(list); mv = []; sig = {True: [], False: []}
        d = dt.date(2016, 1, 4)
        while d < dt.date(2026, 12, 4):
            if d.weekday() < 4:
                s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); e, b, a = m1.at(a_, s + k * MN), m1.at(a_, s + 120 * MN), m1.at(a_, s)
                if e and b and a:
                    if len(hist) >= 60:
                        sg = statistics.pstdev(hist[-60:]); K = round(e / pip / (10 / 3)) * (10 / 3) * pip; fair = 100 * N(math.log(e / K) / sg); pay = 100 if b >= K - 1e-9 else 0
                        hi.append(pay - fair); mvp.append((b - e) / pip); yr[d.year].append((b - e) / pip)
                        if pair in CAND and k == 2:
                            L, side, big = CAND[pair]; q = m1.at(a_, s - L * MN)
                            if q and q != a:
                                x = math.log(a / q); ok = ((x > 0) == (side == "LOW")) and (not big or (len(mv) >= 60 and abs(x) > statistics.median(mv[-60:])))
                                sig[ok].append((pay - fair - 6.7) if side == "HIGH" else (fair - 6.7 - pay))
                    hist.append(math.log(b / e))
                    if pair in CAND and k == 2:
                        q = m1.at(a_, s - CAND[pair][0] * MN)
                        if q and q != a: mv.append(abs(math.log(a / q)))
            d += DAY
        m, t = tt(hi); mp, tp = tt(mvp)
        out.append("%2d 分後から: 毎日 HIGH の理論値との差 %+.1f pt(t%.1f)・値動き %+.2f pip(t%.1f)" % (k, m, t, mp, tp))
        if k == 2:
            ys = " ".join("%d:%+.1f" % (y, sum(v) / len(v)) for y, v in sorted(yr.items()))
            if pair in CAND: cs = "合図の日 %+.1f pt(n%d)/ 合図でない日に同じ向き %+.1f pt(n%d)" % (sum(sig[True]) / len(sig[True]), len(sig[True]), sum(sig[False]) / len(sig[False]), len(sig[False]))
    print("■", pair); [print("  " + o) for o in out]; print("  年ごとの値動き(2 分後から、pip): " + ys)
    if pair in CAND: print("  候補(%s、2 分後): %s" % (CAND[pair][1], cs))

"""仲値(ゴトー日)を IG の回に置く型の詳しい確認(1 分足)。夏時間 = 08:00〜10:00 の回の終わり、冬時間 = 09:00〜11:00 の回の途中。
入る時刻(09:53〜09:57)、通貨、直前の上げの条件、売値と買値の差(片側 6.7 / 10 / 15)を変える。LOW =「以上に上昇」を売る。
使い方: python3 -I ig_nakane.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, calendar, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]
import m1
from zoneinfo import ZoneInfo
NY, JST = ZoneInfo("America/New_York"), ZoneInfo("Asia/Tokyo")
CUT, MN = dt.date(2021, 7, 1), dt.timedelta(minutes=1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def gotobi(d):
    last = calendar.monthrange(d.year, d.month)[1]; s = set()
    for t in (5, 10, 15, 20, 25, last):
        x = dt.date(d.year, d.month, t)
        while x.weekday() >= 5: x -= dt.timedelta(days=1)
        s.add(x)
    return d in s
def pnl_low(a, b, sig, pip, h):
    K = round(a / pip / (10 / 3)) * (10 / 3) * pip
    fair = 100 * N(math.log(a / K) / sig); pay = 100 if b >= K - 1e-9 else 0
    return max(0.0, fair - h) - pay, pay == 0
def show(lab, v):
    n = len(v)
    if n < 30: print("  %s: n%d(少ない)" % (lab, n)); return
    pl = [x[1] for x in v]; A = [x[1] for x in v if x[0] < CUT]; B = [x[1] for x in v if x[0] >= CUT]
    yr = collections.defaultdict(float)
    for x in v: yr[x[0].year] += x[1]
    print("  %s: n%d 勝率 %.1f%% 1回 %+.1f pt(前半 %+.1f / 後半 %+.1f) t%.1f 赤字の年 %d/%d"
          % (lab, n, 100 * sum(x[2] for x in v) / n, sum(pl) / n, sum(A) / max(1, len(A)), sum(B) / max(1, len(B)), (sum(pl) / n) / (statistics.pstdev(pl) / math.sqrt(n)), sum(y < 0 for y in yr.values()), len(yr)))
def run(pair, minute, season, up_from, h, only_gotobi=True):
    A = m1.load(D, pair); pip = 0.01; out = []; hist = []
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 5:
            e_t = dt.datetime(d.year, d.month, d.day, 9, minute, tzinfo=JST); winter = not bool(e_t.astimezone(NY).dst())
            if winter == (season == "冬"):
                end = dt.datetime(d.year, d.month, d.day, 11 if winter else 10, 0, tzinfo=JST)
                e, b = m1.at(A, e_t, 5), m1.at(A, end, 5)
                if e and b:
                    if gotobi(d) == only_gotobi and len(hist) >= 60:
                        ok = True
                        if up_from:
                            r0 = m1.at(A, dt.datetime(d.year, d.month, d.day, up_from[0], up_from[1], tzinfo=JST), 5); ok = bool(r0 and e > r0)
                        if ok: out.append((d,) + pnl_low(e, b, statistics.pstdev(hist[-60:]), pip, h))
                    hist.append(math.log(b / e))
        d += dt.timedelta(days=1)
    return out
print("== 夏時間(09:5x に入り 10:00 判定)USDJPY、片側 6.7")
for m in (53, 54, 55, 56, 57): show("09:%d に入る(条件なし)" % m, run("USDJPY", m, "夏", None, 6.7))
for uf, nm in (((9, 30), "09:30 から上げ"), ((9, 0), "09:00 から上げ"), ((9, 45), "09:45 から上げ"), ((7, 0), "07:00 から上げ")):
    show("09:55 に入る、%s" % nm, run("USDJPY", 55, "夏", uf, 6.7))
print("== 夏時間、09:55、09:30 から上げた日、売値と買値の差を変える")
for h in (6.7, 10, 15, 20): show("片側 %.1f" % h, run("USDJPY", 55, "夏", (9, 30), h))
print("== 夏時間、09:55、条件なし、差を変える")
for h in (10, 15): show("片側 %.1f" % h, run("USDJPY", 55, "夏", None, h))
print("== 夏時間、ほかの通貨(09:55、片側 6.7)")
for p in ("EURJPY", "GBPJPY", "AUDJPY"):
    show("%s 条件なし" % p, run(p, 55, "夏", None, 6.7)); show("%s 09:30 から上げ" % p, run(p, 55, "夏", (9, 30), 6.7))
print("== 冬時間(09:55 に入り 11:00 判定)USDJPY、片側 6.7")
show("条件なし", run("USDJPY", 55, "冬", None, 6.7)); show("09:30 から上げ", run("USDJPY", 55, "冬", (9, 30), 6.7))
print("== 参考: ゴトー日以外(夏、09:55、09:30 から上げ)")
show("USDJPY", run("USDJPY", 55, "夏", (9, 30), 6.7, only_gotobi=False))

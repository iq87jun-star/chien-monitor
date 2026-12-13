"""プロップの枝の「水曜のロール(金利差の門 2.0pp)」を IG の 2 時間の回に置く(1 分足)。
仕組み: NY 水曜 17:00 の日替わりでスワップが 3 日分付く。金利の高い通貨を買っていた側が日替わりの後に手じまい、値が下がる。
形: NY 水曜の回で、金利差(政策金利、表はプロップの枝の q20 の RATES)が 2.0pp 以上の通貨を、金利の高い側が下がる向きに持つ
(円クロスと USDJPY は LOW、EURUSD は金利差が逆なら HIGH)。合図は曜日と金利差だけ。
事前に決めた主の形: NY 17:00 の回(日本時間 木曜 07:00・夏は 06:00)、開始の 2 分後に入る、門 2.0pp。ほかは参考。
使い方: python3 -I ig_roll.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, bisect, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]; sys.argv = sys.argv[:1]
import m1
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rates_tbl.py")).read())
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY, CUT, Hh = dt.timedelta(minutes=1), dt.timedelta(days=1), dt.date(2021, 7, 1), 6.7
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def rate(c, d):
    ds = [dt.date.fromisoformat(x) for x, _ in RATES[c]]; i = bisect.bisect_right(ds, d) - 1
    return RATES[c][i][1] if i >= 0 else None
def show(lab, v):
    n = len(v)
    if n < 30: print("    %s: n%d(少ない)" % (lab, n)); return
    pl = [x[1] for x in v]; m = sum(pl) / n; A = [x[1] for x in v if x[0] < CUT]; B = [x[1] for x in v if x[0] >= CUT]; yr = collections.defaultdict(float)
    for x in v: yr[x[0].year] += x[1]
    print("    %s: n%d 勝率 %.1f%% 1回 %+.1f pt t%.1f(前半 %+.1f n%d / 後半 %+.1f n%d)赤字の年 %d/%d"
          % (lab, n, 100 * sum(p > 0 for p in pl) / n, m, m / (statistics.pstdev(pl) / math.sqrt(n)), sum(A) / max(1, len(A)), len(A), sum(B) / max(1, len(B)), len(B), sum(y < 0 for y in yr.values()), len(yr)))
PAIRS = (("USDJPY", .01), ("GBPJPY", .01), ("AUDJPY", .01), ("EURJPY", .01), ("EURUSD", .0001), ("GBPUSD", .0001), ("AUDUSD", .0001))
pool = collections.defaultdict(list)
for pair, pip in PAIRS:
    a_ = m1.load(D, pair); res = collections.defaultdict(list); hist = collections.defaultdict(list)
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 4:
            r1, r2 = rate(pair[:3], d), rate(pair[3:], d); c = None if r1 is None or r2 is None else r1 - r2
            for hh in (15, 17, 19):
                s = dt.datetime(d.year, d.month, d.day, hh, tzinfo=NY); b = m1.at(a_, s + 120 * MN)
                for k in (0, 2, 5, 10, 30):
                    e = m1.at(a_, s + k * MN)
                    if not e or not b: continue
                    h = hist[(hh, k)]
                    if len(h) >= 60 and c:
                        sg = statistics.pstdev(h[-60:]); K = round(e / pip / (10 / 3)) * (10 / 3) * pip; fair = 100 * N(math.log(e / K) / sg); pay = 100 if b >= K - 1e-9 else 0
                        p = (max(0.0, fair - Hh) - pay) if c > 0 else (pay - min(100.0, fair + Hh))
                        g = "門 2.0pp" if abs(c) >= 2.0 else "金利差 2.0pp 未満"; w = "水" if d.weekday() == 2 else "水以外"
                        res[(hh, k, g, w)].append((d, p))
                        if g == "門 2.0pp" and w == "水" and pair in ("USDJPY", "GBPJPY", "AUDJPY", "EURJPY"): pool[(hh, k)].append((d, p))
                    h.append(math.log(b / e))
        d += DAY
    print("■", pair, "(いまの金利差 %+.2fpp)" % (rate(pair[:3], dt.date(2026, 12, 4)) - rate(pair[3:], dt.date(2026, 12, 4))))
    print("  主の形: NY 水曜 17:00 の回・門 2.0pp")
    for k in (0, 2, 5, 10, 30): show("%2d 分後に入る" % k, res[(17, k, "門 2.0pp", "水")])
    v = res[(17, 2, "門 2.0pp", "水")]; yr = collections.defaultdict(list)
    for x in v: yr[x[0].year].append(x[1])
    print("    年ごと(2 分後、1回 pt・回数): " + " ".join("%d:%+.0f(%d)" % (y, sum(z) / len(z), len(z)) for y, z in sorted(yr.items())))
    print("  参考(2 分後)")
    show("水曜 17:00・金利差 2.0pp 未満", res[(17, 2, "金利差 2.0pp 未満", "水")]); show("水曜以外 17:00・門 2.0pp", res[(17, 2, "門 2.0pp", "水以外")])
    show("水曜 15:00 の回・門 2.0pp", res[(15, 2, "門 2.0pp", "水")]); show("水曜 19:00 の回・門 2.0pp", res[(19, 2, "門 2.0pp", "水")])
print("■ 円の 4 通貨をまとめる(門が開いた通貨を全部、同じロット数)")
for hh in (17, 19):
    for k in (0, 2, 5): show("NY 水曜 %d:00 の回・%d 分後" % (hh, k), pool[(hh, k)])

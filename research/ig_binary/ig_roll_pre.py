"""ロールの前後の回を全部見る(1 分足、2012〜2026)。金利差 2.0pp 以上の円の通貨(USDJPY・GBPJPY・AUDJPY)。
NY の曜日ごと・回ごとに、合図なしで HIGH / LOW を持った成績(開始の 2 分後に入る)。
ねらい: 水曜の日替わりの前(スワップ 3 日分を受け取るための買い)と後(手じまいの売り)が、どの回に出るか。火曜・木曜も対照として並べる。
使い方: python3 -I ig_roll_pre.py <FXCM の 1 分足のフォルダ> [差の片側]"""
import sys, os, math, statistics, collections, bisect, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
D = sys.argv[1]; Hh = float(sys.argv[2]) if len(sys.argv) > 2 else 6.7
import m1x as m1
exec(open(os.path.join(H, "rates_tbl.py")).read()); exec(open(os.path.join(H, "rates_old.py")).read())
for c, v in RATES_OLD.items(): RATES[c] = sorted(set(v + RATES[c]))
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY, CUT = dt.timedelta(minutes=1), dt.timedelta(days=1), dt.date(2023, 7, 1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def rate(c, d):
    ds = [dt.date.fromisoformat(x) for x, _ in RATES[c]]; i = bisect.bisect_right(ds, d) - 1
    return RATES[c][i][1]
res = collections.defaultdict(list); HRS = (1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23)
for pair in ("USDJPY", "GBPJPY", "AUDJPY"):
    a_ = m1.load(D, pair); hist = collections.defaultdict(list); d = dt.date(2012, 1, 2)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 5:
            g = rate(pair[:3], d) - rate("JPY", d) >= 2.0
            for hh in HRS:
                if d.weekday() == 4 and hh >= 17: continue
                s = dt.datetime(d.year, d.month, d.day, hh, tzinfo=NY); e, b = m1.at(a_, s + 2 * MN), m1.at(a_, s + 120 * MN)
                if not e or not b: continue
                h = hist[hh]
                if g and len(h) >= 60:
                    sg = statistics.pstdev(h[-60:]); K = round(e / .01 / (10 / 3)) * (10 / 3) * .01
                    res[(d.weekday(), hh)].append((d, pair, 100 * N(math.log(e / K) / sg), 100 if b >= K - 1e-9 else 0))
                h.append(math.log(b / e))
        d += DAY
print("金利差 2.0pp 以上の 3 通貨・2 分後に入る・差の片側 %.1f pt。HIGH の 1 回あたり pt(t)/ LOW の 1 回あたり pt" % Hh)
print("回(NY 時間 → 冬の日本時間)" + "".join("%16s" % x for x in ("月", "火", "水", "木", "金")))
best = []
for hh in HRS:
    row = "  NY %02d:00 → %02d:00 " % (hh, (hh + 14) % 24)
    for wd in range(5):
        v = res[(wd, hh)]
        if len(v) < 50: row += "%16s" % "-"; continue
        x = [pay - fair for _, _, fair, pay in v]; m = sum(x) / len(x); t = m / (statistics.pstdev(x) / math.sqrt(len(x)))
        row += "  %+5.1f(%+4.1f)/%+5.1f" % (m - Hh, t, -m - Hh); best.append((abs(t), wd, hh, m, t, v))
    print(row)
print("t の大きい順(上位 6)。前半(〜2023-06)/ 後半、通貨ごと")
for _, wd, hh, m, t, v in sorted(best, reverse=True)[:6]:
    side = "HIGH" if m > 0 else "LOW"; sg = 1 if m > 0 else -1
    f = lambda z: (sum(sg * (pay - fair) for _, _, fair, pay in z) / len(z) - Hh) if z else float("nan")
    print("  NY %s曜 %02d:00 の回 %s: n%d 勝率 %.1f%% 1回 %+.1f pt t%.1f | 前半 %+.1f / 後半 %+.1f | %s"
          % ("月火水木金"[wd], hh, side, len(v), 100 * sum((pay == 100) == (sg > 0) for _, _, _, pay in v) / len(v), abs(m) - Hh, abs(t), f([z for z in v if z[0] < CUT]), f([z for z in v if z[0] >= CUT]),
             " ".join("%s %+.1f" % (p, f([z for z in v if z[1] == p])) for p in ("USDJPY", "GBPJPY", "AUDJPY"))))

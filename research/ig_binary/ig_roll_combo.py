"""2 つの形(GBPJPY LOW・GBPUSD HIGH)に木曜のロール(USDJPY・GBPJPY・AUDJPY の LOW)を足した成績。落ち込み 50 万円にそろえる。
期間は門が開いている 2022-01〜2026-12-04 でそろえる。木曜に GBPJPY の合図とロールが重なる日は、ロールの 1 本だけにする(二重に持たない)。
使い方: python3 -I ig_roll_combo.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, bisect, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]
import m1, ig_dd50 as B
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rates_tbl.py")).read())
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY, T0 = dt.timedelta(minutes=1), dt.timedelta(days=1), dt.date(2022, 1, 1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def rate(c, d):
    ds = [dt.date.fromisoformat(x) for x, _ in RATES[c]]; i = bisect.bisect_right(ds, d) - 1
    return RATES[c][i][1] if i >= 0 else 0
def roll(k, Hh, shift):
    out = {}
    for pair in ("USDJPY", "GBPJPY", "AUDJPY"):
        a_ = m1.load(D, pair); hist = []; r = {}; d = dt.date(2016, 1, 4)
        while d < dt.date(2026, 12, 4):
            if d.weekday() < 4:
                s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); e, b = m1.at(a_, s + k * MN), m1.at(a_, s + 120 * MN)
                if e and b:
                    if d.weekday() == 2 and rate(pair[:3], d) - rate("JPY", d) >= 2.0 and len(hist) >= 60 and d >= T0:
                        sg = statistics.pstdev(hist[-60:]); K = round(e / .01 / (10 / 3)) * (10 / 3) * .01
                        r[d] = max(0.0, 100 * N(math.log((e - shift * .01) / K) / sg) - Hh) - (100 if b >= K - 1e-9 else 0)
                    hist.append(math.log(b / e))
            d += DAY
        out[pair] = r
    return out
def rep(name, legs, w):
    tot = collections.defaultdict(float); n = win = 0
    for (lab, r), x in zip(legs, w):
        for d, p in r.items(): tot[d] += p * x; n += 1; win += p > 0
    ks = sorted(tot); eq = pk = dd = 0.0; mon = collections.defaultdict(float); yr = collections.defaultdict(float)
    for d in ks: eq += tot[d]; pk = max(pk, eq); dd = max(dd, pk - eq)
    s = 500 / dd; months = (dt.date(2026, 12, 4) - T0).days / 30.44
    for d in ks: mon[(d.year, d.month)] += tot[d] * s / 10; yr[d.year] += tot[d] * s / 10
    print("  %s: %s" % (name, "・".join("%s %.2f" % (l, x * s) for (l, _), x in zip(legs, w))))
    print("    月 %+.1f 万円(年 %+.0f 万円)・取引 月 %.1f 回・勝率 %.1f%%・赤字の月 %d/%d・最悪の月 %.1f 万円 | 年ごと: %s"
          % (eq * s / 10 / months, eq * s * 1.2 / months, n / months, 100 * win / n, sum(v < 0 for v in mon.values()), len(mon), min(mon.values()), " ".join("%d:%+.0f" % (y, v) for y, v in sorted(yr.items()))))
for Hh in (6.7, 10.0):
    for k in (0, 2, 5):
        R = B.run(k, Hh); G = {d: p for (d, h), p in R["G7"].items() if d >= T0}; P = {d: p for (d, h), p in R["P7"].items() if d >= T0}
        for shift in (0, 3):
            W = roll(k, Hh, shift); G2 = {d: p for d, p in G.items() if d not in W["GBPJPY"]}
            print("\n■ 差 %.1f pt・%d 分後に入る・IG の織り込み %d pip" % (Hh, k, shift))
            two = [("GBPJPY LOW", G), ("GBPUSD HIGH", P)]; rl = [("ロール USDJPY", W["USDJPY"]), ("ロール GBPJPY", W["GBPJPY"]), ("ロール AUDJPY", W["AUDJPY"])]
            if shift == 0: rep("2 つだけ", two, (1, 1))
            rep("ロールだけ", rl, (1, 1, 1))
            rep("2 つ + ロール(同じロット数)", [("GBPJPY LOW", G2), ("GBPUSD HIGH", P)] + rl, (1, 1, 1, 1, 1))
            rep("2 つ + ロール(ロールは半分)", [("GBPJPY LOW", G2), ("GBPUSD HIGH", P)] + rl, (1, 1, .5, .5, .5))

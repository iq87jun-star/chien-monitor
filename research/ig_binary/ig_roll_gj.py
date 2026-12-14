"""木曜のロール(USDJPY・GBPJPY・AUDJPY の LOW、門 2.0pp)+ GBPJPY LOW(07:00 の回、1 時間の大きな上げの後)。落ち込み 50 万円にそろえる。
期間: 15 年(2012-01〜2026-12-04)と直近(2022-01〜)。木曜に重なる日はロールの 1 本だけ。
使い方: python3 -I ig_roll_gj.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, bisect, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
D = sys.argv[1]
import m1x as m1
exec(open(os.path.join(H, "rates_tbl.py")).read()); exec(open(os.path.join(H, "rates_old.py")).read())
for c, v in RATES_OLD.items(): RATES[c] = sorted(set(v + RATES[c]))
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY, END = dt.timedelta(minutes=1), dt.timedelta(days=1), dt.date(2026, 12, 4)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def rate(c, d):
    ds = [dt.date.fromisoformat(x) for x, _ in RATES[c]]; i = bisect.bisect_right(ds, d) - 1
    return RATES[c][i][1]
def gotobi(d):
    import calendar
    last = calendar.monthrange(d.year, d.month)[1]; s = set()
    for t in (5, 10, 15, 20, 25, last):
        x = dt.date(d.year, d.month, t)
        while x.weekday() >= 5: x -= DAY
        s.add(x)
    return d in s
def low(e, b, sg, Hh, shift=0):
    K = round(e / .01 / (10 / 3)) * (10 / 3) * .01
    return max(0.0, 100 * N(math.log((e - shift * .01) / K) / sg) - Hh) - (100 if b >= K - 1e-9 else 0)
def build(k, Hh, shift):
    legs = {}
    for pair in ("USDJPY", "GBPJPY", "AUDJPY"):
        a_ = m1.load(D, pair); hist = []; mv = []; rl = {}; gj = {}; d = dt.date(2012, 1, 2)
        while d < END:
            if d.weekday() < 4:
                s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); a, q, b, e = m1.at(a_, s), m1.at(a_, s - 60 * MN), m1.at(a_, s + 120 * MN), m1.at(a_, s + k * MN)
                if a and q and b and e:
                    if len(hist) >= 60:
                        sg = statistics.pstdev(hist[-60:])
                        if d.weekday() == 2 and rate(pair[:3], d) - rate("JPY", d) >= 2.0: rl[d] = low(e, b, sg, Hh, shift)
                        elif pair == "GBPJPY" and a > q and len(mv) >= 60 and math.log(a / q) > statistics.median(mv[-60:]) and not gotobi(d + DAY): gj[d] = low(e, b, sg, Hh)
                    hist.append(math.log(b / e)); mv.append(abs(math.log(a / q)) if a != q else 0.0)
            d += DAY
        legs["ロール " + pair] = rl
        if pair == "GBPJPY": legs["GBPJPY LOW"] = gj
    return legs
def rep(name, legs, names, w, t0):
    tot = collections.defaultdict(float); n = win = 0
    for nm, x in zip(names, w):
        for d, p in legs[nm].items():
            if d >= t0: tot[d] += p * x; n += 1; win += p > 0
    ks = sorted(tot); eq = pk = dd = 0.0; mon = collections.defaultdict(float); yr = collections.defaultdict(float)
    for d in ks: eq += tot[d]; pk = max(pk, eq); dd = max(dd, pk - eq)
    s = 500 / dd; months = (END - t0).days / 30.44
    for d in ks: mon[(d.year, d.month)] += tot[d] * s / 10; yr[d.year] += tot[d] * s / 10
    print("  %s(%s): 月 %+.1f 万円(年 %+.0f 万円)月 %.1f 回 勝率 %.1f%% 赤字の月 %d/%d 最悪の月 %.1f 万円 赤字の年 %d/%d"
          % (name, "・".join("%s %.2f" % (nm.replace("ロール ", "R:"), x * s) for nm, x in zip(names, w)), eq * s / 10 / months, eq * s * 1.2 / months, n / months, 100 * win / n,
             sum(v < 0 for v in mon.values()), len(mon), min(mon.values()), sum(v < 0 for v in yr.values()), len(yr)))
    print("     年ごと(万円): " + " ".join("%d:%+.0f" % (y, v) for y, v in sorted(yr.items())))
RL = ["ロール USDJPY", "ロール GBPJPY", "ロール AUDJPY"]
SC = ((6.7, 0, 0), (6.7, 2, 0), (6.7, 2, 3), (6.7, 5, 0), (10.0, 2, 0), (10.0, 2, 3), (10.0, 5, 3))
if len(sys.argv) > 2: SC = tuple((float(sys.argv[2]), k, sh) for k, sh in ((0, 0), (2, 0), (5, 0), (2, 3), (5, 3)))   # 第 2 引数 = 差の片側
for Hh, k, shift in SC:
    L = build(k, Hh, shift)
    for t0, lab in ((dt.date(2012, 1, 1), "15 年"), (dt.date(2022, 1, 1), "2022 年〜")):
        print("\n■ 差 %.1f pt・%d 分後・IG の織り込み %d pip・%s" % (Hh, k, shift, lab))
        rep("GBPJPY LOW だけ", L, ["GBPJPY LOW"], (1,), t0); rep("ロールだけ", L, RL, (1, 1, 1), t0)
        rep("ロール + GBPJPY LOW(同じ)", L, RL + ["GBPJPY LOW"], (1, 1, 1, 1), t0); rep("ロール + GBPJPY LOW(LOW を 2 倍)", L, RL + ["GBPJPY LOW"], (1, 1, 1, 2), t0)

"""07:00 の回の候補を 2012 年からの 1 分足で確かめる(15 年)。年ごとの成績と、落ち込み 50 万円にそろえた 2 つの形。
使い方: python3 -I ig_m1_long07.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]
import m1x as m1
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY = dt.timedelta(minutes=1), dt.timedelta(days=1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def gotobi(d):
    import calendar
    last = calendar.monthrange(d.year, d.month)[1]; s = set()
    for t in (5, 10, 15, 20, 25, last):
        x = dt.date(d.year, d.month, t)
        while x.weekday() >= 5: x -= DAY
        s.add(x)
    return d in s
def pnl(a, b, sig, side, pip, Hh):
    K = round(a / pip / (10 / 3)) * (10 / 3) * pip
    fair = 100 * N(math.log(a / K) / sig); pay = 100 if b >= K - 1e-9 else 0
    return (max(0.0, fair - Hh) - pay) if side == "LOW" else (pay - min(100.0, fair + Hh))
CANDS = (("USDJPY LOW", "USDJPY", 240, "LOW", False, True, 0.01), ("GBPJPY LOW", "GBPJPY", 60, "LOW", True, True, 0.01), ("GBPUSD HIGH", "GBPUSD", 60, "HIGH", True, False, 0.0001))
R = {}
for lab, pair, L, side, big, skipg, pip in CANDS:
    a_ = m1.load(D, pair); hist = {0: [], 2: []}; mv = []; d = dt.date(2012, 1, 2)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); a, q, b = m1.at(a_, s), m1.at(a_, s - L * MN), m1.at(a_, s + 120 * MN)
            if a and q and b:
                x = math.log(a / q); ok = x != 0 and ((x > 0) == (side == "LOW")) and (not big or (len(mv) >= 60 and abs(x) > statistics.median(mv[-60:])))
                if skipg and gotobi(d + DAY): ok = False
                for k in (0, 2):
                    e = m1.at(a_, s + k * MN)
                    if not e: continue
                    if ok and len(hist[k]) >= 60:
                        for Hh in (6.7, 10.0): R.setdefault((lab, k, Hh), {})[d] = pnl(e, b, statistics.pstdev(hist[k][-60:]), side, pip, Hh)
                    hist[k].append(math.log(b / e))
                mv.append(abs(x))
        d += DAY
    for k in (0, 2):
        v = R[(lab, k, 6.7)]; pl = list(v.values()); yr = collections.defaultdict(list)
        for dd, p in v.items(): yr[dd.year].append(p)
        early = [p for dd, p in v.items() if dd.year < 2016]; late = [p for dd, p in v.items() if dd.year >= 2016]
        print("%s・%s: n%d 勝率 %.1f%% 1回 %+.1f pt t%.1f 赤字の年 %d/%d | 2012〜15 年 %+.1f pt(n%d 勝率 %.1f%%)/ 2016 年〜 %+.1f pt"
              % (lab, "ちょうど" if k == 0 else "2 分後", len(pl), 100 * sum(p > 0 for p in pl) / len(pl), sum(pl) / len(pl), (sum(pl) / len(pl)) / (statistics.pstdev(pl) / math.sqrt(len(pl))),
                 sum(sum(z) < 0 for z in yr.values()), len(yr), sum(early) / len(early), len(early), 100 * sum(p > 0 for p in early) / len(early), sum(late) / len(late)))
        print("   年ごと(1回 pt): " + " ".join("%d:%+.0f" % (y, sum(z) / len(z)) for y, z in sorted(yr.items())))
print("\n2 つの形(GBPJPY LOW + GBPUSD HIGH、同じロット数)を 15 年で、落ち込み 50 万円にそろえる")
for Hh in (6.7, 10.0):
    for k in (0, 2):
        tot = collections.defaultdict(float)
        for lab in ("GBPJPY LOW", "GBPUSD HIGH"):
            for d, p in R[(lab, k, Hh)].items(): tot[d] += p
        ks = sorted(tot); eq = pk = dd = 0.0; mon = collections.defaultdict(float); yr = collections.defaultdict(float)
        for d in ks: eq += tot[d]; pk = max(pk, eq); dd = max(dd, pk - eq)
        s = 500 / dd; months = (ks[-1] - ks[0]).days / 30.44
        for d in ks: mon[(d.year, d.month)] += tot[d] * s / 10; yr[d.year] += tot[d] * s / 10
        print("  差 %.1f・%s: 各 %.2f ロット 月 %+.1f 万円(年 %+.0f 万円)赤字の月 %d/%d 最悪の月 %.1f 万円 赤字の年 %d/%d | %s"
              % (Hh, "ちょうど" if k == 0 else "2 分後", s, eq * s / 10 / months, eq * s * 1.2 / months, sum(v < 0 for v in mon.values()), len(mon), min(mon.values()), sum(v < 0 for v in yr.values()), len(yr), " ".join("%d:%+.0f" % (y, v) for y, v in sorted(yr.items()))))
print("\nGBPJPY LOW だけを 15 年で、落ち込み 50 万円にそろえる")
for Hh in (6.7, 10.0):
    for k in (0, 2):
        tot = R[("GBPJPY LOW", k, Hh)]; ks = sorted(tot); eq = pk = dd = 0.0; mon = collections.defaultdict(float); yr = collections.defaultdict(float)
        for d in ks: eq += tot[d]; pk = max(pk, eq); dd = max(dd, pk - eq)
        s = 500 / dd; months = (ks[-1] - ks[0]).days / 30.44
        for d in ks: mon[(d.year, d.month)] += tot[d] * s / 10; yr[d.year] += tot[d] * s / 10
        print("  差 %.1f・%s: %.2f ロット 月 %+.1f 万円(年 %+.0f 万円)月 %.1f 回 赤字の月 %d/%d 最悪の月 %.1f 万円 赤字の年 %d/%d"
              % (Hh, "ちょうど" if k == 0 else "2 分後", s, eq * s / 10 / months, eq * s * 1.2 / months, len(ks) / months, sum(v < 0 for v in mon.values()), len(mon), min(mon.values()), sum(v < 0 for v in yr.values()), len(yr)))

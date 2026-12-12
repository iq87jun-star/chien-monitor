"""最大の落ち込みを 50 万円にそろえたときの月の期待値(1 分足、開始ちょうど / 2 分後に入る形)。
各候補を同じロット数で持ち、過去の最大の落ち込みが 50 万円になるロット数に合わせる。1 pt = 1,000 円 / 1 ロット。
使い方: python3 -I ig_dd50.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]; sys.argv = sys.argv[:1]
import m1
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
CANDS = (("U7", "USDJPY", 17, 240, "LOW", False, True, 0.01), ("G7", "GBPJPY", 17, 60, "LOW", True, True, 0.01),
         ("P7", "GBPUSD", 17, 60, "HIGH", True, False, 0.0001), ("U5", "USDJPY", 15, 240, "HIGH", False, False, 0.01))
def run(k, Hh):
    out = {}
    for lab, pair, hh, L, side, big, skipg, pip in CANDS:
        a_ = m1.load(D, pair); hist = []; mv = []; r = {}
        d = dt.date(2016, 1, 4)
        while d < dt.date(2026, 12, 4):
            if d.weekday() < (4 if hh == 17 else 5):
                s = dt.datetime(d.year, d.month, d.day, hh, tzinfo=NY); a, q, b, e = m1.at(a_, s), m1.at(a_, s - L * MN), m1.at(a_, s + 120 * MN), m1.at(a_, s + k * MN)
                if a and q and b and e:
                    x = math.log(a / q); ok = x != 0 and ((x > 0) == (side == "LOW")) and (not big or (len(mv) >= 60 and abs(x) > statistics.median(mv[-60:])))
                    if skipg and gotobi(d + DAY): ok = False
                    if ok and len(hist) >= 60: r[(d, hh)] = pnl(e, b, statistics.pstdev(hist[-60:]), side, pip, Hh)
                    hist.append(math.log(b / e)); mv.append(abs(x))
            d += DAY
        out[lab] = r
    return out
def rep(name, R, labs):
    tot = collections.defaultdict(float)
    for l in labs:
        for key, p in R[l].items(): tot[key] += p
    ks = sorted(tot); eq = pk = dd = 0.0; mon = collections.defaultdict(float)
    for key in ks:
        eq += tot[key]; pk = max(pk, eq); dd = max(dd, pk - eq); mon[(key[0].year, key[0].month)] += tot[key]
    months = (ks[-1][0] - ks[0][0]).days / 30.44; lot = 500.0 / dd; m = eq / months
    lo = math.floor(lot * 10) / 10
    print("  %s: 1 ロットで 月 %+.1f 万円・最大の落ち込み %.0f 万円 → 50 万円に合わせると %.2f ロット(実際は %.1f)で 月 %+.1f 万円、赤字の月 %d/%d、最悪の月 %.1f 万円"
          % (name, m / 10, dd / 10, lot, lo, m * lot / 10, sum(v < 0 for v in mon.values()), len(mon), min(mon.values()) * lot / 10))
if __name__ == "__main__":
  for Hh in (6.7, 10.0):
      for k in (0, 2):
          R = run(k, Hh); print("値段の差の片側 %.1f pt、%s" % (Hh, "開始ちょうど" if k == 0 else "2 分後に入る"))
          rep("07:00 の 3 つ", R, ("U7", "G7", "P7")); rep("07:00 の 3 つ + 05:00 USDJPY", R, ("U7", "G7", "P7", "U5"))
          rep("GBPJPY + GBPUSD だけ", R, ("G7", "P7")); rep("05:00 USDJPY だけ", R, ("U5",))

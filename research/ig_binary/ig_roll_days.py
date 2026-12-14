"""日替わり(NY 17:00)で付くスワップの日数を、祝日を入れて数え、日数ごとに 07:00 の回の LOW の成績を見る(1 分足、2016〜2026)。
受け渡し日 = 取引日の 2 営業日後(両方の通貨の国と米国が営業日の日)。日替わりで取引日が 1 日進むと、受け渡し日が何日進むか = スワップの日数。
ふつうは 1 日、水曜は 3 日。祝日がからむと、水曜以外に 2〜5 日分が付く日や、水曜が 1 日だけの日がある。
対象: 金利差 2.0pp 以上の円の通貨(USDJPY・GBPJPY・AUDJPY)。NY 17:00 の回、開始の 2 分後に LOW。差の片側は引数(既定 6.7)。
使い方: python3 -I ig_roll_days.py <FXCM の 1 分足のフォルダ> [差の片側]"""
import sys, os, math, statistics, collections, bisect, csv, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
D = sys.argv[1]; Hh = float(sys.argv[2]) if len(sys.argv) > 2 else 6.7
import m1x as m1
exec(open(os.path.join(H, "rates_tbl.py")).read()); exec(open(os.path.join(H, "rates_old.py")).read())
for c, v in RATES_OLD.items(): RATES[c] = sorted(set(v + RATES[c]))
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY = dt.timedelta(minutes=1), dt.timedelta(days=1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
HOL = collections.defaultdict(set)
for r in csv.DictReader(open(os.path.join(H, "jp_holidays_2016_2026.csv"))): HOL["JPY"].add(dt.date.fromisoformat(r["date"]))
for r in csv.DictReader(open(os.path.join(H, "holidays_us_uk_au_nz_2016_2027.csv"))):
    HOL[{"USFED": "USD", "NYSE": "X", "UK": "GBP", "AU": "AUD", "NZ": "NZD"}[r["cal"]]].add(dt.date.fromisoformat(r["date"]))
def rate(c, d):
    ds = [dt.date.fromisoformat(x) for x, _ in RATES[c]]; i = bisect.bisect_right(ds, d) - 1
    return RATES[c][i][1]
def bus(d, pair): return d.weekday() < 5 and d not in HOL["USD"] and d not in HOL[pair[:3]] and d not in HOL[pair[3:]]
def value(t, pair):
    d = t
    for _ in range(2):
        d += DAY
        while not bus(d, pair): d += DAY
    return d
def nextwd(d):
    d += DAY
    while d.weekday() >= 5: d += DAY
    return d
def swap_days(d, pair): return (value(nextwd(d), pair) - value(d, pair)).days
if __name__ == "__main__":
    res = collections.defaultdict(list); lst = []
    for pair in ("USDJPY", "GBPJPY", "AUDJPY"):
        a_ = m1.load(D, pair); hist = []; d = dt.date(2016, 1, 4)
        while d < dt.date(2026, 12, 4):
            if d.weekday() < 5:
                s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); e, b = m1.at(a_, s + 2 * MN), m1.at(a_, s + 120 * MN)
                if e and b:
                    if len(hist) >= 60 and rate(pair[:3], d) - rate("JPY", d) >= 2.0:
                        sg = statistics.pstdev(hist[-60:]); K = round(e / .01 / (10 / 3)) * (10 / 3) * .01
                        p = max(0.0, 100 * N(math.log(e / K) / sg) - Hh) - (100 if b >= K - 1e-9 else 0); n = swap_days(d, pair)
                        wd = "月火水木金"[d.weekday()]; res[(pair, n)].append(p); res[("3 通貨", n)].append(p)
                        res[("3 通貨", "%s・%d 日" % ("水曜" if wd == "水" else "水曜以外", min(n, 4)))].append(p)
                        if pair == "USDJPY" and (n >= 2) != (wd == "水"): lst.append((d, wd, n, p))
                    hist.append(math.log(b / e))
            d += DAY
    def show(k):
        v = res[k]
        if not v: return
        m = sum(v) / len(v); t = m / (statistics.pstdev(v) / math.sqrt(len(v))) if len(v) > 5 else 0
        print("  %s %s: n%d 勝率 %.1f%% 1回 %+.1f pt t%.1f" % (k[0], ("%d 日分" % k[1]) if isinstance(k[1], int) else k[1], len(v), 100 * sum(p > 0 for p in v) / len(v), m, t))
    for pair in ("3 通貨", "USDJPY", "GBPJPY", "AUDJPY"):
        for n in sorted({k[1] for k in res if k[0] == pair and isinstance(k[1], int)}): show((pair, n))
    print("曜日と日数")
    for k in sorted(k for k in res if k[0] == "3 通貨" and isinstance(k[1], str)): show(k)
    print("USDJPY で、ふつうと違う日(水曜以外で 2 日以上 / 水曜で 1 日)")
    for d, wd, n, p in lst: print("  NY %s(%s)%d 日分 → %s" % (d, wd, n, "勝ち" if p > 0 else "負け"))
    print("これからの予定(USDJPY、日本時間の朝 07:00 の回)")
    d = dt.date(2026, 12, 14)
    while d < dt.date(2027, 1, 16):
        if d.weekday() < 5: print("  NY %s(%s)→ 日本時間 %s 07:00: %d 日分" % (d, "月火水木金"[d.weekday()], d + DAY, swap_days(d, "USDJPY")))
        d += DAY

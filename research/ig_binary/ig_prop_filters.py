"""プロップの枝(claude/prop-trading-new-methods-a8y3l1)の見送りの条件を、IG の候補に当てる。
条件(どれも入る前に分かる値): SKEW が直近 252 日の 80% 点より上 / VIX が 25 より上 / VIX が VIX3M より上 /
通貨が 200 日線より上 / 日本の祝日 / 米国の祝日 / 日銀の会合の日 / FOMC の日。SKEW と VIX は前の営業日の終値。
候補ごとに、条件に当たる日と当たらない日の成績を、開始ちょうどと 2 分後に入る形で並べる。
使い方: python3 -I ig_prop_filters.py <FXCM の 1 分足のフォルダ> <プロップの data_ext のフォルダ>"""
import sys, os, math, statistics, collections, csv, bisect, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D, X = sys.argv[1], sys.argv[2]; sys.argv = sys.argv[:1]
import m1
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
Hh, CUT, MN, DAY = 6.7, dt.date(2021, 7, 1), dt.timedelta(minutes=1), dt.timedelta(days=1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def gotobi(d):
    import calendar
    last = calendar.monthrange(d.year, d.month)[1]; s = set()
    for t in (5, 10, 15, 20, 25, last):
        x = dt.date(d.year, d.month, t)
        while x.weekday() >= 5: x -= DAY
        s.add(x)
    return d in s
def pnl(a, b, sig, side, pip):
    K = round(a / pip / (10 / 3)) * (10 / 3) * pip
    fair = 100 * N(math.log(a / K) / sig); pay = 100 if b >= K - 1e-9 else 0
    return ((max(0.0, fair - Hh) - pay), pay == 0) if side == "LOW" else ((pay - min(100.0, fair + Hh)), pay == 100)
def ser(name, col):
    ds, vs = [], []
    for r in csv.DictReader(open(os.path.join(X, name))):
        m, d, y = r["DATE"].split("/"); ds.append(dt.date(int(y), int(m), int(d))); vs.append(float(r[col]))
    return ds, vs
def prev(s, d):                      # d より前の最後の値(5 日より古ければ無し)
    i = bisect.bisect_left(s[0], d) - 1
    return (i, s[1][i]) if i >= 0 and (d - s[0][i]).days <= 5 else (None, None)
SK, VX, V3 = ser("SKEW_History.csv", "SKEW"), ser("VIX_History.csv", "CLOSE"), ser("VIX3M_History.csv", "CLOSE")
JP = {dt.date.fromisoformat(r["date"]) for r in csv.DictReader(open(os.path.join(X, "jp_holidays_2016_2026.csv")))}
US = {dt.date.fromisoformat(r["date"]) for r in csv.DictReader(open(os.path.join(X, "holidays_us_uk_au_nz_2016_2027.csv"))) if r["cal"] == "NYSE"}
BOJ = {dt.date.fromisoformat(r["date"]) for r in csv.DictReader(open(os.path.join(X, "events_boj.csv")))}
FOMC = {dt.date.fromisoformat(r["date"]) for r in csv.DictReader(open(os.path.join(X, "cb_meetings.csv"))) if r["bank"] == "FOMC"}
def flags(d, a, closes):             # d = NY の日付(回の開始日)。None は値が無い
    f = {}
    i, v = prev(SK, d)
    f["SKEW 80%点より上"] = None if i is None or i < 252 else v > sorted(SK[1][i - 251:i + 1])[int(0.8 * 252)]
    i, v = prev(VX, d); f["VIX 25 より上"] = None if i is None else v > 25
    j, w = prev(V3, d); f["VIX が VIX3M より上"] = None if i is None or j is None or VX[0][i] != V3[0][j] else v > w
    f["200 日線より上"] = None if len(closes) < 200 else a > sum(closes[-200:]) / 200
    f["日本の祝日"] = (d + DAY) in JP
    f["米国の祝日"] = d in US
    f["日銀の会合の日"] = (d + DAY) in BOJ
    f["FOMC の日"] = d in FOMC
    return f
def st(v):
    n = len(v)
    if n == 0: return "n0"
    pl = [x[1] for x in v]
    return "n%d 勝率 %.1f%% %+.1f pt" % (n, 100 * sum(x[2] for x in v) / n, sum(pl) / n)
def mean(v): return sum(x[1] for x in v) / len(v) if v else float("nan")
CANDS = (("07:00 USDJPY LOW", "USDJPY", 17, 240, "LOW", False, True, 0.01), ("07:00 GBPJPY LOW", "GBPJPY", 17, 60, "LOW", True, True, 0.01),
         ("07:00 GBPUSD HIGH", "GBPUSD", 17, 60, "HIGH", True, False, 0.0001), ("05:00 USDJPY HIGH", "USDJPY", 15, 240, "HIGH", False, False, 0.01))
hits = []
for lab, pair, hh, L, side, big, skipg, pip in CANDS:
    a_ = m1.load(D, pair); res = {0: [], 2: []}; hist = {0: [], 2: []}; mv = []; closes = []
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 11, 7):
        if d.weekday() < (4 if hh == 17 else 5):
            s = dt.datetime(d.year, d.month, d.day, hh, tzinfo=NY); a, q, b = m1.at(a_, s), m1.at(a_, s - L * MN), m1.at(a_, s + 120 * MN)
            if a and q and b:
                x = math.log(a / q); ok = x != 0 and ((x > 0) == (side == "LOW")) and (not big or (len(mv) >= 60 and abs(x) > statistics.median(mv[-60:])))
                if skipg and gotobi(d + DAY): ok = False
                f = flags(d, a, closes)
                for k in (0, 2):
                    e = m1.at(a_, s + k * MN)
                    if not e: continue
                    if ok and len(hist[k]) >= 60:
                        p, w = pnl(e, b, statistics.pstdev(hist[k][-60:]), side, pip); res[k].append((d, p, w, f))
                    hist[k].append(math.log(b / e))
                mv.append(abs(x)); closes.append(a)
        d += DAY
    print("\n■", lab, "| 全体: ちょうど", st(res[0]), "/ 2 分後", st(res[2]))
    for name in flags(dt.date(2020, 1, 6), 1, []):
        for k in (0, 2):
            on = [x for x in res[k] if x[3][name] is True]; off = [x for x in res[k] if x[3][name] is False]
            if k == 0: print("  %s" % name)
            line = "    %s: 当たる日 %s | 当たらない日 %s" % ("ちょうど" if k == 0 else "2 分後 ", st(on), st(off))
            if len(on) >= 30 and len(off) >= 30:
                dif = mean(on) - mean(off); se = math.sqrt(statistics.pvariance([x[1] for x in on]) / len(on) + statistics.pvariance([x[1] for x in off]) / len(off))
                h = [mean([x for x in on if (x[0] < CUT) == fh]) - mean([x for x in off if (x[0] < CUT) == fh]) for fh in (True, False)]
                line += " | 差 %+.1f(t %.1f、前半 %+.1f / 後半 %+.1f)" % (dif, dif / se, h[0], h[1])
                if abs(dif / se) >= 2 and h[0] * h[1] > 0 and h[0] * dif > 0: line += " ★"; hits.append((lab, name, k, dif, dif / se))
            print(line)
print("\n★(差の t が 2 以上で、前半・後半とも同じ向き):", len(hits), "/", len(CANDS) * 8 * 2, "通り")
for h in hits: print("  %s × %s(%s) 差 %+.1f t %.1f" % (h[0], h[1], "ちょうど" if h[2] == 0 else "2 分後", h[3], h[4]))

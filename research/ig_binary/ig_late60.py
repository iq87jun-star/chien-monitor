"""07:00 の回を「開始の 60 分後(NY 18:00、日本時間 08:00・夏は 07:00)に建てて、回の終わりに判定」に直して数える(1 分足、2012 年〜)。
理由: 2026-12-17 の実際の画面で、07:00〜08:00 は売値と買値の幅が約 75pt(元のレートで約 14 pip)に開いたままで、08:00 に戻った。
合図は元のまま(回の開始時点で決まる)。建てる時刻だけ 60・62・65 分後に変える。値段: その時点の一番近い行使価格(3.3 pip 刻み)、
理論値(残り時間の値動きの標準偏差・直近 60 回)∓ 片側の差(3.8 / 6.7 / 10)。
使い方: python3 -I ig_late60.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, bisect, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
D = sys.argv[1]
import m1x as m1
exec(open(os.path.join(H, "rates_tbl.py")).read()); exec(open(os.path.join(H, "rates_old.py")).read())
for c, v in RATES_OLD.items(): RATES[c] = sorted(set(v + RATES[c]))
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
def rate(c, d):
    ds = [dt.date.fromisoformat(x) for x, _ in RATES[c]]; i = bisect.bisect_right(ds, d) - 1
    return RATES[c][i][1] if i >= 0 else None
KS, HS = (0, 2, 60, 62, 65), (3.8, 6.7, 10.0)
# (名前, 通貨, 合図の長さ(分。None = 木曜ロール), 向き, 大きい動きだけ, ゴトー日を除く, pip)
CANDS = (("木曜ロール USDJPY", "USDJPY", None, "LOW", False, False, .01), ("木曜ロール GBPJPY", "GBPJPY", None, "LOW", False, False, .01), ("木曜ロール AUDJPY", "AUDJPY", None, "LOW", False, False, .01),
         ("GBPJPY LOW", "GBPJPY", 60, "LOW", True, True, .01), ("GBPUSD HIGH", "GBPUSD", 60, "HIGH", True, False, .0001), ("USDJPY LOW", "USDJPY", 240, "LOW", False, True, .01))
for lab, pair, L, side, big, skipg, pip in CANDS:
    a_ = m1.load(D, pair); hist = {k: [] for k in KS}; mv = []; R = collections.defaultdict(dict); d = dt.date(2012, 1, 2)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); a, b = m1.at(a_, s), m1.at(a_, s + 120 * MN)
            if a and b:
                if L is None:
                    r1, r2 = rate(pair[:3], d), rate("JPY", d); ok = d.weekday() == 2 and r1 is not None and r2 is not None and r1 - r2 >= 2.0
                else:
                    q = m1.at(a_, s - L * MN); ok = False
                    if q:
                        x = math.log(a / q); ok = x != 0 and ((x > 0) == (side == "LOW")) and (not big or (len(mv) >= 60 and abs(x) > statistics.median(mv[-60:])))
                        if skipg and gotobi(d + DAY): ok = False
                        mv.append(abs(x))
                for k in KS:
                    e = m1.at(a_, s + k * MN)
                    if not e: continue
                    if ok and len(hist[k]) >= 60:
                        sg = statistics.pstdev(hist[k][-60:])
                        for Hh in HS: R[(k, Hh)][d] = pnl(e, b, sg, side, pip, Hh)
                    hist[k].append(math.log(b / e))
        d += DAY
    print("■", lab)
    for k in KS:
        out = []
        for Hh in HS:
            v = R[(k, Hh)]; pl = list(v.values())
            if len(pl) < 30: out.append("n%d" % len(pl)); continue
            m = sum(pl) / len(pl); rec = [p for dd, p in v.items() if dd.year >= 2022]
            out.append("差 %.1f: %+.1f pt(t%.1f、2022 年〜 %+.1f)" % (Hh, m, m / (statistics.pstdev(pl) / math.sqrt(len(pl))), sum(rec) / max(1, len(rec))))
        v = R[(k, 6.7)]; pl = list(v.values())
        print("  %2d 分後 n%d 勝率 %.1f%% | %s" % (k, len(pl), 100 * sum(p > 0 for p in pl) / max(1, len(pl)), " / ".join(out)))

"""木曜 07:00 の回のロール(USDJPY・GBPJPY・AUDJPY の LOW、金利差の門 2.0pp)を、落ち込み 50 万円にそろえた月の期待値。
門が開いている期間(2022 年〜)だけで数える。入る遅れ 2 / 5 分、値段の差の片側 6.7 / 10 / 15 pt。
IG が日替わりの値下がりを値段に織り込んでいる場合の目安として、理論値を k pip 分ずらした場合も出す。
使い方: python3 -I ig_roll_dd50.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, bisect, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]; sys.argv = sys.argv[:1]
import m1
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rates_tbl.py")).read())
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY = dt.timedelta(minutes=1), dt.timedelta(days=1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def rate(c, d):
    ds = [dt.date.fromisoformat(x) for x, _ in RATES[c]]; i = bisect.bisect_right(ds, d) - 1
    return RATES[c][i][1] if i >= 0 else None
def run(k, Hh, shift, pairs=("USDJPY", "GBPJPY", "AUDJPY")):
    tot = collections.defaultdict(float); n = w = 0
    for pair in pairs:
        a_ = m1.load(D, pair); hist = []; d = dt.date(2016, 1, 4)
        while d < dt.date(2026, 12, 4):
            if d.weekday() < 4:
                s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); e, b = m1.at(a_, s + k * MN), m1.at(a_, s + 120 * MN)
                if e and b:
                    c = (rate(pair[:3], d) or 0) - (rate("JPY", d) or 0)
                    if d.weekday() == 2 and c >= 2.0 and len(hist) >= 60 and d >= dt.date(2022, 1, 1):
                        sg = statistics.pstdev(hist[-60:]); K = round(e / .01 / (10 / 3)) * (10 / 3) * .01
                        fair = 100 * N(math.log((e - shift * .01) / K) / sg); pay = 100 if b >= K - 1e-9 else 0   # shift: IG が値下がりを見込んで理論値を下げている場合
                        p = max(0.0, fair - Hh) - pay; tot[d] += p; n += 1; w += p > 0
                    hist.append(math.log(b / e))
            d += DAY
    ks = sorted(tot); eq = pk = dd = 0.0; mon = collections.defaultdict(float)
    for x in ks: eq += tot[x]; pk = max(pk, eq); dd = max(dd, pk - eq); mon[(x.year, x.month)] += tot[x]
    months = (ks[-1] - ks[0]).days / 30.44; s = 500 / dd
    return "各 %.2f ロット 月 %+.1f 万円(1回 %+.1f pt・勝率 %.0f%%・月 %.1f 回・赤字の月 %d/%d・最悪の月 %.1f 万円)" % (s, eq / months * s / 10, eq / n, 100 * w / n, n / months, sum(v < 0 for v in mon.values()), len(mon), min(mon.values()) * s / 10)
print("■ 3 通貨(USDJPY・GBPJPY・AUDJPY)、織り込みなし")
for Hh in (6.7, 10.0, 15.0):
    for k in (2, 5, 10): print("  差 %.1f・%d 分後: %s" % (Hh, k, run(k, Hh, 0)))
print("■ IG が値下がりを値段に織り込んでいる場合(差 6.7・2 分後)")
for sh in (1, 2, 3, 4): print("  %d pip 分: %s" % (sh, run(2, 6.7, sh)))
print("■ 通貨ごと(差 6.7・2 分後)")
for p in ("USDJPY", "GBPJPY", "AUDJPY"): print("  %s: %s" % (p, run(2, 6.7, 0, (p,))))

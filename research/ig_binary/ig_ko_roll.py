"""木曜ロールをノックアウト・オプション(ベア = 売り)で取る形を数える。バイナリーは 07:00〜08:00 の幅で使えないため(README 2026-12-17)。
形: NY 16:55(日本時間 06:55・夏は 05:55)に売り、NY 19:00(09:00)または 18:05(08:05)に買い戻す。日替わりをまたぐのでスワップを払う。
スワップ: IG 証券が公表している実績(ig_swap_jpy.csv、1 万通貨あたりの円、2019 年〜)。NY の d 日の日替わりは、表の d+1 日の行。
値: FXCM の 1 分足の中値。費用: 往復のスプレッド(1 pip と 3 pip の 2 通り)を引く。ノックアウトプレミアムは決済で戻るので入れない。
ノックアウトの 1 ロット = 1 pip あたり 100 円(1 万通貨)。
使い方: python3 -I ig_ko_roll.py <FXCM の 1 分足のフォルダ>"""
import sys, os, csv, math, statistics, collections, bisect, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
D = sys.argv[1]
import m1x as m1
exec(open(os.path.join(H, "rates_tbl.py")).read())
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY = dt.timedelta(minutes=1), dt.timedelta(days=1)
def rate(c, d):
    ds = [dt.date.fromisoformat(x) for x, _ in RATES[c]]; i = bisect.bisect_right(ds, d) - 1
    return RATES[c][i][1] if i >= 0 else None
SW = {r["date"]: r for r in csv.DictReader(open(os.path.join(H, "ig_swap_jpy.csv")))}
def swap(pair, d):
    r = SW.get((d + DAY).isoformat())
    if not r or r[pair + "_short"] in ("", None): return None
    try: return float(r[pair + "_short"]) / 100, int(float(r[pair + "_days"] or 0))   # pip(マイナス = 支払い)、付与日数
    except ValueError: return None
def show(lab, v):
    if len(v) < 20: print("    %-34s n%d(少ない)" % (lab, len(v))); return
    m = statistics.mean(v); print("    %-34s n%d 勝率 %.1f%% 平均 %+.1f pip(中央 %+.1f、標準偏差 %.1f、t%.1f)最悪 %.0f pip"
                                  % (lab, len(v), 100 * sum(x > 0 for x in v) / len(v), m, statistics.median(v), statistics.pstdev(v), m / (statistics.pstdev(v) / math.sqrt(len(v))), min(v)))
PAIRS = ("USDJPY", "GBPJPY", "AUDJPY", "EURJPY"); R = {}
for pair in PAIRS:
    a_ = m1.load(D, pair); res = collections.defaultdict(list); d = dt.date(2019, 1, 2)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); e = m1.at(a_, s - 5 * MN); sw = swap(pair, d)
            c = (rate(pair[:3], d) or 0) - (rate("JPY", d) or 0)
            if e and sw and sw[1] > 0:
                for ex in (65, 120):
                    b = m1.at(a_, s + ex * MN)
                    if not b: continue
                    g = (e - b) * 100; w = "水" if d.weekday() == 2 else "水以外"; gate = c >= 2.0
                    res[(w, gate, ex)].append((d, g, sw[0], sw[1]))
        d += DAY
    R[pair] = res
    print("■ %s(いまの金利差 %+.2fpp)" % (pair, (rate(pair[:3], dt.date(2026, 12, 4)) - rate("JPY", dt.date(2026, 12, 4)))))
    for ex in (120, 65):
        v = res[("水", True, ex)]
        if not v: continue
        print("  NY 水曜 16:55 売り → %s 買い戻し、金利差 2.0pp 以上(スワップ %d 日分が中心、平均 %.1f pip の支払い)" % ("19:00" if ex == 120 else "18:05", statistics.median([x[3] for x in v]), -statistics.mean([x[2] for x in v])))
        show("値動きだけ", [x[1] for x in v])
        for cost in (1.0, 3.0): show("スワップと往復 %.0f pip を引く" % cost, [x[1] + x[2] - cost for x in v])
        if ex == 120:
            yr = collections.defaultdict(list)
            for x in v: yr[x[0].year].append(x[1] + x[2] - 1.0)
            print("    年ごと(往復 1 pip、平均 pip): " + " ".join("%d:%+.1f(%d)" % (y, statistics.mean(z), len(z)) for y, z in sorted(yr.items())))
    show("参考 水曜・金利差 2.0pp 未満(19:00、往復 1 pip)", [x[1] + x[2] - 1.0 for x in res[("水", False, 120)]])
    show("参考 水曜以外・2.0pp 以上(19:00、往復 1 pip)", [x[1] + x[2] - 1.0 for x in res[("水以外", True, 120)]])
print("\n■ 3 通貨(USDJPY・GBPJPY・AUDJPY)を同じロット数で。19:00 に買い戻し。落ち込み 50 万円にそろえる(1 ロット = 1 pip 100 円)")
for start in (2019, 2022):
    for cost in (1.0, 3.0):
        tot = collections.defaultdict(float)
        for pair in PAIRS[:3]:
            for d, g, s_, _ in R[pair][("水", True, 120)]:
                if d.year >= start: tot[d] += g + s_ - cost
        ks = sorted(tot); eq = pk = dd = 0.0
        for d in ks: eq += tot[d]; pk = max(pk, eq); dd = max(dd, pk - eq)
        lots = 500000 / (dd * 100); months = (ks[-1] - ks[0]).days / 30.44; mon = collections.defaultdict(float); yr = collections.defaultdict(float)
        for d in ks: mon[(d.year, d.month)] += tot[d] * lots * 100 / 1e4; yr[d.year] += tot[d] * lots * 100 / 1e4
        print("  %d 年〜・往復 %.0f pip: 各 %.0f ロット(各 %.0f 万通貨)月 %+.1f 万円 赤字の月 %d/%d 最悪の月 %.1f 万円 最悪の 1 回 %.1f 万円 | 年: %s"
              % (start, cost, lots, lots, eq * lots * 100 / 1e4 / months, sum(v < 0 for v in mon.values()), len(mon), min(mon.values()), min(tot.values()) * lots * 100 / 1e4, " ".join("%d:%+.0f" % (y, v) for y, v in sorted(yr.items()))))

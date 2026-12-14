"""木曜 07:00 の回のロールを長い期間で確かめる。
(1) 1 分足(FXCM)2012-01〜2026-12: 2012〜15 年は AUDJPY だけ門が開く(USDJPY・GBPJPY は金利差が無く、対照になる)。
(2) 時間足(Dukascopy の BID、2005〜2011 年、取れた月だけ): 2005〜08 年は 3 通貨とも門が開く。開始ちょうどの値で入る形だけ。
2015 年より前の金利は rates_old.py(記憶から書いた表)。値段: 一番近い行使価格(3.3 pip 刻み)、理論値 − 6.7。
使い方: python3 -I ig_roll_long.py <FXCM の 1 分足のフォルダ> [<Dukascopy の時間足のフォルダ>]"""
import sys, os, math, statistics, collections, bisect, lzma, struct, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import m1x as m1
exec(open(os.path.join(H, "rates_tbl.py")).read()); exec(open(os.path.join(H, "rates_old.py")).read())
for c, v in RATES_OLD.items(): RATES[c] = sorted(set(v + RATES[c]))
from zoneinfo import ZoneInfo
NY, UTC = ZoneInfo("America/New_York"), dt.timezone.utc; MN, DAY, Hh = dt.timedelta(minutes=1), dt.timedelta(days=1), 6.7
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def rate(c, d):
    ds = [dt.date.fromisoformat(x) for x, _ in RATES[c]]; i = bisect.bisect_right(ds, d) - 1
    return RATES[c][i][1] if i >= 0 else None
def carry(pair, d):
    a, b = rate(pair[:3], d), rate("JPY", d); return None if a is None or b is None else a - b
def one(e, b, sg):
    K = round(e / .01 / (10 / 3)) * (10 / 3) * .01
    return max(0.0, 100 * N(math.log(e / K) / sg) - Hh) - (100 if b >= K - 1e-9 else 0)
def show(lab, v):
    if len(v) < 20: print("    %s: n%d(少ない)" % (lab, len(v))); return
    pl = [p for _, p in v]; m = sum(pl) / len(pl); yr = collections.defaultdict(list)
    for d, p in v: yr[d.year].append(p)
    print("    %s: n%d 勝率 %.1f%% 1回 %+.1f pt t%.1f 赤字の年 %d/%d | %s" % (lab, len(v), 100 * sum(p > 0 for p in pl) / len(pl), m, m / (statistics.pstdev(pl) / math.sqrt(len(pl))),
          sum(sum(z) < 0 for z in yr.values()), len(yr), " ".join("%d:%+.0f(%d)" % (y, sum(z) / len(z), len(z)) for y, z in sorted(yr.items()))))
def run(get, d0, d1, ks, label):
    allv = collections.defaultdict(list)
    for pair in ("USDJPY", "GBPJPY", "AUDJPY"):
        g = get(pair); res = collections.defaultdict(list); hist = collections.defaultdict(list); d = d0
        while d < d1:
            if d.weekday() < 4:
                s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); b = g(s + 120 * MN); c = carry(pair, d)
                for k in ks:
                    e = g(s + k * MN)
                    if not e or not b: continue
                    h = hist[k]
                    if len(h) >= 60 and c is not None:
                        key = (k, "門が開く" if c >= 2.0 else "金利差 2.0pp 未満", "水曜" if d.weekday() == 2 else "水曜以外")
                        p = one(e, b, statistics.pstdev(h[-60:])); res[key].append((d, p))
                        if key[1:] == ("門が開く", "水曜"): allv[k].append((d, p))
                    h.append(math.log(b / e))
            d += DAY
        print("  ■", pair)
        for k in ks: show("水曜・門が開く・%d 分後" % k, res[(k, "門が開く", "水曜")])
        show("対照: 水曜・金利差 2.0pp 未満・%d 分後" % ks[-1], res[(ks[-1], "金利差 2.0pp 未満", "水曜")]); show("対照: 水曜以外・門が開く・%d 分後" % ks[-1], res[(ks[-1], "門が開く", "水曜以外")])
    print("  ■ 3 通貨まとめ(門が開いた通貨)")
    for k in ks: show("%d 分後" % k, allv[k])
    return allv
print("(1) 1 分足 2012-01〜2026-12")
D = sys.argv[1]; A1 = run(lambda p: (lambda t, a=m1.load(D, p): m1.at(a, t)), dt.date(2012, 1, 2), dt.date(2026, 12, 4), (0, 2, 5), "m1")
if len(sys.argv) > 2:
    O = sys.argv[2]
    def geth(pair):
        px = {}
        for f in sorted(os.listdir(O)):
            if not f.startswith(pair + "_"): continue
            try: raw = lzma.decompress(open(os.path.join(O, f), "rb").read())
            except Exception: continue
            _, y, m, _ = f.split("_"); base = dt.datetime(int(y), int(m) + 1, 1, tzinfo=UTC)
            for i in range(0, len(raw), 24):
                t, o, c, l, h, v = struct.unpack(">IIIIIf", raw[i:i + 24])
                if v > 0: px[base + dt.timedelta(seconds=t)] = o / 1000.0       # その時間の始値(BID)
        return lambda t: px.get(t.astimezone(UTC).replace(minute=0, second=0, microsecond=0)) if t.minute == 0 else None
    print("(2) 時間足(BID の始値)2005-01〜2011-12、取れた月だけ。開始ちょうどの値")
    run(geth, dt.date(2005, 1, 3), dt.date(2012, 1, 1), (0,), "h1")

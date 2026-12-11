"""07:00 の回 GBPUSD: 実際の GBPUSD(Dukascopy 1 時間足、月ごとのファイル)で、直前 1 時間に大きく下げた日の HIGH を確かめる。
使い方: python3 -I chk07_gbpusd_real.py <月ごとの .bi5 のフォルダ>(YYYY_MM_BID.bi5 / ASK、MM は 0 始まり)"""
import sys, os, lzma, struct, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, '/home/user/chien-monitor/research/ig_binary')
D = sys.argv[1]; sys.argv = sys.argv[:1]
import ig_search2 as g
NY, UTC = g.NY, g.UTC
side = {"BID": {}, "ASK": {}}
for f in sorted(os.listdir(D)):
    y, m, s = f[:-4].split("_"); base = dt.datetime(int(y), int(m) + 1, 1, tzinfo=UTC)
    d = lzma.decompress(open(os.path.join(D, f), "rb").read())
    for off in range(0, len(d), 24):
        sec, o, c, lo, hi, vol = struct.unpack(">IIIIIf", d[off:off + 24])
        if vol > 0: side[s][(base + dt.timedelta(seconds=sec)).strftime("%Y-%m-%d %H")] = (o / 1e5, c / 1e5)
M = {k: ((v[0] + side["ASK"][k][0]) / 2, (v[1] + side["ASK"][k][1]) / 2) for k, v in side["BID"].items() if k in side["ASK"]}
print("時間足の本数:", len(M), min(M), max(M))
def mid(t, c=0):
    v = M.get(t.astimezone(UTC).strftime("%Y-%m-%d %H")); return v[c] if v else None
res = collections.defaultdict(list); hist = []; mv = []
d = dt.date(2016, 1, 4); H1 = dt.timedelta(hours=1)
while d < dt.date(2026, 11, 27):
    if d.weekday() < 4:
        s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY)
        a, b, q = mid(s), mid(s + 2 * H1), mid(s - H1)
        a2, q2 = mid(s - H1, 1), mid(s - 2 * H1, 1); a3 = mid(s + H1)
        if a and b and q and len(hist) >= 60:
            sig = statistics.pstdev(hist[-60:]); med = statistics.median(mv[-60:])
            def add(k, aa, qq, bb, side_="HIGH", need_big=True):
                if not (aa and qq and bb): return
                x = math.log(aa / qq)
                if (x < 0) == (side_ == "HIGH") and x != 0 and (not need_big or abs(x) > med):
                    res[k].append((d, g.pnl(aa, bb, sig, side_, 0.0001), (bb >= aa) if side_ == "HIGH" else (bb < aa)))
            add("17時始値で 下げ大→HIGH", a, q, b)
            add("17時始値で 下げ→HIGH(大きさ問わず)", a, q, b, need_big=False)
            add("16時台の終値(ロールオーバー前)で 下げ大→HIGH", a2, q2, b)
            add("18時(1時間後)に入る、17→18時の下げ大", a3, a, b)
            add("参考: 17時始値で 上げ大→LOW", a, q, b, side_="LOW")
        if a and b and q: mv.append(abs(math.log(a / q))); hist.append(math.log(b / a))
    d += dt.timedelta(days=1)
for k, v in res.items():
    n = len(v); pl = [x[1] for x in v]; mu = sum(pl) / n
    A = [x[1] for x in v if x[0] < g.CUT]; B = [x[1] for x in v if x[0] >= g.CUT]
    yr = collections.defaultdict(float)
    for x in v: yr[x[0].year] += x[1]
    print("  %s: n%d 勝率 %.1f%% 1回 %+.1f pt(前半 %+.1f / 後半 %+.1f) t%.1f 赤字の年 %d/%d"
          % (k, n, 100 * sum(x[2] for x in v) / n, mu, sum(A) / len(A), sum(B) / len(B), mu / (statistics.pstdev(pl) / math.sqrt(n)), sum(y < 0 for y in yr.values()), len(yr)))

"""07:00 の回の合成 GBPUSD・AUDUSD(円クロス ÷ USDJPY): 直前 1 時間に大きく下げた日の HIGH。ロールオーバー前の値でも確かめる。
使い方: python3 -I chk07_usd.py <duka フォルダ>
"""
import sys, math, statistics, collections, datetime as dt, csv, gzip
sys.path.insert(0, '/home/user/chien-monitor/research/ig_binary')
import ig_search2 as g, ig_strike_ev as e2
NY, UTC = g.NY, g.UTC
def rdc(p, col):
    def rd(f):
        m = {}
        for r in csv.DictReader(gzip.open(f, "rt")):
            if float(r["volume"]) > 0: m[r["timestamp"][:13]] = float(r[col])
        return m
    b, a = rd(f"{g.D}/{p}_hour.csv.gz"), rd(f"{g.D}/{p}_hour_ask.csv.gz")
    return {k: (b[k] + a[k]) / 2 for k in b if k in a}
U = {c: rdc("USDJPY", c) for c in ("open", "close")}
for num in ("GBPJPY", "AUDJPY"):
    X = {c: rdc(num, c) for c in ("open", "close")}
    S = {c: {k: v / U[c][k] for k, v in X[c].items() if k in U[c]} for c in ("open", "close")}
    def mid(t, c="open"): return S[c].get(t.astimezone(UTC).strftime("%Y-%m-%d %H"))
    res = collections.defaultdict(list); hist = []; mv = []
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 8, 28):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); H1 = dt.timedelta(hours=1)
            a, b, q = mid(s), mid(s + 2 * H1), mid(s - H1)
            a2, q2 = mid(s - H1, "close"), mid(s - 2 * H1, "close")
            b2 = mid(s + H1, "close")     # 19 時直前の終値
            a3, q3 = mid(s + H1), mid(s)   # 1 時間後に入る
            if a and b and q and len(hist) >= 60:
                sig = statistics.pstdev(hist[-60:]); med = statistics.median(mv[-60:])
                def add(k, aa, qq, bb):
                    if aa and qq and bb and aa < qq and abs(math.log(aa / qq)) > med:
                        res[k].append((d, g.pnl(aa, bb, sig, "HIGH", 0.0001), bb >= aa))
                add("17時始値で 下げ大→HIGH", a, q, b)
                add("16時台の終値(ロールオーバー前)で 下げ大→HIGH", a2, q2, b)
                add("16時台の終値で入り、判定も 18時台の終値", a2, q2, b2)
                add("18時(1時間後)に入る、条件は 17→18 時の下げ", a3, q3, b)
            if a and b and q: mv.append(abs(math.log(a / q))); hist.append(math.log(b / a))
        d += dt.timedelta(days=1)
    print("==", num[:3] + "USD(合成)")
    for k, v in res.items():
        n = len(v); mu = sum(x[1] for x in v) / n; sd = statistics.pstdev([x[1] for x in v])
        print("  %s: n%d 勝率 %.1f%% 1回 %+.1f pt t%.1f" % (k, n, 100 * sum(x[2] for x in v) / n, mu, mu / (sd / math.sqrt(n))))

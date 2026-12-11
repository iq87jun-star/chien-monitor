"""07:00 の回の円クロス: 直前 1 時間に大きく上げた日の LOW の頑健性(ロールオーバー前の始値でも)と、USDJPY の候補との重なり。
使い方: python3 -I chk07_gbp.py <duka フォルダ>(ig_search2.py・ig_strike_ev.py と同じフォルダから読み込む)
"""
import sys, math, statistics, collections, datetime as dt, csv, gzip
sys.path.insert(0, '/home/user/chien-monitor/research/ig_binary')
import ig_search2 as g, ig_strike_ev as e2
NY, UTC = g.NY, g.UTC
D = g.D
def rdc(f, col):
    m = {}
    for r in csv.DictReader(gzip.open(f, "rt")):
        if float(r["volume"]) > 0: m[r["timestamp"][:13]] = float(r[col])
    return m
for p in ("GBPJPY", "USDJPY", "EURJPY", "AUDJPY"):
    bo, ao = rdc(f"{D}/{p}_hour.csv.gz", "open"), rdc(f"{D}/{p}_hour_ask.csv.gz", "open")
    bc, ac = rdc(f"{D}/{p}_hour.csv.gz", "close"), rdc(f"{D}/{p}_hour_ask.csv.gz", "close")
    def mid(t, o=True):
        k = t.astimezone(UTC).strftime("%Y-%m-%d %H"); B, A = (bo, ao) if o else (bc, ac)
        return (B[k] + A[k]) / 2 if k in B and k in A else None
    res = collections.defaultdict(list); hist = []; mv = []
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 8, 28):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY)
            a, b, q = mid(s), mid(s + dt.timedelta(hours=2)), mid(s - dt.timedelta(hours=1))
            a2 = mid(s - dt.timedelta(hours=1), o=False); q2 = mid(s - dt.timedelta(hours=2), o=False)
            if a and b and q:
                x = math.log(a / q)
                if len(hist) >= 60:
                    sig = statistics.pstdev(hist[-60:]); med = statistics.median(mv[-60:])
                    gb = e2.gotobi(d + dt.timedelta(days=1))
                    if x > 0 and abs(x) > med:
                        res["17時始値 上げ大→LOW"].append((d, g.pnl(a, b, sig, "LOW", 0.01), b < a, gb))
                    if x > 0: res["17時始値 上げ→LOW(大きさ問わず)"].append((d, g.pnl(a, b, sig, "LOW", 0.01), b < a, gb))
                    if a2 and q2:
                        x2 = math.log(a2 / q2)
                        if x2 > 0 and abs(x2) > med:
                            res["16時台の終値(ロールオーバー前)で 上げ大→LOW"].append((d, g.pnl(a2, b, sig, "LOW", 0.01), b < a2, gb))
                mv.append(abs(x)); hist.append(math.log(b / a))
        d += dt.timedelta(days=1)
    print("==", p)
    for k, v in res.items():
        n = len(v); mu = sum(x[1] for x in v) / n; sd = statistics.pstdev([x[1] for x in v])
        yr = collections.defaultdict(float)
        for x in v: yr[x[0].year] += x[1]
        ng = [x for x in v if not x[3]]
        print("  %s: n%d 勝率 %.1f%% 1回 %+.1f pt t%.1f 赤字の年 %d/%d | ゴトー日以外 n%d %+.1f pt"
              % (k, n, 100 * sum(x[2] for x in v) / n, mu, mu / (sd / math.sqrt(n)), sum(y < 0 for y in yr.values()), len(yr), len(ng), sum(x[1] for x in ng) / len(ng)))

# 重なり: USDJPY R07(4 時間上げ・ゴトー日以外)と GBPJPY(1 時間上げ大)
def sig_days(p, L, big):
    m = g.load(p); px = lambda t: m.get(t.astimezone(UTC).strftime("%Y-%m-%d %H"))
    out = {}; hist = []; mv = []; d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 8, 28):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); a, b, q = px(s), px(s + dt.timedelta(hours=2)), px(s - dt.timedelta(hours=L))
            if a and b and q:
                x = math.log(a / q)
                if len(hist) >= 60 and x > 0 and (not big or abs(x) > statistics.median(mv[-60:])) and not e2.gotobi(d + dt.timedelta(days=1)):
                    out[d] = g.pnl(a, b, statistics.pstdev(hist[-60:]), "LOW", 0.01)
                mv.append(abs(x)); hist.append(math.log(b / a))
        d += dt.timedelta(days=1)
    return out
u, gb = sig_days("USDJPY", 4, False), sig_days("GBPJPY", 1, True)
both = sorted(set(u) & set(gb))
xs = [u[d] for d in both]; ys = [gb[d] for d in both]
print("USDJPY %d 日 / GBPJPY %d 日 / 両方 %d 日 相関 %.2f" % (len(u), len(gb), len(both), statistics.correlation(xs, ys)))
tot = collections.defaultdict(float)
for d, v in u.items(): tot[d] += v
for d, v in gb.items(): tot[d] += v
eq = pk = dd = 0
for d in sorted(tot): eq += tot[d] * 1000; pk = max(pk, eq); dd = min(dd, eq - pk)
print("2 つ合わせて 1 口ずつ: 合計 %+.0f 万円 最大の落ち込み %.0f 万円 取引日 %d" % (eq / 1e4, dd / 1e4, len(tot)))

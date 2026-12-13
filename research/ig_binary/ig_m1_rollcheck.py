"""NY 17:00 の前後で、bid・ask・中値が平均してどう動くかを見る(FXCM の 1 分足の生データ)。
07:00 の回の優位性が、切り替わりの時刻にスプレッドが片側だけ広がることによる見かけのものでないかを確かめる。
値は NY 16:50 の中値からの差(pip)の平均。使い方: python3 -I ig_m1_rollcheck.py <FXCM の 1 分足のフォルダ>"""
import sys, os, gzip, csv, collections, datetime as dt
from zoneinfo import ZoneInfo
D = sys.argv[1]; NY = ZoneInfo("America/New_York"); UTC = dt.timezone.utc
OFF = (-10, -5, -2, -1, 0, 1, 2, 3, 5, 10, 15, 30, 60, 120)
for pair in ("EURUSD", "GBPUSD", "USDJPY", "GBPJPY"):
    pip = 0.01 if pair.endswith("JPY") else 0.0001; q = {}
    for y in (2017, 2019, 2021, 2023, 2025):
        for w in range(1, 54):
            f = os.path.join(D, "%s_%d_%d.csv.gz" % (pair, y, w))
            if not os.path.exists(f): continue
            for r in csv.reader(gzip.open(f, "rt")):
                if not r or not r[0][:1].isdigit(): continue
                s = r[0]; t = dt.datetime(int(s[6:10]), int(s[0:2]), int(s[3:5]), int(s[11:13]), int(s[14:16]), tzinfo=UTC)
                h = t.astimezone(NY)
                if h.hour in (16, 17, 18, 19): q[t] = (float(r[4]), float(r[8]))
    acc = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0]); n = 0
    days = sorted({t.astimezone(NY).date() for t in q})
    for d in days:
        if d.weekday() >= 4: continue
        s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY).astimezone(UTC)
        def last(t):                       # t より前の最後の 1 分足
            for k in range(1, 6):
                x = q.get(t - dt.timedelta(minutes=k))
                if x: return x
        base = last(s - dt.timedelta(minutes=10))
        if not base: continue
        m0 = (base[0] + base[1]) / 2; ok = True; row = {}
        for o in OFF:
            x = last(s + dt.timedelta(minutes=o))
            if not x: ok = False; break
            row[o] = x
        if not ok: continue
        n += 1
        for o, x in row.items():
            a = acc[o]; a[0] += (x[0] - m0) / pip; a[1] += (x[1] - m0) / pip; a[2] += (x[1] - x[0]) / pip; a[3] += 1
    print("■ %s(%d 日)" % (pair, n)); print("   分   bid    ask    中値   スプレッド")
    for o in OFF:
        a = acc[o]; print("  %+4d  %+5.2f  %+5.2f  %+5.2f  %5.2f" % (o, a[0] / a[3], a[1] / a[3], (a[0] + a[1]) / 2 / a[3], a[2] / a[3]))

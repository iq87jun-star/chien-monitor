"""IG の株価指数・金のバイナリー(2 時間物)の下調べ。Yahoo の 1 時間足(直近 730 日だけ)。
回の時刻は未確認なので、現地の取引時間の中の毎正時開始の 2 時間を全部試す。値段は五分五分の行使価格を 50±6.7 で売買と仮定(損益分岐 56.7%)。
前半 = 最初の 1 年、後半 = 次の 1 年。10 年のデータではないので目安。
使い方: python3 -I ig_index_look.py <Yahoo の chart JSON のフォルダ>"""
import sys, os, json, math, statistics, collections, datetime as dt
from zoneinfo import ZoneInfo
D = sys.argv[1]; H = 6.7; H1 = dt.timedelta(hours=1)
SPEC = [("日本225(CME の先物で代用)", "NKD%3DF", "Asia/Tokyo", range(9, 14)),
        ("ウォール街(ダウ先物で代用)", "YM%3DF", "America/New_York", range(9, 15)),
        ("FTSE100", "%5EFTSE", "Europe/London", range(8, 15)),
        ("金(NY 先物)", "GC%3DF", "America/New_York", range(3, 16))]
def load(sym):
    r = json.load(open(os.path.join(D, sym + ".json")))["chart"]["result"][0]; q = r["indicators"]["quote"][0]; o = {}; c = {}
    for t, a, b in zip(r["timestamp"], q["open"], q["close"]):
        if a and b:
            k = dt.datetime.fromtimestamp(t, dt.timezone.utc).replace(minute=0, second=0); o[k] = a; c[k] = b
    return o, c
for name, sym, tzn, hours in SPEC:
    o, c = load(sym); tz = ZoneInfo(tzn)
    def px(t):
        t = t.astimezone(dt.timezone.utc)
        return o.get(t) or c.get(t - H1)
    days = sorted({k.astimezone(tz).date() for k in o}); mid_day = days[len(days) // 2]
    cells = collections.defaultdict(list)
    for d in days:
        if d.weekday() > 4: continue
        for h in hours:
            s = dt.datetime(d.year, d.month, d.day, h, tzinfo=tz); a, b = px(s), px(s + 2 * H1)
            if not (a and b) or a == b: continue
            up = b > a
            cells[(h, "いつも", "HIGH")].append((d, up)); cells[(h, "いつも", "LOW")].append((d, not up))
            for L in (1, 2, 4, 24):
                q = px(s - L * H1)
                if not q or q == a: continue
                m = "直前 %d 時間に%s" % (L, "上げ" if a > q else "下げ")
                cells[(h, m, "HIGH")].append((d, up)); cells[(h, m, "LOW")].append((d, not up))
    print("== %s(%s 時間、%s〜%s、%d 日)型の数 %d" % (name, tzn, days[0], days[-1], len(days), len(cells)))
    out = []
    for k, v in cells.items():
        n = len(v)
        if n < 60: continue
        p = sum(x[1] for x in v) / n; A = [x[1] for x in v if x[0] < mid_day]; B = [x[1] for x in v if x[0] >= mid_day]
        if len(A) < 25 or len(B) < 25: continue
        z = (p - 0.5) / math.sqrt(0.25 / n)
        out.append((z, k, n, p, sum(A) / len(A), sum(B) / len(B)))
    for z, k, n, p, pa, pb in sorted(out, reverse=True)[:6]:
        print("  現地 %02d:00 開始 %s → %s: n%d 勝率 %.1f%%(1 年目 %.1f / 2 年目 %.1f) z%.1f 1 回 %+.1f pt" % (k[0], k[1], k[2], n, 100 * p, 100 * pa, 100 * pb, z, 100 * p - 50 - H))

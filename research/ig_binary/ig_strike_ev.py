"""IG のラダーの実際の形(行使価格の刻み・売値と買値の差)で、2 候補の 10 年の損益を計算し直す。
画面(2026-12-11 01:43、USDJPY 03:00 終了の回)から:
  行使価格は基準(10 pip 単位)の上下 10 pip を 1/3 刻み(161.50 .53 .57 .60 .63 .67 .70)、その外は 5 pip 刻み。
  近い行使価格の売値と買値の差は 13〜14 ポイント → 片側 約 6.7。
モデル:
  理論値 = 100 × N(ln(S0/K) / σ)。σ は同じ回の直前 60 本の 2 時間の値動き(対数)の標準偏差。
  買値 = 理論値 + h、売値 = 理論値 − h(0〜100 で切る)。h = 5 / 6.7 / 8 を試す。
  判定: 終値 ≥ 行使価格 で「以上に上昇」に 100 の払い戻し(同値は HIGH 側の勝ち)。
  R07: 冬 07:00 開始、直前 4 時間に USDJPY が上げた日に、行使価格の「以上に上昇」を売る(= LOW)。
  R05: 冬 05:00 開始、直前 4 時間に下げた通貨で、行使価格の「以上に上昇」を買う(= HIGH)。
  1 ポイント = 0.1 ロットで 100 円。
使い方: python3 -I ig_strike_ev.py <duka フォルダ>
"""
import csv, gzip, sys, math, statistics, collections, datetime as dt
from zoneinfo import ZoneInfo
NY, UTC = ZoneInfo("America/New_York"), dt.timezone.utc
D = sys.argv[1] if len(sys.argv) > 1 else "duka"

def rd(f):
    m = {}
    for r in csv.DictReader(gzip.open(f, "rt")):
        if float(r["volume"]) > 0: m[r["timestamp"][:13]] = float(r["open"])
    return m

def gotobi(d):
    import calendar
    last = calendar.monthrange(d.year, d.month)[1]; s = set()
    for t in (5, 10, 15, 20, 25, last):
        x = dt.date(d.year, d.month, t)
        while x.weekday() >= 5: x -= dt.timedelta(days=1)
        s.add(x)
    return d in s

def strikes(s0):
    base = round(s0, 1)
    ks = {round(base + j * 0.1 / 3, 2) for j in range(-3, 4)}
    ks |= {round(base + 0.1 + 0.05 * j, 2) for j in range(1, 6)} | {round(base - 0.1 - 0.05 * j, 2) for j in range(1, 6)}
    return sorted(ks)

N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))

def events(pair, ny_hour):
    bo, ao = rd(f"{D}/{pair}_hour.csv.gz"), rd(f"{D}/{pair}_hour_ask.csv.gz")
    def mid(t):
        k = t.astimezone(UTC).strftime("%Y-%m-%d %H")
        return (bo[k] + ao[k]) / 2 if k in bo and k in ao else None
    out, hist = [], []
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 8, 28):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, ny_hour, tzinfo=NY)
            q, a, b = mid(s - dt.timedelta(hours=4)), mid(s), mid(s + dt.timedelta(hours=2))
            if a and b:
                if len(hist) >= 60 and q:
                    sig = statistics.pstdev(hist[-60:])
                    out.append(dict(d=d, q=q, a=a, b=b, sig=sig, gotobi=gotobi(d + dt.timedelta(days=1))))
                hist.append(math.log(b / a))
        d += dt.timedelta(days=1)
    return out

def trade(e, side, h, pick):
    ks = strikes(e["a"])
    i = min(range(len(ks)), key=lambda j: abs(ks[j] - e["a"]))
    i = max(0, min(len(ks) - 1, i + pick))
    K = ks[i]
    fair = 100 * N(math.log(e["a"] / K) / e["sig"])
    pay = 100 if e["b"] >= K else 0
    if side == "LOW":   # 「以上に上昇」を売る
        prem = max(0.0, fair - h); return prem - pay, pay == 0, prem, K - e["a"]
    prem = min(100.0, fair + h); return pay - prem, pay == 100, prem, K - e["a"]

def report(lab, evs, side, sel):
    print("==", lab)
    for h in (5.0, 6.7, 8.0):
        for pick, pl in ((0, "一番近い"), (1, "一つ上"), (-1, "一つ下")):
            r = [(e["d"], *trade(e, side, h, pick)) for e in evs if sel(e)]
            if not r: continue
            pnl = [x[1] for x in r]; wins = sum(x[2] for x in r); n = len(r)
            yr = collections.defaultdict(float)
            for x in r: yr[x[0].year] += x[1]
            neg = sum(v < 0 for v in yr.values())
            a = [x[1] for x in r if x[0] < dt.date(2021, 7, 1)]; b = [x[1] for x in r if x[0] >= dt.date(2021, 7, 1)]
            sd = statistics.pstdev(pnl)
            print("  片側 %.1f %s: n%d 勝率 %.1f%% 平均の値段 %.1f 1 回 %+.2f pt(前半 %+.2f / 後半 %+.2f) t%.1f 0.1ロット 1 回 %+d 円 赤字の年 %d/%d 平均ずれ %+.1f pip"
                  % (h, pl, n, 100 * wins / n, sum(x[3] for x in r) / n, sum(pnl) / n, sum(a) / len(a), sum(b) / len(b),
                     (sum(pnl) / n) / (sd / math.sqrt(n)), round(100 * sum(pnl) / n), neg, len(yr), 100 * sum(x[4] for x in r) / n))

if __name__ == "__main__":
    u7 = events("USDJPY", 17)
    report("07:00 の回 USDJPY LOW(上げた日・ゴトー日以外)", u7, "LOW", lambda e: e["a"] > e["q"] and not e["gotobi"])
    report("07:00 の回 USDJPY LOW(上げた日・ゴトー日も含む)", u7, "LOW", lambda e: e["a"] > e["q"])
    report("参考: 07:00 の回 USDJPY 毎日 LOW(合図なし)", u7, "LOW", lambda e: True)
    for p in ("USDJPY", "AUDJPY", "GBPJPY"):
        report("05:00 の回 %s HIGH(下げた日)" % p, events(p, 15), "HIGH", lambda e: e["a"] < e["q"])

"""ザオプション側の原理 P14(値動きの「主因」で勝率が分かれる)を IG の候補に当てる。
USDJPY の直前 4 時間の値動きを 円の側(EURJPY の動き)と ドルの側(残り = EURUSD の動きの逆)に分け、大きいほうを主因とする。
先に決めた見立て(ザオプションの夜の USDJPY と同じ向き): 円が主因の日のほうが戻りが強い。
使い方: python3 -I ig_cause.py <duka フォルダ>"""
import sys, math, statistics, collections, datetime as dt
sys.path.insert(0, '/home/user/chien-monitor/research/ig_binary')
import ig_search2 as g, ig_strike_ev as e2
NY, UTC, CUT, H1 = g.NY, g.UTC, g.CUT, dt.timedelta(hours=1)
M = {p: g.load(p) for p in ("USDJPY", "EURJPY")}
px = lambda p, t: M[p].get(t.astimezone(UTC).strftime("%Y-%m-%d %H"))
for lab, hour, side, skip in (("07:00 の回 USDJPY 上げ → LOW(ゴトー日以外)", 17, "LOW", True), ("05:00 の回 USDJPY 下げ → HIGH", 15, "HIGH", False)):
    rows = []; hist = []; d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 8, 28):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, hour, tzinfo=NY); a, b, q = px("USDJPY", s), px("USDJPY", s + 2 * H1), px("USDJPY", s - 4 * H1)
            if a and b and q:
                x = math.log(a / q)
                ej = [px("EURJPY", s), px("EURJPY", s - 4 * H1)]
                if len(hist) >= 60 and x != 0 and ((x > 0) == (side == "LOW")) and all(ej) and not (skip and e2.gotobi(d + dt.timedelta(days=1))):
                    jpy = math.log(ej[0] / ej[1]); usd = x - jpy; sgn = 1 if x > 0 else -1   # USDJPY = EURJPY ÷ EURUSD; sgn = 1 if x > 0 else -1
                    cause = "円が主因" if jpy * sgn >= usd * sgn else "ドルが主因"
                    K = min(g.strikes(a, 0.01), key=lambda k: abs(k - a))
                    rows.append((d, cause, g.pnl(a, b, statistics.pstdev(hist[-60:]), side, 0.01), (b < K) if side == "LOW" else (b >= K)))
                hist.append(math.log(b / a))
        d += dt.timedelta(days=1)
    print("==", lab)
    for c in ("全部", "円が主因", "ドルが主因"):
        v = [r for r in rows if c == "全部" or r[1] == c]; pl = [r[2] for r in v]; n = len(v)
        A = [r[2] for r in v if r[0] < CUT]; B = [r[2] for r in v if r[0] >= CUT]
        yr = collections.defaultdict(list)
        for r in v: yr[r[0].year].append(r[2])
        print("  %s: n%d 勝率 %.1f%% 1回 %+.1f pt(前半 %+.1f / 後半 %+.1f) t%.1f 赤字の年 %d/%d"
              % (c, n, 100 * sum(r[3] for r in v) / n, sum(pl) / n, sum(A) / len(A), sum(B) / len(B), (sum(pl) / n) / (statistics.pstdev(pl) / math.sqrt(n)), sum(sum(x) < 0 for x in yr.values()), len(yr)))

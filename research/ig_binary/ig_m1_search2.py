"""07:00 の回(NY 17:00)を、開始ちょうどの値で判定する合図に広げて探す(1 分足、7 通貨)。
合図: 開始の L 分前から開始までの動き(L = 5, 15, 30, 60, 120, 240)が、上げ → LOW / 下げ → HIGH(逆張り)。
大きさの条件: なし / 直近 60 回の中央値より大きい / 上位 25% より大きい。ゴトー日は分けない。
入るのは開始の 2 分後(主)とちょうど(参考)。選ぶ基準: 前半(〜2021-06)の 2 分後の t が 3.5 以上。後半で確かめる。
使い方: python3 -I ig_m1_search2.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]; sys.argv = sys.argv[:1]
import m1
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY, CUT, Hh = dt.timedelta(minutes=1), dt.timedelta(days=1), dt.date(2021, 7, 1), 6.7
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def pnl(a, b, sig, side, pip):
    K = round(a / pip / (10 / 3)) * (10 / 3) * pip
    fair = 100 * N(math.log(a / K) / sig); pay = 100 if b >= K - 1e-9 else 0
    return (max(0.0, fair - Hh) - pay) if side == "LOW" else (pay - min(100.0, fair + Hh))
def ts(v):
    n = len(v)
    if n < 40: return 0.0, 0.0, n
    m = sum(v) / n; return m, m / (statistics.pstdev(v) / math.sqrt(n)), n
PAIRS = (("USDJPY", .01), ("GBPJPY", .01), ("EURJPY", .01), ("AUDJPY", .01), ("EURUSD", .0001), ("GBPUSD", .0001), ("AUDUSD", .0001))
LS = (5, 15, 30, 60, 120, 240); rows = []; cells = 0
for pair, pip in PAIRS:
    a_ = m1.load(D, pair); hist = {0: [], 2: []}; mv = {L: [] for L in LS}; res = {}
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); a, b = m1.at(a_, s), m1.at(a_, s + 120 * MN); e = {0: a, 2: m1.at(a_, s + 2 * MN)}
            if a and b and e[2]:
                if len(hist[0]) >= 60:
                    sg = {k: statistics.pstdev(hist[k][-60:]) for k in (0, 2)}
                    for L in LS:
                        q = m1.at(a_, s - L * MN)
                        if not q or q == a: continue
                        x = math.log(a / q); side = "LOW" if x > 0 else "HIGH"; h = sorted(mv[L][-60:])
                        for th in (0, 1, 2):
                            if th and (len(h) < 60 or abs(x) <= h[30 if th == 1 else 45]): continue
                            for k in (0, 2): res.setdefault((L, th, side, k), []).append((d, pnl(e[k], b, sg[k], side, pip)))
                        mv[L].append(abs(x))
                else:
                    for L in LS:
                        q = m1.at(a_, s - L * MN)
                        if q and q != a: mv[L].append(abs(math.log(a / q)))
                for k in (0, 2): hist[k].append(math.log(b / e[k]))
        d += DAY
    for (L, th, side, k), v in res.items():
        if k != 2: continue
        cells += 1; A = [p for dd, p in v if dd < CUT]; B = [p for dd, p in v if dd >= CUT]; v0 = res[(L, th, side, 0)]
        rows.append((ts(A)[1], pair, L, th, side, ts(A), ts(B), ts([p for _, p in v]), ts([p for _, p in v0])))
rows.sort(reverse=True); TH = ("なし", "中央値より大", "上位 25%")
print("調べた数:", cells, "通り。前半の t が 3.5 以上:", sum(r[0] >= 3.5 for r in rows))
print("前半の t の上位 20(2 分後に入る。前半 / 後半 / 全体 / 参考: ちょうど)")
for r in rows[:20]:
    print("  %s %3d 分 %s → %s | 前半 %+.1f pt t%.1f n%d | 後半 %+.1f pt t%.1f n%d | 全体 %+.1f t%.1f | ちょうど %+.1f t%.1f"
          % (r[1], r[2], TH[r[3]], r[4], r[5][0], r[5][1], r[5][2], r[6][0], r[6][1], r[6][2], r[7][0], r[7][1], r[8][0], r[8][1]))

"""07:00 の回の候補を「きれいな合図」で確かめる(1 分足)。
NY 17:00 はスプレッドが広がり、中値がゆれる。合図と入る値段の両方に 17:00 の値を使うと、ゆれが戻るだけで勝って見えるおそれがある。
合図を 17:00 の m 分前の値(スプレッドが普通の時刻)で決め、入る値段は開始ちょうど / 2 分後 / 5 分後のまま比べる。
使い方: python3 -I ig_m1_clean.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]
import m1, ig_dd50 as B
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY, CUT = dt.timedelta(minutes=1), dt.timedelta(days=1), dt.date(2021, 7, 1)
def line(v):
    n = len(v)
    if n < 30: return "n%d" % n
    pl = [x[1] for x in v]; A = [x[1] for x in v if x[0] < CUT]; Bh = [x[1] for x in v if x[0] >= CUT]
    return "n%d 勝率 %.1f%% %+.1f pt(前半 %+.1f / 後半 %+.1f)t%.1f" % (n, 100 * sum(x[1] > 0 for x in v) / n, sum(pl) / n, sum(A) / max(1, len(A)), sum(Bh) / max(1, len(Bh)), (sum(pl) / n) / (statistics.pstdev(pl) / math.sqrt(n)))
for pair, L, side, big in (("EURUSD", 60, "HIGH", True), ("GBPUSD", 60, "HIGH", True), ("GBPJPY", 60, "LOW", True), ("USDJPY", 240, "LOW", False)):
    pip = 0.01 if pair.endswith("JPY") else 0.0001; a_ = m1.load(D, pair); res = collections.defaultdict(list); mv = collections.defaultdict(list); hist = collections.defaultdict(list)
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); b = m1.at(a_, s + 120 * MN)
            if b:
                for k in (0, 2, 5):
                    e = m1.at(a_, s + k * MN)
                    if e:
                        for m in (0, 5, 10, 30):
                            a, q = m1.at(a_, s - m * MN), m1.at(a_, s - (m + L) * MN)
                            if not a or not q: continue
                            x = math.log(a / q); h = mv[m] if k == 0 else None
                            ok = x != 0 and ((x > 0) == (side == "LOW")) and (not big or (len(mv[m]) >= 60 + (k > 0) and abs(x) > statistics.median((mv[m][:-1] if k > 0 else mv[m])[-60:])))
                            if ok and len(hist[k]) >= 60: res[(m, k)].append((d, B.pnl(e, b, statistics.pstdev(hist[k][-60:]), side, pip, 6.7)))
                            if k == 0: mv[m].append(abs(x))
                        hist[k].append(math.log(b / e))
        d += DAY
    print("■ %s %s(合図の長さ %d 分)" % (pair, side, L))
    for m in (0, 5, 10, 30):
        for k in (0, 2, 5):
            print("  合図を %2d 分前の値で決める・%s: %s" % (m, ("開始ちょうど" if k == 0 else "%d 分後に入る" % k), line(res[(m, k)])))

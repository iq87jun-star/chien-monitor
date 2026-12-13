"""07:00 の回(NY 17:00)で「直前 1 時間に大きく動いた日は逆へ」を 7 通貨・上下両方に当てる(1 分足)。
いま持っている 2 候補(GBPJPY 上げ → LOW、GBPUSD 下げ → HIGH)と同じ決まりを、ほかの通貨・逆の向き・もっと大きい動きに広げて見る。
大きさの基準: 直近 60 回の 1 時間の動きの 50% 点 / 75% 点。入る時刻: 開始ちょうど / 2 分後。値段: 一番近い行使価格、理論値 ∓ 6.7。
使い方: python3 -I ig_m1_fade7.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]
import m1, ig_dd50 as B
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); MN, DAY, CUT = dt.timedelta(minutes=1), dt.timedelta(days=1), dt.date(2021, 7, 1)
def line(lab, v):
    n = len(v)
    if n < 30: return "%s n%d" % (lab, n)
    pl = [x[1] for x in v]; A = [x[1] for x in v if x[0] < CUT]; Bh = [x[1] for x in v if x[0] >= CUT]; yr = collections.defaultdict(float)
    for x in v: yr[x[0].year] += x[1]
    t = (sum(pl) / n) / (statistics.pstdev(pl) / math.sqrt(n)); tA = (sum(A) / len(A)) / (statistics.pstdev(A) / math.sqrt(len(A))) if len(A) > 10 else 0
    return "%s n%d 勝率 %.1f%% %+.1f pt(前半 %+.1f t%.1f / 後半 %+.1f)t%.1f 赤字の年 %d/%d%s" % (lab, n, 100 * sum(x[1] > 0 for x in v) / n, sum(pl) / n, sum(A) / max(1, len(A)), tA, sum(Bh) / max(1, len(Bh)), t, sum(y < 0 for y in yr.values()), len(yr), " ★" if tA >= 2.5 and sum(Bh) > 0 and t >= 3 else "")
for pair in ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "EURUSD", "GBPUSD", "AUDUSD"):
    pip = 0.01 if pair.endswith("JPY") else 0.0001; a_ = m1.load(D, pair); mv = []; hist = {0: [], 2: []}; res = collections.defaultdict(list)
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); a, q, b = m1.at(a_, s), m1.at(a_, s - 60 * MN), m1.at(a_, s + 120 * MN)
            if a and q and b:
                x = math.log(a / q)
                for k in (0, 2):
                    e = m1.at(a_, s + k * MN)
                    if not e: continue
                    if len(mv) >= 60 and len(hist[k]) >= 60 and x != 0:
                        srt = sorted(mv[-60:]); side = "LOW" if x > 0 else "HIGH"; sig = statistics.pstdev(hist[k][-60:])
                        for qn, th in (("50%", srt[30]), ("75%", srt[45])):
                            if abs(x) > th: res[(side, qn, k)].append((d, B.pnl(e, b, sig, side, pip, 6.7)))
                    hist[k].append(math.log(b / e))
                mv.append(abs(x))
        d += DAY
    print("■", pair)
    for side in ("LOW", "HIGH"):
        for qn in ("50%", "75%"):
            print("  %s・%s点より大: %s" % ("上げ → LOW " if side == "LOW" else "下げ → HIGH", qn, line("ちょうど", res[(side, qn, 0)])))
            print("  %s             %s" % ("           ", line("2 分後 ", res[(side, qn, 2)])))

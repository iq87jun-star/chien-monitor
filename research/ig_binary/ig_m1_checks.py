"""ザオプション側の 1 分足(FXCM、bid と ask の中値、2016-01〜2026-12 初め)で IG の候補を確かめる。
(1) 07:00 の回の 3 候補を別のデータ元で確かめ、入るのが遅れた場合(開始の k 分後)を見る。
(2) ザオプションの仲値の脚(ゴトー日 09:55 に LOW)を IG の回の形に置く: 冬 09:00〜11:00 の回に 09:55 で入り 11:00 判定、夏 08:00〜10:00 の回に 09:55 で入り 10:00 判定。
値段: 入った時の価格に一番近い行使価格(3.3 pip 刻み)、理論値 ∓ 6.7。値動きの大きさは直近 60 回の同じ窓。
使い方: python3 -I ig_m1_checks.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, '/home/user/chien-monitor/research/ig_binary')
D = sys.argv[1]; sys.argv = sys.argv[:1]
import m1
from zoneinfo import ZoneInfo
NY, JST, UTC = ZoneInfo("America/New_York"), ZoneInfo("Asia/Tokyo"), dt.timezone.utc
Hh, CUT, MN = 6.7, dt.date(2021, 7, 1), dt.timedelta(minutes=1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def gotobi(d):
    import calendar
    last = calendar.monthrange(d.year, d.month)[1]; s = set()
    for t in (5, 10, 15, 20, 25, last):
        x = dt.date(d.year, d.month, t)
        while x.weekday() >= 5: x -= dt.timedelta(days=1)
        s.add(x)
    return d in s
def pnl(a, b, sig, side, pip):
    K = round(a / pip / (10 / 3)) * (10 / 3) * pip   # 3.3 pip 刻みで一番近い行使価格
    fair = 100 * N(math.log(a / K) / sig); pay = 100 if b >= K - 1e-9 else 0
    return ((max(0.0, fair - Hh) - pay), pay == 0) if side == "LOW" else ((pay - min(100.0, fair + Hh)), pay == 100)
def show(lab, v):
    n = len(v)
    if n < 30: print("  %s: n%d(少ない)" % (lab, n)); return
    pl = [x[1] for x in v]; A = [x[1] for x in v if x[0] < CUT]; B = [x[1] for x in v if x[0] >= CUT]
    yr = collections.defaultdict(float)
    for x in v: yr[x[0].year] += x[1]
    print("  %s: n%d 勝率 %.1f%% 1回 %+.1f pt(前半 %+.1f / 後半 %+.1f) t%.1f 赤字の年 %d/%d"
          % (lab, n, 100 * sum(x[2] for x in v) / n, sum(pl) / n, sum(A) / max(1, len(A)), sum(B) / max(1, len(B)), (sum(pl) / n) / (statistics.pstdev(pl) / math.sqrt(n)), sum(y < 0 for y in yr.values()), len(yr)))
print("(1) 07:00 の回(NY 17:00)。合図は開始時の値で判定、入るのが k 分遅れた場合")
for pair, L, side, big, skipg, pip in (("USDJPY", 240, "LOW", False, True, 0.01), ("GBPJPY", 60, "LOW", True, True, 0.01), ("GBPUSD", 60, "HIGH", True, False, 0.0001)):
    a_ = m1.load(D, pair); res = collections.defaultdict(list); hist = collections.defaultdict(list); mv = []
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY); a, q, b = m1.at(a_, s), m1.at(a_, s - L * MN), m1.at(a_, s + 120 * MN)
            if a and q and b:
                x = math.log(a / q); ok = x != 0 and ((x > 0) == (side == "LOW")) and (not big or (len(mv) >= 60 and abs(x) > statistics.median(mv[-60:])))
                if skipg and gotobi(d + dt.timedelta(days=1)): ok = False
                for k in (0, 1, 2, 3, 5, 10, 25, 60):
                    e = m1.at(a_, s + k * MN)
                    if not e: continue
                    if ok and len(hist[k]) >= 60:
                        p, w = pnl(e, b, statistics.pstdev(hist[k][-60:]), side, pip); res[k].append((d, p, w))
                    hist[k].append(math.log(b / e))
                mv.append(abs(x))
        d += dt.timedelta(days=1)
    print(" ", pair, side)
    for k in sorted(res): show("  開始の %2d 分後に入る" % k, res[k])
print("(2) 仲値(ゴトー日 09:55 JST に LOW)を IG の回に置く")
a_ = m1.load(D, "USDJPY")
for lab, only_g in (("ゴトー日", True), ("参考: ゴトー日以外の平日", False)):
    res = collections.defaultdict(list); hist = collections.defaultdict(list)
    d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 12, 4):
        if d.weekday() < 5:
            e_t = dt.datetime(d.year, d.month, d.day, 9, 55, tzinfo=JST); winter = not bool(e_t.astimezone(NY).dst())
            end = dt.datetime(d.year, d.month, d.day, 11 if winter else 10, 0, tzinfo=JST)
            if not (d.weekday() == 0 and not winter and False):
                e, b, r0 = m1.at(a_, e_t), m1.at(a_, end), m1.at(a_, e_t - 25 * MN)
                b10 = m1.at(a_, e_t + 10 * MN)
                if e and b and r0 and b10:
                    key = "冬(09:55 → 11:00 判定)" if winter else "夏(09:55 → 10:00 判定)"
                    if gotobi(d) == only_g and len(hist[key]) >= 60:
                        p, w = pnl(e, b, statistics.pstdev(hist[key][-60:]), "LOW", 0.01)
                        res[key].append((d, p, w))
                        if e > r0: res[key + " 09:30 から上げた日"].append((d, p, w))
                        res["比較: 09:55 → 10:05(ザオプションの形、勝率だけ)"].append((d, 100 * (b10 < e) - 50 - Hh, b10 < e))
                    hist[key].append(math.log(b / e))
        d += dt.timedelta(days=1)
    print(" ", lab)
    for k in sorted(res): show("  " + k, res[k])

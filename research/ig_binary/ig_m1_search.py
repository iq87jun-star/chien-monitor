"""1 分足での探索(IG の 2 時間物、7 通貨、全 12 回)。実際に手で入れる形だけを試す。
入る時刻: 回の開始の 2 分後 / 終了の 30・15・5 分前。合図: 入る 5 分前の値と、その L 分前(15・60・240 分)の値の比較(通知が間に合う形)。
型: 上げ / 下げ × HIGH / LOW × 全部 / 大きい日(直近 60 回の中央値より大きい)。値段: 入った時の一番近い行使価格(3.3 pip 刻み)、理論値 ∓ 6.7、値動きは直近 60 回の同じ窓。
選び方: 前半(〜2021-06)で 1 回 +2 以上かつ t3.5 以上 → 後半で確かめる。
使い方: python3 -I ig_m1_search.py <FXCM の 1 分足のフォルダ>"""
import sys, os, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1]
import m1
from zoneinfo import ZoneInfo
NY, UTC = ZoneInfo("America/New_York"), dt.timezone.utc
Hh, CUT, MN = 6.7, dt.date(2021, 7, 1), dt.timedelta(minutes=1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
def pnl2(a, b, sig, pip):
    K = round(a / pip / (10 / 3)) * (10 / 3) * pip
    fair = 100 * N(math.log(a / K) / sig); pay = 100 if b >= K - 1e-9 else 0
    return max(0.0, fair - Hh) - pay, pay - min(100.0, fair + Hh)     # (LOW, HIGH)
def open_round(s):
    n = s.astimezone(NY); w, h = n.weekday(), n.hour
    if w == 5: return False
    if w == 6: return h >= 19
    if w == 4: return h <= 13
    return True
def main():
    cells = collections.defaultdict(list)
    for p in ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "EURUSD", "GBPUSD", "AUDUSD"):
        A = m1.load(D, p); pip = 0.01 if p.endswith("JPY") else 0.0001
        hist = collections.defaultdict(list); mv = collections.defaultdict(list)
        d = dt.date(2016, 1, 3)
        while d < dt.date(2026, 12, 4):
            for h in range(1, 24, 2):
                s = dt.datetime(d.year, d.month, d.day, h, tzinfo=NY)
                if not open_round(s): continue
                b = m1.at(A, s + 120 * MN)
                if not b: continue
                for off in (2, 90, 105, 115):
                    e_t = s + off * MN; a = m1.at(A, e_t, 5); ref = m1.at(A, e_t - 5 * MN, 10)
                    if not a or not ref: continue
                    key = (h, off)
                    if len(hist[key]) >= 60:
                        pl = pnl2(a, b, statistics.pstdev(hist[key][-60:]), pip)
                        for L in (15, 60, 240):
                            q = m1.at(A, e_t - (5 + L) * MN, 10)
                            if not q: continue
                            x = math.log(ref / q); k2 = key + (L,)
                            big = len(mv[k2]) >= 60 and abs(x) > statistics.median(mv[k2][-60:]); mv[k2].append(abs(x))
                            if x == 0: continue
                            for i, side in enumerate(("LOW", "HIGH")):
                                mode = ("上げ→" if x > 0 else "下げ→") + side
                                cells[(p, h, off, L, mode, "全部")].append((d, pl[i]))
                                if big: cells[(p, h, off, L, mode, "大きい日")].append((d, pl[i]))
                    hist[key].append(math.log(b / a))
            d += dt.timedelta(days=1)
        print("読んだ", p, flush=True)
    def st(v):
        if len(v) < 30: return None
        mu = sum(v) / len(v); sd = statistics.pstdev(v) or 1
        return mu, mu / (sd / math.sqrt(len(v))), len(v)
    sel = []
    for k, v in cells.items():
        a = st([x for dd, x in v if dd < CUT]); b = st([x for dd, x in v if dd >= CUT])
        if a and b and a[0] >= 2 and a[1] >= 3.5: sel.append((k, a, b))
    print("型の数:", len(cells), " 前半で選ばれた型:", len(sel))
    for k, a, b in sorted(sel, key=lambda z: -z[2][1]):
        p, h, off, L, mode, big = k
        when = "開始の 2 分後" if off == 2 else "終了の %d 分前" % (120 - off)
        print("%s 冬 JST %02d:00 開始の回 %s 直前 %3d 分 %s %s: 前半 %+.1f t%.1f n%d / 後半 %+.1f t%.1f n%d"
              % (p, (h + 14) % 24, when, L, mode, big, a[0], a[1], a[2], b[0], b[1], b[2]))
main()

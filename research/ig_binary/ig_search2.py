"""IG 2 時間物の他の優位の探索(実際のラダーの値段で)。ig_strike_ev.py と同じ値段のモデル(片側 6.7、一番近い行使価格)。
探す型: 12 回 × 5 通貨 × 直前の値動きの長さ(1・2・4・8・24 時間)× 直前に上げた / 下げた × HIGH / LOW × 値動きの大きさ(全部 / 大きい日だけ)。
直前の 60 回の値動きの標準偏差で値段を付ける。値動きの大きさ「大」= 直前 L 時間の値動きの絶対値が、その回の直前 60 回の中央値より大きい。
選び方(当てはめすぎを避ける): 前半(2016-01〜2021-06)で 1 回 +2 ポイント以上かつ t 3 以上の型だけ選び、後半(2021-07〜2026-08)で確かめる。
使い方: python3 -I ig_search2.py <duka フォルダ>
"""
import csv, gzip, sys, math, statistics, collections, datetime as dt
from zoneinfo import ZoneInfo
NY, JST, UTC = ZoneInfo("America/New_York"), ZoneInfo("Asia/Tokyo"), dt.timezone.utc
D = sys.argv[1] if len(sys.argv) > 1 else "duka"
H, CUT = 6.7, dt.date(2021, 7, 1)
N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))

def load(p):
    def rd(f):
        m = {}
        for r in csv.DictReader(gzip.open(f, "rt")):
            if float(r["volume"]) > 0: m[r["timestamp"][:13]] = float(r["open"])
        return m
    b, a = rd(f"{D}/{p}_hour.csv.gz"), rd(f"{D}/{p}_hour_ask.csv.gz")
    return {k: (b[k] + a[k]) / 2 for k in b if k in a}

def strikes(s0, pip):
    base = round(s0 / (10 * pip)) * 10 * pip
    ks = [base + j * 10 * pip / 3 for j in range(-3, 4)] + [base + 10 * pip + 5 * pip * j for j in range(1, 6)] + [base - 10 * pip - 5 * pip * j for j in range(1, 6)]
    return [round(k / pip) * pip for k in ks]

def pnl(a, b, sig, side, pip):
    ks = strikes(a, pip); K = min(ks, key=lambda k: abs(k - a))
    fair = 100 * N(math.log(a / K) / sig); pay = 100 if b >= K else 0
    return (max(0.0, fair - H) - pay) if side == "LOW" else (pay - min(100.0, fair + H))

def open_round(s):
    """IG が 2 時間物を出している時間帯か: 冬で JST 月 09:00 開始〜土 03:00 開始(NY 日 19:00〜金 13:00)。"""
    n = s.astimezone(NY); w, h = n.weekday(), n.hour
    if w == 5: return False
    if w == 6: return h >= 19
    if w == 4: return h <= 13
    return True

def main():
    pairs = ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "EURUSD")
    cells = collections.defaultdict(list)
    for p in pairs:
        m = load(p); pip = 0.01 if p.endswith("JPY") else 0.0001
        def px(t): return m.get(t.astimezone(UTC).strftime("%Y-%m-%d %H"))
        hist = collections.defaultdict(list); mv = collections.defaultdict(list)
        t = dt.datetime(2016, 1, 3, tzinfo=UTC)
        while t < dt.datetime(2026, 8, 28, tzinfo=UTC):
            n = t.astimezone(NY)
            if n.hour % 2 == 1 and open_round(t):
                a, b = px(t), px(t + dt.timedelta(hours=2))
                if a and b:
                    r = n.hour
                    if len(hist[r]) >= 60:
                        sig = statistics.pstdev(hist[r][-60:])
                        up_low = (pnl(a, b, sig, "LOW", pip), pnl(a, b, sig, "HIGH", pip))
                        for L in (1, 2, 4, 8, 24):
                            q = px(t - dt.timedelta(hours=L))
                            if not q: continue
                            x = math.log(a / q); key = (r, L)
                            big = len(mv[key]) >= 60 and abs(x) > statistics.median(mv[key][-60:])
                            mv[key].append(abs(x))
                            if x == 0: continue
                            for side in ("LOW", "HIGH"):
                                mode = ("上げ→" if x > 0 else "下げ→") + side
                                v = up_low[0] if side == "LOW" else up_low[1]
                                cells[(p, r, L, mode, "全部")].append((n.date(), v))
                                if big: cells[(p, r, L, mode, "大きい日")].append((n.date(), v))
                    hist[r].append(math.log(b / a))
            t += dt.timedelta(hours=1)
    def st(v):
        if len(v) < 30: return None
        mu = sum(v) / len(v); sd = statistics.pstdev(v) or 1
        return mu, mu / (sd / math.sqrt(len(v))), len(v)
    sel = []
    for k, v in cells.items():
        a = st([x for d, x in v if d < CUT]); b = st([x for d, x in v if d >= CUT])
        if a and b and a[0] >= 2 and a[1] >= 3: sel.append((k, a, b))
    print("型の数:", len(cells), " 前半で選ばれた型:", len(sel))
    jst = lambda r: "%02d:00" % ((r + 14) % 24)
    for k, a, b in sorted(sel, key=lambda z: -z[2][1]):
        p, r, L, mode, big = k
        print("%s 冬 JST %s の回 直前 %2d 時間 %s %s: 前半 %+.1f pt t%.1f n%d / 後半 %+.1f pt t%.1f n%d"
              % (p, jst(r), L, mode, big, a[0], a[1], a[2], b[0], b[1], b[2]))

if __name__ == "__main__":
    main()

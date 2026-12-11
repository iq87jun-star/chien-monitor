"""探索の続き: (a) 合成の GBPUSD・AUDUSD を追加 (b) 回の途中(残り 1 時間)で入る型。値段と選び方は ig_search2.py と同じ。
使い方: python3 -I ig_search3.py <duka フォルダ>"""
import sys, math, statistics, collections, datetime as dt
sys.path.insert(0, '/home/user/chien-monitor/research/ig_binary')
import ig_search2 as g
NY, UTC, CUT = g.NY, g.UTC, g.CUT
D = g.D
def main():
    base = {p: g.load(p) for p in ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "EURUSD")}
    u = base["USDJPY"]
    base["GBPUSD"] = {k: v / u[k] for k, v in base["GBPJPY"].items() if k in u}
    base["AUDUSD"] = {k: v / u[k] for k, v in base["AUDJPY"].items() if k in u}
    cells = collections.defaultdict(list)
    for p, m in base.items():
        pip = 0.01 if p.endswith("JPY") else 0.0001
        px = lambda t: m.get(t.astimezone(UTC).strftime("%Y-%m-%d %H"))
        for off in (0, 1):   # 0 = 回の開始で入る、1 = 残り 1 時間で入る
            if off == 0 and p not in ("GBPUSD", "AUDUSD"): continue   # 済み
            hist = collections.defaultdict(list); mv = collections.defaultdict(list)
            t = dt.datetime(2016, 1, 3, tzinfo=UTC)
            while t < dt.datetime(2026, 8, 28, tzinfo=UTC):
                n = t.astimezone(NY)
                if n.hour % 2 == 1 and g.open_round(t):
                    s = t + dt.timedelta(hours=off); a, b = px(s), px(t + dt.timedelta(hours=2)); r = n.hour
                    if a and b:
                        if len(hist[r]) >= 60:
                            sig = statistics.pstdev(hist[r][-60:])
                            pl = (g.pnl(a, b, sig, "LOW", pip), g.pnl(a, b, sig, "HIGH", pip))
                            for L in (1, 2, 4, 8, 24):
                                q = px(s - dt.timedelta(hours=L))
                                if not q: continue
                                x = math.log(a / q); key = (r, L)
                                big = len(mv[key]) >= 60 and abs(x) > statistics.median(mv[key][-60:])
                                mv[key].append(abs(x))
                                if x == 0: continue
                                for i, side in enumerate(("LOW", "HIGH")):
                                    mode = ("上げ→" if x > 0 else "下げ→") + side
                                    cells[(p, r, off, L, mode, "全部")].append((n.date(), pl[i]))
                                    if big: cells[(p, r, off, L, mode, "大きい日")].append((n.date(), pl[i]))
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
    for k, a, b in sorted(sel, key=lambda z: -z[2][1]):
        p, r, off, L, mode, big = k
        print("%s 冬 JST %02d:00 開始の回 %s 直前 %2d 時間 %s %s: 前半 %+.1f pt t%.1f n%d / 後半 %+.1f pt t%.1f n%d"
              % (p, (r + 14) % 24, "残り1時間で" if off else "開始で", L, mode, big, a[0], a[1], a[2], b[0], b[1], b[2]))
main()

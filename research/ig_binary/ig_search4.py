"""広げ方の探索: (a) 当日物(判定は冬 JST 01・09・13・17・21 時 = NY 11・19・23・3・7 時)に残り 1〜8 時間で入る型
(b) 07:00 の回 USDJPY LOW の絞り込み(曜日・値動きの大きさ・1 時間も上げ) (c) 07:00 で入り 08:00 に途中決済。
値段は ig_search2 と同じ仮定(片側 6.7、一番近い行使価格)。当日物の刻みと差は未確認なので (a) は目安。
使い方: python3 -I ig_search4.py <duka フォルダ>"""
import sys, math, statistics, collections, datetime as dt
sys.path.insert(0, '/home/user/chien-monitor/research/ig_binary')
import ig_search2 as g, ig_strike_ev as e2
NY, UTC, CUT, H1 = g.NY, g.UTC, g.CUT, dt.timedelta(hours=1)
def st(v):
    if len(v) < 30: return None
    mu = sum(v) / len(v); sd = statistics.pstdev(v) or 1
    return mu, mu / (sd / math.sqrt(len(v))), len(v)
def part_a():
    cells = collections.defaultdict(list)
    for p in ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "EURUSD"):
        m = g.load(p); pip = 0.01 if p.endswith("JPY") else 0.0001
        px = lambda t: m.get(t.astimezone(UTC).strftime("%Y-%m-%d %H"))
        hist = collections.defaultdict(list); mv = collections.defaultdict(list)
        t = dt.datetime(2016, 1, 3, tzinfo=UTC)
        while t < dt.datetime(2026, 8, 28, tzinfo=UTC):
            n = t.astimezone(NY)
            if n.hour in (11, 19, 23, 3, 7):
                b = px(t)
                for rem in (1, 3, 4, 5, 6, 7, 8):
                    s = t - rem * H1; sn = s.astimezone(NY)
                    if not (g.open_round(s) and b): continue
                    if sn.weekday() == 6 and sn.hour < 19: continue
                    a = px(s)
                    if not a: continue
                    key = (n.hour, rem)
                    if len(hist[key]) >= 60:
                        sig = statistics.pstdev(hist[key][-60:])
                        pl = (g.pnl(a, b, sig, "LOW", pip), g.pnl(a, b, sig, "HIGH", pip))
                        for L in (1, 2, 4, 8, 24):
                            q = px(s - L * H1)
                            if not q: continue
                            x = math.log(a / q); k2 = key + (L,)
                            big = len(mv[k2]) >= 60 and abs(x) > statistics.median(mv[k2][-60:]); mv[k2].append(abs(x))
                            if x == 0: continue
                            for i, side in enumerate(("LOW", "HIGH")):
                                mode = ("上げ→" if x > 0 else "下げ→") + side
                                cells[(p, n.hour, rem, L, mode, "全部")].append((n.date(), pl[i]))
                                if big: cells[(p, n.hour, rem, L, mode, "大きい日")].append((n.date(), pl[i]))
                    hist[key].append(math.log(b / a))
            t += H1
    sel = []
    for k, v in cells.items():
        a = st([x for d, x in v if d < CUT]); b = st([x for d, x in v if d >= CUT])
        if a and b and a[0] >= 2 and a[1] >= 3.5: sel.append((k, a, b))
    print("(a) 当日物: 型の数", len(cells), " 前半で選ばれた型(t3.5 以上):", len(sel))
    for k, a, b in sorted(sel, key=lambda z: -z[2][1])[:25]:
        p, eh, rem, L, mode, big = k
        print("  %s 判定 冬 JST %02d:00 残り %d 時間で入る(JST %02d:00) 直前 %2d 時間 %s %s: 前半 %+.1f t%.1f n%d / 後半 %+.1f t%.1f n%d"
              % (p, (eh + 14) % 24, rem, (eh + 14 - rem) % 24, L, mode, big, a[0], a[1], a[2], b[0], b[1], b[2]))
def part_bc():
    m = g.load("USDJPY"); px = lambda t: m.get(t.astimezone(UTC).strftime("%Y-%m-%d %H"))
    rows = []; hist = []; h1 = []; mv = []; d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 8, 28):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, 17, tzinfo=NY)
            a, b, q, q1, mid = px(s), px(s + 2 * H1), px(s - 4 * H1), px(s - H1), px(s + H1)
            if a and b and q:
                x = math.log(a / q)
                if len(hist) >= 60 and x > 0 and not e2.gotobi(d + dt.timedelta(days=1)):
                    sig = statistics.pstdev(hist[-60:]); med = statistics.median(mv[-60:])
                    ks = g.strikes(a, 0.01); K = min(ks, key=lambda k: abs(k - a))
                    prem = max(0.0, 100 * g.N(math.log(a / K) / sig) - g.H)
                    hold = prem - (100 if b >= K else 0)
                    early = None
                    if mid and len(h1) >= 60:
                        s1 = statistics.pstdev(h1[-60:]); early = prem - min(100.0, 100 * g.N(math.log(mid / K) / s1) + g.H)
                    rows.append(dict(d=d, hold=hold, early=early, big=abs(x) > med, up1=bool(q1 and a > q1), wd=(d + dt.timedelta(days=1)).weekday(), sig=sig))
                mv.append(abs(x)); hist.append(math.log(b / a))
                if mid: h1.append(math.log(b / mid))
        d += dt.timedelta(days=1)
    def show(lab, r, key="hold"):
        v = [x[key] for x in r if x[key] is not None]; A = [x[key] for x in r if x[key] is not None and x["d"] < CUT]; B = [x[key] for x in r if x[key] is not None and x["d"] >= CUT]
        if len(v) < 30: return
        print("  %s: n%d 1回 %+.1f pt(前半 %+.1f / 後半 %+.1f) t%.1f" % (lab, len(v), sum(v) / len(v), sum(A) / len(A), sum(B) / len(B), st(v)[1]))
    print("(b) 07:00 の回 USDJPY LOW(ゴトー日以外)の絞り込み")
    show("全部", rows)
    for w, nm in ((1, "火"), (2, "水"), (3, "木"), (4, "金")): show("%s曜" % nm, [r for r in rows if r["wd"] == w])
    show("4 時間の上げが大きい日", [r for r in rows if r["big"]]); show("4 時間の上げが小さい日", [r for r in rows if not r["big"]])
    show("直前 1 時間も上げ", [r for r in rows if r["up1"]]); show("直前 1 時間は下げ", [r for r in rows if not r["up1"]])
    ms = statistics.median(r["sig"] for r in rows)
    show("値動きが大きい時期", [r for r in rows if r["sig"] > ms]); show("値動きが小さい時期", [r for r in rows if r["sig"] <= ms])
    print("(c) 07:00 で売り、08:00 に買い戻す(途中決済)")
    show("満期まで持つ(同じ日)", [r for r in rows if r["early"] is not None]); show("08:00 に途中決済", rows, "early")
part_bc(); part_a()

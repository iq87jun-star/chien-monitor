"""IG 07:00 の回の 3 候補(+ 05:00 の回)を合わせ、最大の落ち込みを 50 万円にそろえた 10 年の成績。
使い方: python3 -I ig_portfolio.py <duka フォルダ> <GBPUSD の月ごとの .bi5 のフォルダ>"""
import sys, os, lzma, struct, math, statistics, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, '/home/user/chien-monitor/research/ig_binary')
DUKA, GU = sys.argv[1], sys.argv[2]; sys.argv = [sys.argv[0], DUKA]
import ig_search2 as g, ig_strike_ev as e2
NY, UTC = g.NY, g.UTC; H1 = dt.timedelta(hours=1)
def gu_load():
    side = {"BID": {}, "ASK": {}}
    for f in sorted(os.listdir(GU)):
        y, m, s = f[:-4].split("_"); base = dt.datetime(int(y), int(m) + 1, 1, tzinfo=UTC)
        d = lzma.decompress(open(os.path.join(GU, f), "rb").read())
        for off in range(0, len(d), 24):
            sec, o, c, lo, hi, vol = struct.unpack(">IIIIIf", d[off:off + 24])
            if vol > 0: side[s][(base + dt.timedelta(seconds=sec)).strftime("%Y-%m-%d %H")] = o / 1e5
    return {k: (v + side["ASK"][k]) / 2 for k, v in side["BID"].items() if k in side["ASK"]}
M = {p: g.load(p) for p in ("USDJPY", "GBPJPY", "AUDJPY")}; M["GBPUSD"] = gu_load()
def run(p, hour, L, side, big, skip_gotobi, pip):
    m = M[p]; px = lambda t: m.get(t.astimezone(UTC).strftime("%Y-%m-%d %H"))
    out = {}; hist = []; mv = []; d = dt.date(2016, 1, 4)
    while d < dt.date(2026, 8, 28):
        if d.weekday() < 4:
            s = dt.datetime(d.year, d.month, d.day, hour, tzinfo=NY); a, b, q = px(s), px(s + 2 * H1), px(s - L * H1)
            if a and b and q:
                x = math.log(a / q)
                if len(hist) >= 60 and x != 0 and ((x > 0) == (side == "LOW")) and (not big or abs(x) > statistics.median(mv[-60:])) \
                   and not (skip_gotobi and e2.gotobi(d + dt.timedelta(days=1))):
                    v = g.pnl(a, b, statistics.pstdev(hist[-60:]), side, pip)
                    out[d] = v * (M["USDJPY"].get(s.astimezone(UTC).strftime("%Y-%m-%d %H"), 150) / 100 if p == "GBPUSD" else 1)  # ドル建ては円に直す
                mv.append(abs(x)); hist.append(math.log(b / a))
        d += dt.timedelta(days=1)
    return out
S = {"USDJPY 07:00 LOW": run("USDJPY", 17, 4, "LOW", False, True, 0.01),
     "GBPJPY 07:00 LOW": run("GBPJPY", 17, 1, "LOW", True, True, 0.01),
     "GBPUSD 07:00 HIGH": run("GBPUSD", 17, 1, "HIGH", True, False, 0.0001),
     "USDJPY 05:00 HIGH": run("USDJPY", 15, 4, "HIGH", False, False, 0.01),
     "GBPJPY 05:00 HIGH": run("GBPJPY", 15, 4, "HIGH", False, False, 0.01),
     "AUDJPY 05:00 HIGH": run("AUDJPY", 15, 4, "HIGH", False, False, 0.01)}
def stats(names, label):
    day = collections.defaultdict(float); n = 0
    for k in names:
        for d, v in S[k].items(): day[d] += v; n += 1
    ds = sorted(day); eq = pk = dd = 0.0
    for d in ds: eq += day[d]; pk = max(pk, eq); dd = min(dd, eq - pk)
    # 1 ポイント = 0.1 ロットで 100 円。落ち込み 50 万円になるロット(0.1 刻みで切り捨て)
    lot = math.floor(500000 / (-dd * 100)) / 10; y = lot * 1000
    mo = collections.defaultdict(float); yr = collections.defaultdict(float)
    for d in ds: mo[(d.year, d.month)] += day[d] * y; yr[d.year] += day[d] * y
    worst_day = min(day.values()) * y; mos = sorted(mo.values())
    print("== %s" % label)
    print("  各 %.1f ロット(1 回の満額 %d 万円)。10 年の取引 %d 回(%d 日)。合計 %+.0f 万円、月の平均 %+.1f 万円、最大の落ち込み %.0f 万円"
          % (lot, lot * 10, n, len(ds), eq * y / 1e4, eq * y / 1e4 / len(mo), dd * y / 1e4))
    print("  赤字の月 %d/%d、最悪の月 %.0f 万円、月の中央値 %+.1f 万円、最悪の 1 日 %.0f 万円、1 日に必要な証拠金の目安 %.0f 万円"
          % (sum(v < 0 for v in mos), len(mos), mos[0] / 1e4, statistics.median(mos) / 1e4, worst_day / 1e4, lot * 10 * 0.6 * len(names)))
    print("  年別(万円):", " ".join("%d:%+.0f" % (k, v / 1e4) for k, v in sorted(yr.items())))
for k, v in S.items(): print("%s: n%d 1回 %+.1f pt" % (k, len(v), sum(v.values()) / len(v)))
stats(list(S)[:3], "07:00 の回の 3 候補")
stats(list(S), "07:00 の回の 3 候補 + 05:00 の回の 3 通貨")
stats(list(S)[:1], "参考: USDJPY 07:00 だけ")

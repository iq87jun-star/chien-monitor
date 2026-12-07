"""D1: 仲値の売り(ゴトー日 09:55 → 10:05 JST)を通常の FX で — 10 年・費用込み(事前登録 = D1_nakane_spot.md §0)。
使い方: python3 -I nakane_spot_10y.py [duka_ticks を展開した duka/ フォルダ(任意)]
出力: 標準出力の表と results/nakane_spot_10y.csv(通貨別・シナリオ別)・results/nakane_spot_daily.csv(日別の損益)。"""
import sys, os, json, math, statistics, collections, csv, glob, lzma, struct, bisect

HERE = os.path.dirname(os.path.abspath(__file__))
ROWS = json.load(open(os.path.join(HERE, "data", "nakane_margin_10y.json")))
PAIRS = ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")
COST = {"基本": dict(USDJPY=0.4, EURJPY=0.6, GBPJPY=1.1, CHFJPY=1.8, CADJPY=1.6)}
COST["厳しめ"] = {k: 2 * v for k, v in COST["基本"].items()}
COST["費用なし"] = {k: 0.0 for k in PAIRS}
HALF = "2021-12"; LAST12 = ("2025-12", "2026-12"); YEARS = [str(y) for y in range(2017, 2027)]
YEN_PER_PIP = 1000  # 10 万通貨

trades = collections.defaultdict(list)  # pair -> [(date, gross_pip, rose_before)]
for leg, d, _w, _st, _po, rose, m in ROWS:
    if m is None: continue
    trades[leg.split("_")[0]].append((d, m, rose))
for p in trades: trades[p].sort()

def stats(xs):
    n = len(xs)
    if n < 2: return dict(n=n, mean=float("nan"), t=float("nan"), sd=float("nan"))
    mu = statistics.mean(xs); sd = statistics.stdev(xs)
    return dict(n=n, mean=mu, sd=sd, t=mu / (sd / math.sqrt(n)))

def judge(series):
    """series: [(date, net_pip)]. 合格条件 (a)〜(d) を返す。"""
    allx = [x for _, x in series]; a = [x for d, x in series if d < HALF]; b = [x for d, x in series if d >= HALF]
    yr = collections.defaultdict(float)
    for d, x in series: yr[d[:4]] += x
    pos_years = sum(1 for y in YEARS if yr.get(y, 0) > 0)
    last = sum(x for d, x in series if LAST12[0] <= d < LAST12[1])
    s, sa, sb = stats(allx), stats(a), stats(b)
    ok = dict(a=s["mean"] > 0 and sa["mean"] > 0 and sb["mean"] > 0, b=pos_years >= 7, c=s["t"] >= 2.5, d=last >= 0)
    return s, sa, sb, yr, pos_years, last, ok

out = []
print("== 通貨別(1 回あたりの pip。10 万通貨なら × 1,000 円)==")
for sc in ("費用なし", "基本", "厳しめ"):
    print(f"\n-- 費用: {sc} --")
    for p in PAIRS:
        c = COST[sc][p]; ser = [(d, m - c) for d, m, _ in trades[p]]
        s, sa, sb, yr, py, last, ok = judge(ser)
        worst = min(x for _, x in ser); wr = 100 * sum(x > 0 for _, x in ser) / len(ser)
        verdict = "合格" if all(ok.values()) else "不合格(" + ",".join(k for k, v in ok.items() if not v) + ")"
        print(f"{p} 費用 {c:.1f} | n {s['n']} 平均 {s['mean']:+.2f}(前半 {sa['mean']:+.2f} / 後半 {sb['mean']:+.2f})t {s['t']:.1f} 勝率 {wr:.1f}% 最悪 {worst:+.1f} | プラスの年 {py}/10 直近 12 か月 {last:+.1f} | {verdict}")
        print("    年別合計: " + " ".join(f"{y[2:]}:{yr.get(y,0):+.0f}" for y in YEARS))
        out.append(dict(scenario=sc, pair=p, cost=c, n=s["n"], mean=round(s["mean"], 3), mean_h1=round(sa["mean"], 3), mean_h2=round(sb["mean"], 3), t=round(s["t"], 2), sd=round(s["sd"], 2), win_rate=round(wr, 1), worst=round(worst, 2), pos_years=py, last12=round(last, 1), **{"ok_" + k: v for k, v in ok.items()}, verdict=verdict))

def portfolio(pairs, sc):
    day = collections.defaultdict(float)
    for p in pairs:
        for d, m, _ in trades[p]: day[d] += m - COST[sc][p]
    return sorted(day.items())

def dd_stats(ser):
    eq = peak = 0.0; mdd = 0.0
    for _, x in ser:
        eq += x; peak = max(peak, eq); mdd = min(mdd, eq - peak)
    return eq, mdd

print("\n== 組み合わせ(日単位にまとめる)==")
PASSED = tuple(r["pair"] for r in out if r["scenario"] == "基本" and r["verdict"] == "合格")
for name, pairs in (("合格した通貨 " + "・".join(PASSED), PASSED), ("参考: 5 通貨", PAIRS)):
    for sc in ("基本", "厳しめ"):
        ser = portfolio(pairs, sc); s, sa, sb, yr, py, last, ok = judge(ser); tot, mdd = dd_stats(ser)
        if sc == "厳しめ": ok = dict(e=s["mean"] > 0)
        print(f"{name} {sc}: 日数 {s['n']} 1 日平均 {s['mean']:+.2f} pip(前半 {sa['mean']:+.2f} / 後半 {sb['mean']:+.2f})t {s['t']:.1f} 最悪の日 {min(x for _,x in ser):+.1f} 最大の落ち込み {mdd:+.0f} pip 10 年合計 {tot:+.0f} pip | プラスの年 {py}/10 直近 12 か月 {last:+.1f} | {ok}")
        print("    年別合計: " + " ".join(f"{y[2:]}:{yr.get(y,0):+.0f}" for y in YEARS))
        out.append(dict(scenario=sc, pair=name, n=s["n"], mean=round(s["mean"], 3), mean_h1=round(sa["mean"], 3), mean_h2=round(sb["mean"], 3), t=round(s["t"], 2), sd=round(s["sd"], 2), worst=round(min(x for _, x in ser), 2), pos_years=py, last12=round(last, 1), max_dd=round(mdd, 1), total=round(tot, 1), verdict=str(ok)))

print("\n== 参考: 直前の上げ(09:30→09:55)の有無別(基本の費用・合否には使わない)==")
for p in PAIRS:
    c = COST["基本"][p]
    for flag in (True, False):
        xs = [m - c for _, m, r in trades[p] if r is flag]
        s = stats(xs); print(f"{p} 直前の上げ {'あり' if flag else 'なし'}: n {s['n']} 平均 {s['mean']:+.2f} t {s['t']:.1f}")

os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
with open(os.path.join(HERE, "results", "nakane_spot_10y.csv"), "w", newline="", encoding="utf-8") as f:
    keys = sorted({k for r in out for k in r}, key=lambda k: list(out[0]).index(k) if k in out[0] else 99)
    w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(out)
with open(os.path.join(HERE, "results", "nakane_spot_daily.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["date"] + list(PAIRS) + ["gross_sum_pip"])
    days = sorted({d for p in PAIRS for d, _, _ in trades[p]}); idx = {p: {d: m for d, m, _ in trades[p]} for p in PAIRS}
    for d in days: w.writerow([d] + [("%.2f" % idx[p][d]) if d in idx[p] else "" for p in PAIRS] + ["%.2f" % sum(idx[p].get(d, 0) for p in PAIRS)])

# --- 建てる遅れの目減り(ティック。任意)---
if len(sys.argv) > 1:
    TD = sys.argv[1]
    def load(fn):
        b = open(fn, "rb").read()
        try: b = lzma.decompress(b)
        except Exception: return None
        ts, mid, sp = [], [], []
        for i in range(0, len(b), 20):
            ms, a, bd, _, _ = struct.unpack(">IIIff", b[i:i + 20]); ts.append(ms); mid.append((a + bd) / 2000); sp.append((a - bd) / 10)
        return ts, mid, sp
    def at(tk, ms):
        i = bisect.bisect_right(tk[0], ms) - 1
        return None if i < 0 or ms - tk[0][i] > 60000 else (tk[1][i], tk[2][i])
    print("\n== 建てる遅れの目減り(ティック・定刻 09:55:00 に売った場合との差。pip・平均)==")
    for p in PAIRS:
        res = collections.defaultdict(list); sps = []
        for f0 in sorted(glob.glob(f"{TD}/{p}_*_0.bi5")):
            f1 = f0[:-5] + "1.bi5"
            if not os.path.exists(f1): continue
            a, b = load(f0), load(f1)
            if not a or not b or not a[0] or not b[0]: continue
            j = at(b, 5 * 60000)
            e0 = at(a, 55 * 60000)
            if not j or not e0: continue
            sps.append(e0[1])
            for off in (2, 5, 10, 30):
                e = at(a, 55 * 60000 + off * 1000)
                if e: res[off].append(((e[0] - j[0]) - (e0[0] - j[0])) * 100)
        line = " ".join(f"+{o}秒 {statistics.mean(v):+.2f}(n {len(v)})" for o, v in sorted(res.items()) if v)
        print(f"{p}: {line} | 09:55 の Dukascopy スプレッド中央値 {statistics.median(sps):.2f} pip" if sps else f"{p}: データなし")

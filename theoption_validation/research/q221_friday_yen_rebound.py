"""Q221(検算 a): 夜の円の戻り(直前 4 時間に下げた → HIGH、判定 21:00 UTC の直前の足)を金曜(UTC)に当てる。登録の文面だけから作った計算。
使い方: python3 -I -B q221_a.py <FXCM(2016〜)> <FXCM(2012〜2016)> <自分のキャッシュ json> <q125 形式のキャッシュ json(無ければ作る)> <research の場所> <to_live.py の場所> <gspc_daily.json>
金額は出さない(比だけ)。全体に入れる計算は research の q185 → q126 → q125 の前半をそのまま実行して土台にする(リポジトリは読むだけ)。
"""
import sys, os, gzip, glob, json, math, datetime as dt, collections, statistics
from decimal import Decimal, ROUND_HALF_UP
sys.dont_write_bytecode = True
F1, F0, CACHE, QCACHE, RES, OPS, GSPC = sys.argv[1:8]
BE_T, PASS_T = 0.5128, 0.5428                      # 文面の数字
BE_X, PASS_X = 1 / 1.95, 1 / 1.95 + 0.03           # 1.95 倍からの正確な値(別の読み方)
JP = ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY")
P8 = ("USDJPY", "EURJPY", "GBPJPY", "AUDUSD", "EURUSD", "GBPUSD", "USDCHF", "USDCAD")
MINE = {"11:00", "13:00", "15:00", "16:00", "17:00", "20:00", "20:55", "20:56", "20:57", "20:58", "20:59", "21:00"}
WANT = {"%02d:%02d" % (hh, mm) for hh in range(24) for mm in (0, 1, 2)} | {"00:%02d" % m for m in (30, 31, 32, 55, 56, 57)} | {"01:%02d" % m for m in (5, 6, 7)} | {"20:%02d" % m for m in (55, 56, 57, 58, 59)}
SLOTS = ((15, 11, "00:00"), (17, 13, "02:00"), (20, 16, "05:00"))
START, END = dt.date(2012, 1, 1), dt.date(2026, 12, 27)
WD = "月火水木金土日"
P = print

# ---------- 足の読み込み ----------
def build():
    X = {p: {} for p in JP}; Q = {p: {} for p in P8}; info = {"bad": [], "conflict": {p: 0 for p in JP}, "dup": {p: 0 for p in JP}, "files": {}}
    need_q = not os.path.exists(QCACHE)
    for p in sorted(set(JP) | (set(P8) if need_q else set())):
        fs = sorted(glob.glob(f"{F1}/{p}_*.csv.gz")) + sorted(glob.glob(f"{F0}/{p}_*.csv.gz")); info["files"][p] = len(fs)
        for fn in fs:
            n = 0
            try:
                with gzip.open(fn, "rt") as f:
                    for line in f:
                        n += 1
                        hm = line[11:16]
                        if hm not in WANT and hm not in MINE: continue
                        r = line.rstrip("\n").split(",")
                        if len(r) < 9 or r[0][2] != "/": continue
                        if need_q and p in Q and hm in WANT: Q[p][r[0][:16]] = (float(r[1]) + float(r[5])) / 2
                        if p in X and hm in MINE:
                            k = "%s-%s-%s %s" % (r[0][6:10], r[0][0:2], r[0][3:5], hm); v = [r[1], r[4], r[5], r[8]]
                            float(r[1]); float(r[4]); float(r[5]); float(r[8])
                            if k in X[p]:
                                info["dup"][p] += 1
                                if X[p][k] != v: info["conflict"][p] += 1
                                continue                      # 先に読んだ方(2016〜 の置き場)を使う
                            X[p][k] = v
                if n <= 1: info["bad"].append(os.path.basename(fn) + "(空)")
            except Exception as e:
                info["bad"].append("%s(%s、%d 行まで)" % (os.path.basename(fn), type(e).__name__, n))
    json.dump({"X": X, "info": info}, open(CACHE, "w"))
    if need_q: json.dump(Q, open(QCACHE, "w"))
if not os.path.exists(CACHE): build()
_c = json.load(open(CACHE)); X, INFO = _c["X"], _c["info"]
D = lambda s: Decimal(s)
r3 = lambda s: int((Decimal(s) * 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP))
def bar(p, d, hm): return X[p].get("%s %s" % (d, hm))

# ---------- 暦 ----------
def nth(y, m, wd, n): a = dt.date(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (n - 1))
def us_hol(d):   # q216 の us_hol と同じ
    y = d.year; s = {nth(y, 1, 0, 3), nth(y, 2, 0, 3), nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)}; m = dt.date(y, 5, 31); s.add(m - dt.timedelta(days=m.weekday()))
    for mm, dd in ((1, 1), (7, 4), (11, 11), (12, 25)) + (((6, 19),) if y >= 2021 else ()):
        x = dt.date(y, mm, dd); s.add(x + dt.timedelta(days=1) if x.weekday() == 6 else x)
    return d in s
def easter(y):
    a = y % 19; b, c = divmod(y, 100); d_, e = divmod(b, 4); f = (b + 8) // 25; g = (b - f + 1) // 3; h = (19 * a + b - d_ - g + 15) % 30; i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7; m = (a + 11 * h + 22 * l) // 451; mo, da = divmod(h + l - 7 * m + 114, 31); return dt.date(y, mo, da + 1)
def excl_kind(d):
    if us_hol(d): return "A"
    if d == easter(d.year) - dt.timedelta(days=2): return "B"
    if d == nth(d.year, 11, 3, 4) + dt.timedelta(days=1): return "C"
    if (d.month, d.day) in ((7, 3), (12, 24), (12, 31)): return "D"
    return None
def summer(d): return nth(d.year, 3, 6, 2) <= d < nth(d.year, 11, 6, 1)
REG45 = """2012-04-06 2012-11-23 2013-03-29 2013-11-29 2014-04-18 2014-07-04 2014-11-28 2015-04-03 2015-07-03 2015-11-27 2015-12-25 2016-01-01 2016-03-25 2016-11-11 2016-11-25 2017-04-14 2017-11-24 2018-03-30 2018-11-23 2019-04-19 2019-11-29 2020-04-10 2020-07-03 2020-11-27 2020-12-25 2021-01-01 2021-04-02 2021-11-26 2021-12-24 2021-12-31 2022-04-15 2022-11-11 2022-11-25 2023-04-07 2023-11-24 2024-03-29 2024-11-29 2025-04-18 2025-07-04 2025-11-28 2026-04-03 2026-06-19 2026-07-03 2026-11-27 2026-12-25""".split()
REG45 = {dt.date.fromisoformat(s) for s in REG45}
alld = [START + dt.timedelta(days=i) for i in range((END - START).days + 1)]
FRI_ALL = [d for d in alld if d.weekday() == 4]; MT_ALL = [d for d in alld if d.weekday() < 4]
rule_fri = {d: excl_kind(d) for d in FRI_ALL if excl_kind(d)}
P("=" * 100); P("Q221 検算 a  金曜(UTC)の夜の円 HIGH。期間 %s〜%s。分岐 51.28%%、合格線 54.28%%" % (START, END)); P("=" * 100)
P("\n【1. 暦】")
P("金曜 全部 %d 日。決まり(A〜D)で除く金曜 %d 日(%s)、登録の一覧 45 日。決まりと一覧の食い違い: 決まりだけ %s / 一覧だけ %s" % (
    len(FRI_ALL), len(rule_fri), " ".join("%s %d" % (k, sum(v == k for v in rule_fri.values())) for k in "ABCD"),
    sorted(str(d) for d in set(rule_fri) - REG45) or "なし", sorted(str(d) for d in REG45 - set(rule_fri)) or "なし"))
P("  除く金曜の一覧(種類): " + " ".join("%s%s" % (d, rule_fri.get(d, "?")) for d in sorted(REG45)))
FRI = [d for d in FRI_ALL if d not in REG45]           # 食い違えば一覧に従う
mt_ex = {d: excl_kind(d) for d in MT_ALL if excl_kind(d)}; MT = [d for d in MT_ALL if d not in mt_ex]
P("除いた後の金曜 %d 日(夏 %d・冬 %d)[登録 737 = 489 + 248]" % (len(FRI), sum(summer(d) for d in FRI), sum(not summer(d) for d in FRI)))
P("月〜木 全部 %d 日 [登録 3,128]、除く %d 日(%s)[登録 166 = A 138・D 28]、残り %d 日 [登録 2,962]" % (len(MT_ALL), len(mt_ex), " ".join("%s %d" % (k, sum(v == k for v in mt_ex.values())) for k in "ABCD"), len(MT)))
P("  除く月〜木の一覧: " + " ".join("%s%s" % (d, k) for d, k in sorted(mt_ex.items())))

# ---------- 判定の足 ----------
def settle(p, d):
    for m in (59, 58, 57, 56, 55):
        b = bar(p, d, "20:%02d" % m)
        if b: return m, b
    return None, None
P("\n【2. 足の有無(P7)】")
P("読んだファイル数: " + " ".join("%s %d" % (p, INFO["files"][p]) for p in JP) + " / 空・壊れ: %d 個 %s" % (len(INFO["bad"]), " ".join(INFO["bad"][:40])))
P("2 つの置き場に同じ時刻がある足(2016 年の重なり): " + " ".join("%s %d 本(値が違う %d 本)" % (p, INFO["dup"][p], INFO["conflict"][p]) for p in JP) + " → 2016〜 の置き場の値を使う")
USE = {}
for p in JP:
    uf = [d for d in FRI if settle(p, d)[0]]; um = [d for d in MT if settle(p, d)[0]]; USE[p] = (set(uf), set(um))
    mis = [d for d in FRI if d not in USE[p][0]]
    P("%s: 使える金曜 %d / %d 日(夏 %d・冬 %d、2012〜2019 %d・2020〜2026 %d)。使える月〜木 %d / %d 日" % (p, len(uf), len(FRI), sum(summer(d) for d in uf), sum(not summer(d) for d in uf), sum(d.year <= 2019 for d in uf), sum(d.year >= 2020 for d in uf), len(um), len(MT)))
    P("   判定の足が無い金曜 %d 日: %s" % (len(mis), " ".join(str(d) for d in mis)))
    for nm, ds in (("夏の金曜", [d for d in uf if summer(d)]), ("冬の金曜", [d for d in uf if not summer(d)]), ("夏の月〜木", [d for d in um if summer(d)]), ("冬の月〜木", [d for d in um if not summer(d)])):
        c = collections.Counter(settle(p, d)[0] for d in ds); P("   %s %d 日の判定の足: %s" % (nm, len(ds), " ".join("20:%d = %d" % (m, c[m]) for m in (59, 58, 57, 56, 55))))
    if p == "USDJPY":
        P("   [登録: 使える金曜 715(夏 472・冬 243、395・320)、夏 289/142/37/4、冬は全部 20:59、月〜木 2,874、夏の月〜木 1,899 のうち 1,855 が 20:59]")
        mm = [d for d in MT if d not in USE[p][1]]; c = collections.Counter(str(d)[:7] for d in mm)
        P("   判定の足が無い月〜木 %d 日(月ごと): %s" % (len(mm), " ".join("%s:%d" % kv for kv in sorted(c.items()))))
        P("   夏の金曜で 21:00 の足がある日 %d / %d、冬の金曜で 21:00 の足がある日 %d / %d" % (sum(1 for d in uf if summer(d) and bar(p, d, "21:00")), sum(summer(d) for d in uf), sum(1 for d in uf if not summer(d) and bar(p, d, "21:00")), sum(not summer(d) for d in uf)))

# ---------- 取引 ----------
# 1 行 = (通貨, 日, 時刻, 門の内か, {数え方: 勝ち})
def trades(p, days, usable):
    out = []; miss = []
    for d in days:
        if d not in usable: continue
        m, s = settle(p, d); a55 = bar(p, d, "20:55"); a21 = bar(p, d, "21:00")
        for h, h0, nm in SLOTS:
            e, q = bar(p, d, "%02d:00" % h), bar(p, d, "%02d:00" % h0)
            if not e or not q: miss.append((d, nm, "建てる足" if not e else "4 時間前の足")); continue
            se, sq = r3(e[0]) + r3(e[2]), r3(q[0]) + r3(q[2])
            bo, ao, bc, ac = D(e[0]), D(e[2]), D(s[1]), D(s[3])
            w = {"strict": bc > ao, "mid": bc + ac > bo + ao, "bid": bc > bo, "ask": ac > ao,
                 "strict_r3": r3(s[1]) > r3(e[2]),
                 "s2055": (D(a55[0]) > ao) if a55 else None, "s2100": (D(a21[0]) > ao) if a21 else None,
                 "tie": bc == ao}
            out.append((p, d, nm, se < sq, w, se == sq))
    return out, miss
TR = {}; MISS = {}
for p in JP:
    a, m1 = trades(p, FRI, USE[p][0]); b, m2 = trades(p, MT, USE[p][1]); TR[p] = a + b; MISS[p] = (m1, m2)
noslot = [d for d in sorted(USE["USDJPY"][0]) if not any(bar("USDJPY", d, "%02d:00" % h) and bar("USDJPY", d, "%02d:00" % h0) for h, h0, _ in SLOTS)]
P("\n判定の足はあるが 3 時刻とも建てられない金曜(USDJPY): %s → これを「使えない」に数えると使える金曜は %d 日(登録の 715 と同じ読み方か)" % (" ".join("%s(判定の足 20:%d)" % (d, settle("USDJPY", d)[0]) for d in noslot) or "なし", len(USE["USDJPY"][0]) - len(noslot)))
P("\n建てる足か 4 時間前の足が無くて落とした時刻(USDJPY の金曜)%d 件: %s" % (len(MISS["USDJPY"][0]), " ".join("%s_%s(%s)" % x for x in MISS["USDJPY"][0])))
P("  同(USDJPY の月〜木)%d 件: %s" % (len(MISS["USDJPY"][1]), " ".join("%s_%s" % x[:2] for x in MISS["USDJPY"][1])))
for p in JP[1:]: P("  %s: 金曜 %d 件 / 月〜木 %d 件" % (p, len(MISS[p][0]), len(MISS[p][1])))

def dayvals(rows, key="strict"):
    g = collections.defaultdict(list)
    for r in rows:
        if r[4][key] is not None: g[r[1]].append(r[4][key])
    return {d: sum(v) / len(v) for d, v in g.items()}
def st(vals, be=BE_T):
    v = list(vals.values()) if isinstance(vals, dict) else list(vals); n = len(v)
    if n < 2: return (sum(v) / n if n else float("nan")), float("nan"), n, float("nan")
    m = sum(v) / n; sd = statistics.stdev(v); return m, ((m - be) / (sd / math.sqrt(n)) if sd else float("nan")), n, sd
def cnt(rows, key="strict"):
    v = [r[4][key] for r in rows if r[4][key] is not None]; return (sum(v) / len(v) if v else float("nan")), len(v)
def line(lab, rows, key="strict"):
    dv = dayvals(rows, key); m, z, n, sd = st(dv); c, k = cnt(rows, key); ds = sorted(dv)
    return "%-34s 日単位 %6.2f%%(%4d 日)z %+5.2f | 本数 %6.2f%%(%4d 本)| %s〜%s" % (lab, 100 * m, n, z, 100 * c, k, ds[0] if ds else "-", ds[-1] if ds else "-")
sel = lambda p, wd=None, gate=True, f=None: [r for r in TR[p] if (wd is None or r[1].weekday() in wd) and r[3] == gate and (f is None or f(r))]
FR, MTW = (4,), (0, 1, 2, 3)
U = sel("USDJPY", FR)                  # 主: USDJPY・金曜・門の内
dvU = dayvals(U)

P("\n【3. 前提 (0-2) 数える金曜(USDJPY)】")
nA = len(dvU); n1 = sum(d.year <= 2019 for d in dvU); n2 = sum(d.year >= 2020 for d in dvU); nS = sum(summer(d) for d in dvU); nW = nA - nS
ok02 = nA >= 250 and n1 >= 100 and n2 >= 100 and nS >= 60 and nW >= 60
P("全体 %d 日(250 以上)、2012〜2019 %d 日・2020〜2026 %d 日(各 100 以上)、夏 %d 日・冬 %d 日(各 60 以上)→ %s。本数 %d 本(00:00 %d・02:00 %d・05:00 %d)" % (nA, n1, n2, nS, nW, "満たす" if ok02 else "満たさない", len(U), *[sum(r[2] == s[2] for r in U) for s in SLOTS]))
P("門で和が同じだった時刻(門の外に入れた): 金曜 %d 件、月〜木 %d 件" % (sum(r[5] for r in TR["USDJPY"] if r[1].weekday() == 4), sum(r[5] for r in TR["USDJPY"] if r[1].weekday() < 4)))
P("(0-1) 商品の門: 門待ち(いちばん早い読み取りは 2027-01-08 の夜。以下の合否は全部「仮」)")

P("\n【4. 主の数字(USDJPY・金曜・門の内)】")
for key, nm in (("strict", "厳しい側(売値で建て・買値で判定)"), ("mid", "中値どうし"), ("bid", "買値どうし"), ("ask", "売値どうし")):
    P(line("全体 " + nm, U, key))
h1 = [r for r in U if r[1].year <= 2019]; h2 = [r for r in U if r[1].year >= 2020]; su = [r for r in U if summer(r[1])]; wi = [r for r in U if not summer(r[1])]
P(line("2012〜2019 厳しい側", h1)); P(line("2020〜2026 厳しい側", h2)); P(line("夏 厳しい側", su)); P(line("冬 厳しい側", wi))
P("厳しい側で 判定の買値 = 建ての売値(同値 = 負け)の本数: %d 本。0.001 に丸めてから比べた場合と勝ち負けが違う本数: %d 本" % (sum(r[4]["tie"] for r in U), sum(r[4]["strict"] != r[4]["strict_r3"] for r in U)))

def flip2(vals, line_, met):
    """数える日の値を 2 日ぶん入れ替えると合否が変わるか"""
    v = sorted(vals); n = len(v)
    if met:
        ones = [i for i, x in enumerate(v) if x == 1][:2]
        for i in ones: v[i] = 0
    else:
        zs = [i for i, x in enumerate(v) if x == 0][:2]
        for i in zs: v[i] = 1
    return (sum(v) / n >= line_) != met
P("\n--- (a) 全体・2012〜2019・2020〜2026 の 3 つとも 54.28% 以上")
resA = []
for nm, rows in (("全体", U), ("2012〜2019", h1), ("2020〜2026", h2)):
    dv = dayvals(rows); m, z, n, sd = st(dv); met = m >= PASS_T; resA.append((nm, m, n, met))
    P("  %s: %.2f%%(%d 日)→ %s(線との差 %+.2fpt、あと %.1f 日ぶん。2 日入れ替えで合否が変わる: %s。線を 1/1.95+0.03 = %.4f%% と読んでも: %s)" % (nm, 100 * m, n, "満たす" if met else "満たさない", 100 * (m - PASS_T), (m - PASS_T) * n, "はい" if flip2(dv.values(), PASS_T, met) else "いいえ", 100 * PASS_X, "満たす" if m >= PASS_X else "満たさない"))
metA = all(x[3] for x in resA); P("  (a) → %s" % ("満たす" if metA else "満たさない"))
P("--- (b) 全体の日単位の z が 2.5 以上")
mU, zU, nU, sdU = st(dvU); zX = st(dvU, BE_X)[1]
P("  勝率 %.2f%%、値の標準偏差 %.4f、%d 日、z = %+.3f(分岐 0.5128)/ %+.3f(分岐 1/1.95)→ %s%s" % (100 * mU, sdU, nU, zU, zX, "満たす" if zU >= 2.5 else "満たさない", "(線から 0.1 以内 = ぎりぎり)" if abs(zU - 2.5) <= 0.1 else ""))
P("--- (c) 買値どうし・売値どうしが、夏・冬のそれぞれで 51.28% 以上(4 つとも)")
resC = []
for nm, rows in (("夏", su), ("冬", wi)):
    for key, kn in (("bid", "買値どうし"), ("ask", "売値どうし")):
        dv = dayvals(rows, key); m, z, n, sd = st(dv); met = m >= BE_T; resC.append((nm + kn, m, n, met))
        P("  %s %s: %.2f%%(%d 日)→ %s(差 %+.2fpt。2 日入れ替えで変わる: %s。分岐 1/1.95 でも: %s)%s" % (nm, kn, 100 * m, n, "満たす" if met else "満たさない", 100 * (m - BE_T), "はい" if flip2(dv.values(), BE_T, met) else "いいえ", "満たす" if m >= BE_X else "満たさない", " ※ 夏の売値どうしは裏づけに数えない(P20)" if nm == "夏" and key == "ask" else ""))
metC = all(x[3] for x in resC); P("  (c) → %s" % ("満たす" if metC else "満たさない"))

# ---------- (d) 年ごとの差 ----------
def yearly(p, target, others, key="strict", gate=True):
    a = dayvals(sel(p, target, gate), key); b = dayvals(sel(p, others, gate), key); out = []
    for y in range(2012, 2027):
        va = [v for d, v in a.items() if d.year == y]; vb = [v for d, v in b.items() if d.year == y]
        if len(va) >= 8 and vb: out.append((y, sum(va) / len(va), len(va), sum(vb) / len(vb), len(vb)))
    return out
def dstat(out):
    dd = [x[1] - x[3] for x in out]; K = len(dd); m = sum(dd) / K; sd = statistics.stdev(dd); return m, sd, K, -2 * sd / math.sqrt(K)
P("--- (d) 年ごとの差 d_y = 金曜 − 同じ年の月〜木(金曜の数える日が 8 日以上の年)")
yo = yearly("USDJPY", FR, MTW); md, sdd, K, lim = dstat(yo); metD = md >= lim
for y, a, na, b, nb in yo: P("  %d: 金曜 %5.1f%%(%2d 日) 月〜木 %5.1f%%(%3d 日) d = %+6.1fpt" % (y, 100 * a, na, 100 * b, nb, 100 * (a - b)))
skipped = [y for y in range(2012, 2027) if y not in [x[0] for x in yo]]
P("  K = %d 年(8 日未満で外れた年: %s)。d の平均 %+.2fpt、標準偏差 %.2fpt、平均の幅(±2 × 標準偏差 ÷ √K)±%.2fpt、線 = %+.2fpt → %s" % (K, skipped or "なし", 100 * md, 100 * sdd, -100 * lim, 100 * lim, "満たす" if metD else "満たさない"))
# 2 日入れ替え: 金曜の値を 2 日ぶん(同じ年・別の年のどの組でも)動かして合否が変わるか
fa = dayvals(U); byy = collections.defaultdict(list)
for d, v in fa.items(): byy[d.year].append(v)
mt_y = {x[0]: x[3] for x in yo}; ys = [x[0] for x in yo]; chg = False; worst = md - lim
tv = 1 if metD else 0
for i, y1 in enumerate(ys):
    for y2 in ys[i:]:
        t = {y: list(byy[y]) for y in ys}; okf = True
        for y in (y1, y2):
            if tv in t[y]: t[y][t[y].index(tv)] = 1 - tv
            else: okf = False
        if not okf: continue
        dd = [sum(t[y]) / len(t[y]) - mt_y[y] for y in ys]; m_ = sum(dd) / K; l_ = -2 * statistics.stdev(dd) / math.sqrt(K)
        if (m_ >= l_) != metD: chg = True
        worst = min(worst, m_ - l_) if metD else max(worst, m_ - l_)
P("  金曜の値を 2 日ぶん入れ替えると (d) の合否が変わるか: %s(今の 平均 − 線 = %+.2fpt、入れ替え後のいちばん不利な値 %+.2fpt)" % ("はい = ぎりぎり" if chg else "いいえ", 100 * (md - lim), 100 * worst))
P("  物差し(その曜日 − 残りの 3 曜日、金曜は入れない。その曜日の数える日が 8 日以上の年):")
for w in range(4):
    o = yearly("USDJPY", (w,), tuple(x for x in range(4) if x != w)); m_, s_, k_, l_ = dstat(o)
    P("    %s曜: 差の平均 %+.2fpt、標準偏差 %.2fpt、K %d、±%.2fpt、線 %+.2fpt → 同じ条件なら %s" % (WD[w], 100 * m_, 100 * s_, k_, -100 * l_, 100 * l_, "満たす" if m_ >= l_ else "満たさない"))
mtrows = sel("USDJPY", MTW)
P("  (1) 比べる相手 = 月〜木の同じ形(USDJPY・厳しい側):"); P("    " + line("月〜木 まとめ", mtrows))
for w in range(4): P("    " + line(WD[w] + "曜", sel("USDJPY", (w,))))
P("    " + line("金曜", U))
for key, nm in (("mid", "中値どうし"), ("bid", "買値どうし"), ("ask", "売値どうし")): P("    " + line("月〜木 " + nm, mtrows, key))
P("    " + line("月〜木 夏", [r for r in mtrows if summer(r[1])])); P("    " + line("月〜木 冬", [r for r in mtrows if not summer(r[1])]))
P("    " + line("月〜木 2012〜2019", [r for r in mtrows if r[1].year <= 2019])); P("    " + line("月〜木 2020〜2026", [r for r in mtrows if r[1].year >= 2020]))

# ---------- (e) 全体に入れる計算 ----------
P("\n--- (e) 全体に入れた計算(q185 の「v1.61 = 6 本とも」に金曜の USDJPY を足す。比だけを出す)")
metE = None; E = []
try:
    import io, contextlib, numpy as np
    src = open(os.path.join(RES, "q185_v161_leg_by_leg.py"), encoding="utf-8").read()
    g = {"__file__": os.path.join(RES, "q185_v161_leg_by_leg.py"), "__name__": "q185_part"}
    old = sys.argv; sys.argv = ["q185", F1, F0, QCACHE, GSPC, GSPC, OPS]; buf = io.StringIO()
    with contextlib.redirect_stdout(buf): exec(src[:src.index('print("== 群ごと')], g)
    wr_src = src[src.index("def with_rule"):src.index("def rep(")]; exec(wr_src, g)
    sys.argv = old
    C, G, BASE, SC = g["C"], g["G"], g["BASE"], g["SC"]; SIX = ["EU00", "EU02", "EU05", "GB00", "GB02", "GB05"]
    UNIT = 33400.0                                           # 月〜木の USDJPY 1 本(強弱なし ×1.0)と同じ重み。倍率 1.95
    lo_, hi_ = dt.date(2012, 1, 2), dt.date(2026, 8, 28); FRI_PL = collections.defaultdict(float); nf = nw = 0
    for r in U:
        if lo_ <= r[1] <= hi_: FRI_PL[str(r[1])] += UNIT * 0.95 if r[4]["strict"] else -UNIT; nf += 1; nw += r[4]["strict"]
    inper = sum(1 for d in USE["USDJPY"][0] if lo_ <= d <= hi_)
    P("  期間 %s〜%s に入る使える金曜 %d 日 [登録 700]、数える金曜 %d 日、%d 本(勝ち %d 本 = %.2f%%)" % (lo_, hi_, inper, len(FRI_PL), nf, nw, 100 * nw / nf))
    def run(days, with_fri):
        cols = list(G) + (["金曜"] if with_fri else [])
        M = np.array([[SC * (FRI_PL.get(k, 0.0) if c == "金曜" else C[c].get(k, 0.0)) for c in cols] for k in days])
        w = np.array([1.0 if (c in BASE or c == "金曜" or c.replace("候補 ", "") in SIX) else 0.0 for c in cols])
        yr = np.array([int(k[:4]) for k in days]); H1 = yr < 2020; H2 = ~H1; da = np.array(days)
        Y = lambda m: (dt.date.fromisoformat(da[m][-1]) - dt.date.fromisoformat(da[m][0])).days / 365.25
        res = {}
        for rule in (True, False):
            g["M"] = M; x = g["with_rule"](w) if rule else M @ w
            for nm, m in (("前半", H1), ("後半", H2)):
                c = np.cumsum(x[m]); dd = float((np.maximum.accumulate(np.maximum(c, 0)) - c).max()); res[(rule, nm)] = (float(x[m].sum()) / Y(m)) / dd
        return res
    d0 = sorted(set(k for c in G for k in C[c])); d1 = sorted(set(d0) | set(FRI_PL))
    b_orig = run(d0, False); b = run(d1, False); a = run(d1, True)
    P("  土台の再現(q185 の記録: 決まり込み 前半 8.25・後半 10.19 / 決まりなし 6.53・8.23): 決まり込み %.2f・%.2f / 決まりなし %.2f・%.2f(土台だけの日付の軸)" % (b_orig[(True, "前半")], b_orig[(True, "後半")], b_orig[(False, "前半")], b_orig[(False, "後半")]))
    P("  日付の軸: 土台 %d 日、金曜を足すと %d 日(増える %d 日)。下の比べは同じ軸(金曜を含む軸)で行う" % (len(d0), len(d1), len(d1) - len(d0)))
    metE = True
    for rule in (True, False):
        for nm in ("前半", "後半"):
            x0, x1 = b[(rule, nm)], a[(rule, nm)]; ok = x1 >= x0; metE = metE and ok; df = 100 * (x1 / x0 - 1); E.append((rule, nm, x0, x1, df))
            P("  %s・%s: 年の利益 ÷ 最大の落ち込み 足す前 %.3f → 足した後 %.3f(%+.1f%%)→ %s%s | 土台だけの軸の足す前 %.3f と比べても %s" % ("決まり込み" if rule else "決まりなし", nm, x0, x1, df, "満たす" if ok else "満たさない", "(差 3% 未満 = ぎりぎり)" if abs(df) < 3 else "", b_orig[(rule, nm)], "満たす" if x1 >= b_orig[(rule, nm)] else "満たさない"))
    P("  (e) → %s" % ("満たす" if metE else "満たさない"))
    # 金曜だけの群(単独)
    x = np.array([SC * FRI_PL.get(k, 0.0) for k in d1]); yr = np.array([int(k[:4]) for k in d1])
    for nm, m in (("前半", yr < 2020), ("後半", yr >= 2020)):
        c = np.cumsum(x[m]); dd = float((np.maximum.accumulate(np.maximum(c, 0)) - c).max()); yy = (dt.date.fromisoformat(np.array(d1)[m][-1]) - dt.date.fromisoformat(np.array(d1)[m][0])).days / 365.25
        P("  金曜の群だけ・%s: 年の利益 ÷ その群だけの最大の落ち込み %.2f(利益の向き %s)" % (nm, (x[m].sum() / yy) / dd if dd else float("nan"), "+" if x[m].sum() > 0 else "−"))
except Exception as ex:
    import traceback; P("  計算できず: %r" % ex); traceback.print_exc(file=sys.stdout)

# ---------- 並べるだけ ----------
P("\n【5. 並べるだけの数字(合否に使わない)】")
P("-- (3) 門を満たさない時刻の金曜(建ての和 ≥ 4 時間前の和)")
UO = sel("USDJPY", FR, False); P("  " + line("金曜 門の外 厳しい側", UO)); P("  " + line("金曜 門の外 中値どうし", UO, "mid")); P("  " + line("月〜木 門の外 厳しい側", sel("USDJPY", MTW, False)))
P("  門の内と外の両方に入った金曜: %d 日" % len(set(dvU) & set(dayvals(UO))))
P("-- 判定の足を替えた形(厳しい側 = 買値の始値で判定)")
P("  " + line("夏 20:55 の足の始値で判定", su, "s2055")); P("  " + line("夏 主の判定(比べ用)", su))
P("  " + line("冬 21:00 の足の始値で判定", wi, "s2100")); P("  " + line("冬 主の判定(比べ用)", wi))
P("-- 時刻ごと(厳しい側 / 中値)")
for h, h0, nm in SLOTS:
    P("  " + line("金曜 %s JST 建て" % nm, [r for r in U if r[2] == nm])); P("  " + line("  月〜木 %s" % nm, [r for r in mtrows if r[2] == nm])); P("  " + line("  金曜 %s 中値" % nm, [r for r in U if r[2] == nm], "mid"))
P("-- 年ごと(金曜・厳しい側)")
for y in range(2012, 2027):
    rr = [r for r in U if r[1].year == y]
    if rr: P("  " + line(str(y), rr))
P("-- 月の 1〜7 日の金曜(雇用統計の目安)とそれ以外")
P("  " + line("1〜7 日", [r for r in U if r[1].day <= 7])); P("  " + line("8 日以降", [r for r in U if r[1].day > 7]))
x26 = [r for r in U if (r[1].month, r[1].day) in ((12, 26), (1, 2))]
P("-- 12/26・1/2 の金曜を外した数字(当たる数える金曜: %s)" % (" ".join(sorted({str(r[1]) for r in x26})) or "なし"))
P("  " + line("外した全体", [r for r in U if (r[1].month, r[1].day) not in ((12, 26), (1, 2))]))
P("-- 判定の足の幅(売値の終値 − 買値の終値、pip)の中央値・平均(USDJPY、使える日)")
def spr(ds):
    v = [float((D(settle("USDJPY", d)[1][3]) - D(settle("USDJPY", d)[1][1])) * 100) for d in ds]; return "中央値 %.1f・平均 %.1f・9 割点 %.1f(%d 日)" % (statistics.median(v), sum(v) / len(v), sorted(v)[int(0.9 * len(v))], len(v))
uf, um = USE["USDJPY"]
P("  夏: 金曜 %s / 月〜木 %s" % (spr([d for d in sorted(uf) if summer(d)]), spr([d for d in sorted(um) if summer(d)])))
P("  冬: 金曜 %s / 月〜木 %s" % (spr([d for d in sorted(uf) if not summer(d)]), spr([d for d in sorted(um) if not summer(d)])))
for m_ in (59, 58, 57, 56):
    ds = [d for d in sorted(uf) if summer(d) and settle("USDJPY", d)[0] == m_]
    if ds: P("    夏の金曜で判定の足が 20:%d の日: %s" % (m_, spr(ds)))
P("  建てる足の幅(金曜・門の内、売値の始値 − 買値の始値)の中央値: %.1f pip" % statistics.median([float((D(bar("USDJPY", r[1], {"00:00": "15:00", "02:00": "17:00", "05:00": "20:00"}[r[2]])[2]) - D(bar("USDJPY", r[1], {"00:00": "15:00", "02:00": "17:00", "05:00": "20:00"}[r[2]])[0])) * 100) for r in U]))
P("-- ほかの通貨(同じ形・その通貨自身の門。厳しい側 / 中値 / 月〜木)")
rep = {}
for p in JP[1:]:
    rr = sel(p, FR); rep[p] = st(dayvals(rr))[0]
    P("  " + line("%s 金曜 厳しい側" % p, rr)); P("  " + line("%s 金曜 中値どうし" % p, rr, "mid")); P("  " + line("%s 金曜 買値どうし" % p, rr, "bid")); P("  " + line("%s 月〜木 厳しい側" % p, sel(p, MTW)))
    P("  " + line("%s 金曜 2012〜2019" % p, [r for r in rr if r[1].year <= 2019])); P("  " + line("%s 金曜 2020〜2026" % p, [r for r in rr if r[1].year >= 2020]))
P("  EURJPY・GBPJPY が厳しい側の日単位で両方 51.28%% 以上か: EURJPY %.2f%%・GBPJPY %.2f%% → %s" % (100 * rep["EURJPY"], 100 * rep["GBPJPY"], "再現した" if rep["EURJPY"] >= BE_T and rep["GBPJPY"] >= BE_T else "再現していない"))
P("-- USDJPY と他通貨の同じ日の勝ち負けの一致(金曜・厳しい側)")
uk = {(r[1], r[2]): r[4]["strict"] for r in U}
for p in JP[1:]:
    ok_ = {(r[1], r[2]): r[4]["strict"] for r in sel(p, FR)}; both = [k for k in uk if k in ok_]; dv2 = dayvals(sel(p, FR)); bd = [d for d in dvU if d in dv2]
    P("  %s: 同じ日・同じ時刻に両方建てた %d 本で一致 %.1f%% | 両方に数える日 %d 日で、日の値が同じ側(0.5 超 / 0.5 以下)%.1f%%" % (p, len(both), 100 * sum(uk[k] == ok_[k] for k in both) / max(1, len(both)), len(bd), 100 * sum((dvU[d] > 0.5) == (dv2[d] > 0.5) for d in bd) / max(1, len(bd))))

P("\n【6. データの点検】")
for p in JP:
    neg = sum(1 for k, v in X[p].items() if D(v[2]) < D(v[0]) or D(v[3]) < D(v[1])); P("  %s: 読んだ足 %d 本、売値 < 買値の足 %d 本、小数 3 桁でない値 %d 個" % (p, len(X[p]), neg, sum(1 for v in X[p].values() for s in v if len(s.split(".")[-1]) != 3 or "." not in s)))
big = sorted(((float((D(settle("USDJPY", d)[1][3]) - D(settle("USDJPY", d)[1][1])) * 100), d) for d in dvU), reverse=True)[:8]
P("  数える金曜で判定の足の幅が広い順: " + " ".join("%s(%.1fpip)" % (d, v) for v, d in big))
mv = sorted(((float(D(settle("USDJPY", r[1])[1][1]) - D(bar("USDJPY", r[1], {"00:00": "15:00", "02:00": "17:00", "05:00": "20:00"}[r[2]])[2])) * 100, r[1], r[2]) for r in U), key=lambda x: -abs(x[0]))[:6]
P("  建て → 判定の動きが大きい順(pip): " + " ".join("%s_%s(%+.0f)" % (d, t, v) for v, d, t in mv))
c = collections.Counter(d.year for d in dvU); P("  数える金曜の年ごとの日数: " + " ".join("%d:%d" % kv for kv in sorted(c.items())))

P("\n【7. まとめ(門待ちのため全部 仮)】")
P("  (0-1) 門待ち / (0-2) %s / (a) %s / (b) %s(z %+.2f)/ (c) %s / (d) %s / (e) %s" % ("満たす" if ok02 else "満たさない", "満たす" if metA else "満たさない", "満たす" if zU >= 2.5 else "満たさない", zU, "満たす" if metC else "満たさない", "満たす" if metD else "満たさない", "計算できず" if metE is None else "満たす" if metE else "満たさない"))
allok = metA and zU >= 2.5 and metC and metD and bool(metE)
shortA = [x for x in resA + resC if not x[3]]
near1 = metA and metC and metD and bool(metE) and 2.0 <= zU < 2.5
near2 = zU >= 2.5 and metD and bool(metE) and len(shortA) == 1 and ((PASS_T if shortA[0] in resA else BE_T) - shortA[0][1]) < 0.01
P("  (a)〜(e) 全部そろったか: %s。惜しいに当たるか: %s" % ("はい(仮の通過)" if allok else "いいえ(届かず)", "はい" if (near1 or near2) and not allok else "いいえ"))

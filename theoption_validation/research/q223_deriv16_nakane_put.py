"""Q223: ゴトー日の仲値の後の反落を、Deriv の 16 分 PUT(09:55 → 10:11 JST)で数える。登録文面(ideas.csv の Q223)どおり。
使い方: python3 -I -B q223_deriv16_nakane_put.py <FXCM(2016〜)> <FXCM(2012〜2016)> <to_live.py のある場所> <gspc_daily.json> <キャッシュ pickle(無ければ作る)>
値は全部「買値の始値×1000 + 売値の始値×1000」の整数 S(0.5 pip = 10)。同値は負け。
"""
import sys, os, csv, gzip, glob, json, math, pickle, calendar, hashlib, datetime as dt, collections
from decimal import Decimal, ROUND_HALF_UP
sys.dont_write_bytecode = True
F1, F0, OPS, GSPC, CACHE = sys.argv[1:6]
sys.path.insert(0, OPS); import to_live as L
PAIRS = ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY"); P3 = PAIRS[:3]
BE, PASS = 0.550, 0.580
D0, D1 = dt.date(2012, 1, 1), dt.date(2026, 12, 18)
HALF = dt.date(2021, 11, 30); R0 = dt.date(2025, 12, 19)
JM = lambda h, m: h * 60 + m                       # JST の分
FAKE_PRE = [JM(8, 0) + 5 * i for i in range(15)]   # 08:00〜09:10
FAKE_POST = [JM(10, 30) + 5 * i for i in range(15)]  # 10:30〜11:40
def utc_key(D, jm):
    """JST の日付 D・JST の分 jm → (UTC の日付の文字 MM/DD/YYYY, 'HH:MM')"""
    t = dt.datetime(D.year, D.month, D.day) + dt.timedelta(minutes=jm) - dt.timedelta(hours=9)
    return t.strftime("%m/%d/%Y"), t.strftime("%H:%M")
NEED_JM = {JM(9, 30), JM(9, 55), JM(9, 56), JM(10, 10), JM(10, 11), JM(10, 12)}
for t in FAKE_PRE + FAKE_POST: NEED_JM |= {t - 25, t, t + 16}
NEED_HM = {utc_key(dt.date(2020, 1, 15), j)[1] for j in NEED_JM}
q = lambda s: int((Decimal(s) * 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP))
# ---------- 足 ----------
if os.path.exists(CACHE): X, INFO = pickle.load(open(CACHE, "rb"))
else:
    X = {}; INFO = {"bad": [], "conflict": 0, "dup": 0, "sec": 0, "files": 0, "dec": 0, "badrow": 0}
    for p in PAIRS:
        m = {}
        for fn in sorted(glob.glob(f"{F1}/{p}_*.csv.gz")) + sorted(glob.glob(f"{F0}/{p}_*.csv.gz")):
            INFO["files"] += 1
            try:
                with gzip.open(fn, "rt", newline="") as f:
                    rd = csv.reader(f); hdr = next(rd, None)
                    if hdr is None: INFO["bad"].append((os.path.basename(fn), "空")); continue
                    for r in rd:
                        if len(r) < 9: INFO["badrow"] += 1; continue
                        ts = r[0]
                        if ts[11:16] not in NEED_HM: continue
                        if ts[16:19] not in ("", ":00"): INFO["sec"] += 1; continue
                        try: v = (q(r[1]), q(r[4]), q(r[5]), q(r[8]))
                        except Exception: INFO["badrow"] += 1; continue
                        if any(len(r[i].partition(".")[2]) > 3 for i in (1, 4, 5, 8)): INFO["dec"] += 1
                        k = ts[:16]
                        if k in m:
                            INFO["dup"] += 1
                            if m[k] != v: INFO["conflict"] += 1
                        else: m[k] = v
            except Exception as e: INFO["bad"].append((os.path.basename(fn), type(e).__name__))
        X[p] = m
    pickle.dump((X, INFO), open(CACHE, "wb"))
def bar(p, D, jm):
    a, b = utc_key(D, jm); return X[p].get(a + " " + b)
def S(p, D, jm):
    v = bar(p, D, jm); return None if v is None else v[0] + v[2]
def SC(p, D, jm):
    v = bar(p, D, jm); return None if v is None else v[1] + v[3]
print("== Q223 Deriv 16 分 PUT(09:55 → 10:11 JST)ゴトー日の仲値の後 ==")
print(f"分岐 {BE:.3f} 合格線 {PASS:.3f} 期間 {D0}〜{D1}")
print("\n[足の読み込み] ファイル数", INFO["files"], "読めないファイル", len(INFO["bad"]), "同じ時刻の重複", INFO["dup"], "(うち値が食い違う", INFO["conflict"], ")秒が 00 でない行", INFO["sec"], "小数 4 桁以上の行", INFO["dec"], "壊れた行", INFO["badrow"])
for b in INFO["bad"]: print("   読めない:", b)
for p in PAIRS: print("  ", p, "使う時刻の足の数", len(X[p]), "最初", min(X[p], key=lambda k: (k[6:10], k[:5], k[11:])), "最後", max(X[p], key=lambda k: (k[6:10], k[:5], k[11:])))
# ---------- 暦 ----------
def text_holidays(y):   # 文面どおりの別の書き起こし
    H = {dt.date(y, m, d) for m, d in ((1, 1), (2, 11), (4, 29), (5, 3), (5, 4), (5, 5), (8, 11), (11, 3), (11, 23))}
    if y >= 2020: H.add(dt.date(y, 2, 23))
    if y <= 2018: H.add(dt.date(y, 12, 23))
    e = 0.242194 * (y - 1980) - (y - 1980) // 4
    H.add(dt.date(y, 3, int(20.8431 + e))); aut = dt.date(y, 9, int(23.2488 + e)); H.add(aut)
    def nm(m, n):
        c = [d for d in range(1, 32) if d <= calendar.monthrange(y, m)[1] and dt.date(y, m, d).weekday() == 0]; return dt.date(y, m, c[n - 1])
    H |= {nm(1, 2), nm(7, 3), nm(9, 3), nm(10, 2)}
    if y == 2019: H |= {dt.date(2019, 4, 30), dt.date(2019, 5, 1), dt.date(2019, 5, 2), dt.date(2019, 10, 22)}
    if y == 2020: H -= {nm(7, 3), nm(10, 2), dt.date(2020, 8, 11)}; H |= {dt.date(2020, 7, 23), dt.date(2020, 7, 24), dt.date(2020, 8, 10)}
    if y == 2021: H -= {nm(7, 3), nm(10, 2), dt.date(2021, 8, 11)}; H |= {dt.date(2021, 7, 22), dt.date(2021, 7, 23), dt.date(2021, 8, 8), dt.date(2021, 8, 9)}
    for h in sorted(H):
        if h.weekday() == 6:
            d = h + dt.timedelta(days=1)
            while d in H: d += dt.timedelta(days=1)
            H.add(d)
    if (aut - nm(9, 3)).days == 2: H.add(nm(9, 3) + dt.timedelta(days=1))
    H |= {dt.date(y, 1, 2), dt.date(y, 1, 3), dt.date(y, 12, 31)}
    return H
_TH = {}
def t_biz(d):
    if d.year not in _TH: _TH[d.year] = text_holidays(d.year)
    return d.weekday() < 5 and d not in _TH[d.year]
def t_gotobi_set(y0, y1):
    out = set()
    for y in range(y0, y1 + 1):
        for m in range(1, 13):
            for dd in (5, 10, 15, 20, 25, calendar.monthrange(y, m)[1]):
                d = dt.date(y, m, dd)
                while not t_biz(d): d -= dt.timedelta(days=1)
                out.add(d)
    return out
ALL = [D0 + dt.timedelta(days=i) for i in range((D1 - D0).days + 1)]
TG = t_gotobi_set(2011, 2027)
mism = [d for d in ALL if L.is_bizday(d) != t_biz(d) or L.is_gotobi(d) != (d in TG)]
print("\n[暦] 本番(is_bizday・is_gotobi)と文面の書き起こしの食い違いの日数(期間内):", len(mism), mism[:10])
GOT = [d for d in ALL if L.is_gotobi(d)]; NON = [d for d in ALL if L.is_bizday(d) and not L.is_gotobi(d)]
KIND = {d: L.gotobi_kind(d) for d in GOT}; KJ = {"25": "25日", "eom": "月末", "other": "ほか"}
WD = "月火水木金土日"
print("ゴトー日", len(GOT), "(登録 1,073)/ ゴトー日でない営業日", len(NON), "(登録 2,582)")
cy = collections.Counter(d.year for d in GOT); print("  年ごと", dict(sorted(cy.items())), "→ 最小", min(cy.values()), "最大", max(cy.values()), "(登録 70〜72)")
print("  曜日", {WD[k]: v for k, v in sorted(collections.Counter(d.weekday() for d in GOT).items())}, "(登録 月139 火152 水157 木162 金463)")
print("  種類", {KJ[k]: v for k, v in collections.Counter(KIND.values()).items()}, "(登録 25日179 月末179 ほか715)")
print("  名目日が重なる 5 日の種類:", {str(d): KJ[KIND[d]] for d in map(dt.date.fromisoformat, ("2013-12-30", "2019-04-26", "2019-12-30", "2021-04-30", "2024-12-30"))})
print("  8/11 の扱いで比べる相手から外れる日(営業日か):", {s: L.is_bizday(dt.date.fromisoformat(s)) for s in ("2013-08-12", "2014-08-11", "2015-08-11")})
nxt = []; d = dt.date(2026, 12, 29)
while len(nxt) < 10:
    if L.is_gotobi(d): nxt.append(str(d))
    d += dt.timedelta(days=1)
print("  門の朝(2026-12-28 より後の最初の 10 回のゴトー日):", " ".join(nxt))
# ---------- S&P ----------
raw = open(GSPC, "rb").read(); res = json.loads(raw)["chart"]["result"][0]
cl = res["indicators"]["quote"][0]["close"]
SPX = [(dt.datetime.fromtimestamp(t, dt.timezone.utc).date(), c) for t, c in zip(res["timestamp"], cl) if c is not None]
print("\n[S&P] 日数", len(res["timestamp"]), "終値の欠け", sum(c is None for c in cl), "範囲", SPX[0][0], "〜", SPX[-1][0], "sha256", hashlib.sha256(raw).hexdigest())
print("   日付の重複", len(SPX) - len({d for d, _ in SPX}), "並びが昇順", all(SPX[i][0] < SPX[i + 1][0] for i in range(len(SPX) - 1)), "(登録: 2010-01-04〜2026-12-18、4,267 日、欠け 0、sha256 9decb7c5…8229)")
import bisect
SD = [d for d, _ in SPX]
def spx_sig(D):
    """(株高か, D − ref の日数)。ref = D より前の最後の取引日。"""
    i = bisect.bisect_left(SD, D) - 1
    return SPX[i][1] > SPX[i - 1][1], (D - SD[i]).days
STALE = [d for d in GOT + NON if spx_sig(d)[1] > 5]
print("   D − ref が 5 日を超える日(ゴトー日 + 比べる相手):", len(STALE), STALE[:10], "(登録 0 日)")
print("   株高の日: ゴトー日", sum(spx_sig(d)[0] for d in GOT), "/", len(GOT), " 比べる相手", sum(spx_sig(d)[0] for d in NON), "/", len(NON), " 終値が同値の日", sum(SPX[i][1] == SPX[i - 1][1] for i in range(1, len(SPX))))
# ---------- 1 本ずつ ----------
def legs(days, t=JM(9, 55), delay=False, pairs=PAIRS):
    """t − 25 分・t・t + 16 分の 3 本(delay なら t+1・t+17 も)がそろう通貨・日。"""
    out = []
    for D in days:
        up, age = spx_sig(D)
        for p in pairs:
            s0, s1, s2 = S(p, D, t - 25), S(p, D, t), S(p, D, t + 16)
            if None in (s0, s1, s2): continue
            r = {"D": D, "p": p, "rise": s1 > s0, "spx": up, "stale": age > 5, "s0": s0, "s1": s1, "s2": s2}
            r["nsig"] = int(r["rise"]) + int(up); r["use"] = r["nsig"] >= 1 or r["stale"]
            r["win"] = s2 < s1; r["win05"] = s2 < s1 - 10
            if delay:
                e, j = S(p, D, t + 1), S(p, D, t + 17)
                if e is None or j is None: continue
                r["dwin"] = j < e; r["dwin05"] = j < e - 10; r["dtie"] = j == e
            out.append(r)
    return out
def st(rows, key="win"):
    n = len(rows); w = sum(r[key] for r in rows); ds = [r["D"] for r in rows]
    return n, w, (w / n if n else float("nan")), (min(ds) if n else None), (max(ds) if n else None)
def line(label, rows, key="win", extra=""):
    n, w, r, a, b = st(rows, key); nd = len({x["D"] for x in rows})
    print(f"  {label:<34} {r * 100:6.2f}%  勝ち {w:>5} / 本数 {n:>5}  日数 {nd:>4}  {a}〜{b} {extra}")
    return n, w, r
def dayz(rows, key="win"):
    by = collections.defaultdict(list)
    for r in rows: by[r["D"]].append(r[key])
    v = [sum(x) / len(x) for x in by.values()]; n = len(v); m = sum(v) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1)); return m, sd, n, (m - BE) / (sd / math.sqrt(n))
first = lambda rows: [r for r in rows if r["D"] <= HALF]; second = lambda rows: [r for r in rows if r["D"] > HALF]
G_all = legs(GOT, delay=False); G = [r for r in G_all if r["use"]]
N_all = legs(NON); N = [r for r in N_all if r["use"]]
Gd_all = legs(GOT, delay=True); Gd = [r for r in Gd_all if r["use"]]
Nd_all = legs(NON, delay=True); Nd = [r for r in Nd_all if r["use"]]
# ---------- 足の有無 ----------
print("\n[足の有無(00:30・00:55・01:11 UTC の 3 本)]")
def avail(days, rows, name, reg):
    by = collections.defaultdict(set)
    for r in rows: by[r["D"]].add(r["p"])
    print(f" {name}: 通貨ごと", {p: sum(p in by[d] for d in days) for p in PAIRS}, "1 通貨以上", sum(len(by[d]) >= 1 for d in days), "4 通貨とも", sum(len(by[d]) == 4 for d in days), "どれも無い", sum(len(by[d]) == 0 for d in days), reg)
    return by
gby = avail(GOT, G_all, "ゴトー日", "(登録 U1034 E1035 G1035 A1035 / 1036 / 1033 / 37)")
nby = avail(NON, N_all, "ゴトー日でない営業日", "(登録 1 通貨以上 2,499・無い 83 日)")
none = [d for d in GOT if not gby[d]]
print("  どの通貨もそろわないゴトー日", len(none), ":", " ".join(str(d) for d in none))
print("   月日ごと:", dict(sorted(collections.Counter(d.strftime("%m-%d") for d in none).items())))
print("   うち 12/25:", sum(d.month == 12 and d.day == 25 for d in none), "(登録 11)種類:", collections.Counter(KJ[KIND[d]] for d in none if d.month == 12 and d.day == 25))
print("  一部の通貨だけ欠けるゴトー日:", {str(d): [p for p in PAIRS if p not in gby[d]] for d in GOT if 0 < len(gby[d]) < 4}, "(登録 2014-08-15・2022-11-30・2025-01-10)")
gd = [d for d in GOT if gby[d]]
print("  足のあるゴトー日の種類", {KJ[k]: v for k, v in collections.Counter(KIND[d] for d in gd).items()}, "(登録 25日163 月末174 ほか699)")
print("  前半/後半の日数", sum(d <= HALF for d in gd), sum(d > HALF for d in gd), "(登録 702 / 334)")
cy = collections.Counter(d.year for d in gd); print("  年ごとの足のある日", dict(sorted(cy.items())), "(登録 2026 年 52、ほか 66〜72)")
rc = [d for d in gd if R0 <= d <= D1]; print("  直近 12 か月の足のあるゴトー日", len(rc), dict(sorted(collections.Counter(d.strftime("%Y-%m") for d in rc).items())), "(登録 54 日)")
nnone = [d for d in NON if not nby[d]]
print("  どの通貨もそろわない(ゴトー日でない営業日)", len(nnone), "月日ごと:", dict(sorted(collections.Counter(d.strftime("%m-%d") for d in nnone).items())))
print("   その一覧:", " ".join(str(d) for d in nnone))
print("   一部の通貨だけ欠ける(ゴトー日でない営業日):", {str(d): [p for p in PAIRS if p not in nby[d]] for d in NON if 0 < len(nby[d]) < 4})
print("  遅れの形(5 本)の本数: ゴトー日", {p: sum(r["p"] == p for r in Gd_all) for p in PAIRS}, "主との差", len(G_all) - len(Gd_all), "/ 比べる相手", {p: sum(r["p"] == p for r in N_all) - sum(r["p"] == p for r in Nd_all) for p in PAIRS}, "本少ない(登録 USDJPY 2・EURJPY 1)")
big = [r for r in G_all + N_all if abs(r["s1"] - r["s0"]) > 3000]
print("  25 分で 150 pip を超える通貨・日:", len(big), [(str(r["D"]), r["p"], (r["s1"] - r["s0"]) / 20) for r in big])
print("  信号の数(ゴトー日・足のある通貨・日)", dict(sorted(collections.Counter(r["nsig"] for r in G_all).items())), " 09:55 と 09:30 が同値", sum(r["s1"] == r["s0"] for r in G_all), " 判定が同値(主)", sum(r["s2"] == r["s1"] for r in G), "/", len(G))
# ---------- 主の数字 ----------
print("\n[主: 中値・定刻 09:55 → 10:11・信号 1 つ以上・4 通貨こみ]")
A = line("全体", G); A1 = line("前半(〜2021-11-30)", first(G)); A2 = line("後半(2021-12-01〜)", second(G))
m, sd, n, z = dayz(G); print(f"  日単位: 日数 {n} 平均 {m:.5f} 標準偏差 {sd:.5f} z = {z:.3f}")
REC = [r for r in G if R0 <= r["D"] <= D1]; RC = line("直近 12 か月(2025-12-19〜2026-12-18)", REC, extra="※2026 年 6〜7 月を含まない")
mm = collections.defaultdict(lambda: [0, 0, set()])
for r in REC: k = r["D"].strftime("%Y-%m"); mm[k][0] += 1; mm[k][1] += r["win"]; mm[k][2].add(r["D"])
print("   月ごと(日数/本数/勝ち):", {k: (len(v[2]), v[0], v[1]) for k, v in sorted(mm.items())})
print("\n[並べる数字(ゴトー日・信号 1 つ以上)]")
B1 = line("(i) 0.5 pip 不利(定刻)", G, "win05")
B2 = line("(ii) 1 分遅れ 09:56 → 10:12", Gd, "dwin"); line("    前半", first(Gd), "dwin"); line("    後半", second(Gd), "dwin")
line("(iii) 遅れ + 0.5 pip 不利(参考)", Gd, "dwin05")
for r in G: b0, b1 = bar(r["p"], r["D"], JM(9, 55)), bar(r["p"], r["D"], JM(10, 11)); r["strict"] = b1[2] < b0[0]
line("(iv) 厳しい側 買値で建て売値で判定(参考)", G, "strict")
Gv = [r for r in G if SC(r["p"], r["D"], JM(10, 10)) is not None]
for r in Gv: r["cl"] = SC(r["p"], r["D"], JM(10, 10)) < r["s1"]
V = line("(v) 判定 = 01:10 UTC の足の終値(参考)", Gv, "cl"); line("    同じ通貨・日の主", Gv)
print(f"    主との差 {(V[2] - st(Gv)[2]) * 100:+.2f}pt(1pt を超えたら記録に書く)01:10 の足が無い本数 {len(G) - len(Gv)}  主と勝ち負けが違う本数 {sum(r['cl'] != r['win'] for r in Gv)}")
g3 = [r for r in G if r["p"] in P3]; gd3 = [r for r in Gd if r["p"] in P3]
print(" (vi) 3 通貨(USDJPY・EURJPY・GBPJPY)こみ")
H0 = line("定刻 全体", g3); H1 = line("定刻 前半", first(g3)); H2 = line("定刻 後半", second(g3))
R_0 = line("遅れ 全体", gd3, "dwin"); R_1 = line("遅れ 前半", first(gd3), "dwin"); R_2 = line("遅れ 後半", second(gd3), "dwin")
line("定刻 0.5 pip 不利(3 通貨)", g3, "win05"); line("遅れ 0.5 pip 不利(3 通貨)", gd3, "dwin05")
m3, sd3, n3, z3 = dayz(g3); print(f"  3 通貨 定刻の日単位 z = {z3:.3f}(日数 {n3})"); m3, sd3, n3, z3 = dayz(gd3, "dwin"); print(f"  3 通貨 遅れの日単位 z = {z3:.3f}(日数 {n3})")
print(" (vii) 内訳(定刻 / 遅れ)")
for p in PAIRS:
    line(p + " 定刻", [r for r in G if r["p"] == p]); line(p + " 遅れ", [r for r in Gd if r["p"] == p], "dwin")
    line(p + " 定刻 前半", first([r for r in G if r["p"] == p])); line(p + " 定刻 後半", second([r for r in G if r["p"] == p]))
YR = {}
for y in range(2012, 2027): YR[y] = line(f"{y} 年 定刻", [r for r in G if r["D"].year == y]); line(f"{y} 年 遅れ", [r for r in Gd if r["D"].year == y], "dwin")
for k in ("25", "eom", "other"): line("種類 " + KJ[k] + " 定刻", [r for r in G if KIND[r["D"]] == k]); line("種類 " + KJ[k] + " 遅れ", [r for r in Gd if KIND[r["D"]] == k], "dwin")
for k in (2, 1, 0): line(f"信号の数 {k} 定刻", [r for r in G_all if r["nsig"] == k]); line(f"信号の数 {k} 遅れ", [r for r in Gd_all if r["nsig"] == k], "dwin")
line("信号: 直前の上げだけ", [r for r in G_all if r["rise"] and not r["spx"]]); line("信号: 株高だけ", [r for r in G_all if r["spx"] and not r["rise"]]); line("信号: 直前の上げ(株高は問わない)", [r for r in G_all if r["rise"]])
for a, b, nm in ((2012, 2019, "2012〜2019"), (2020, 2025, "2020〜2025"), (2026, 2026, "2026")):
    line(nm + " 定刻", [r for r in G if a <= r["D"].year <= b]); line(nm + " 遅れ", [r for r in Gd if a <= r["D"].year <= b], "dwin")
line("2026 年 1〜8 月 定刻", [r for r in G if r["D"].year == 2026 and r["D"].month <= 8]); line("2026 年 9〜12 月 定刻", [r for r in G if r["D"].year == 2026 and r["D"].month >= 9])
line("条件なし(ゴトー日の全部)定刻", G_all); line("条件なし 前半", first(G_all)); line("条件なし 後半", second(G_all)); line("条件なし 遅れ", Gd_all, "dwin"); line("条件なし 3 通貨 定刻", [r for r in G_all if r["p"] in P3])
print("\n[比べる相手: ゴトー日でない営業日・同じ形・同じ信号]")
C0 = line("全体", N); C1 = line("前半", first(N)); C2 = line("後半", second(N))
line("0.5 pip 不利", N, "win05"); line("遅れ", Nd, "dwin"); line("3 通貨 定刻", [r for r in N if r["p"] in P3]); line("3 通貨 遅れ", [r for r in Nd if r["p"] in P3], "dwin")
line("条件なし 全体", N_all); line("条件なし 前半", first(N_all)); line("条件なし 後半", second(N_all))
for k in (2, 1, 0): line(f"信号の数 {k}", [r for r in N_all if r["nsig"] == k])
for y in range(2012, 2027): line(f"{y} 年", [r for r in N if r["D"].year == y])
print(f"  差(ゴトー日 − 相手): 全体 {(A[2] - C0[2]) * 100:+.2f}pt 前半 {(A1[2] - C1[2]) * 100:+.2f}pt 後半 {(A2[2] - C2[2]) * 100:+.2f}pt / 条件なしどうし {(st(G_all)[2] - st(N_all)[2]) * 100:+.2f}pt")
# ---------- にせの時刻 ----------
print("\n[にせの時刻 30 通り(t の始値で建て、t + 16 分の始値で判定、信号 = S(t) > S(t − 25 分) または株高)]")
hm = lambda j: f"{j // 60:02d}:{j % 60:02d}"
FK = {}
for grp, ts in (("前", FAKE_PRE), ("後", FAKE_POST)):
    for t in ts:
        a_ = legs(GOT, t); a = [r for r in a_ if r["use"]]; b_ = legs(NON, t); b = [r for r in b_ if r["use"]]
        ga = st(a); nb = st(b); gx = st([r for r in a if r["D"].weekday() != 0]); nx = st([r for r in b if r["D"].weekday() != 0])
        FK[t] = (grp, ga[2], nb[2], gx[2], nx[2], ga[0], nb[0])
        print(f"  {grp} JST {hm(t)}  ゴトー日 {ga[2] * 100:6.2f}% ({ga[1]}/{ga[0]}, 足のある日 {len({r['D'] for r in a_})}, 数えた日 {len({r['D'] for r in a})})  相手 {nb[2] * 100:6.2f}% ({nb[1]}/{nb[0]}, 足のある日 {len({r['D'] for r in b_})})  月曜を除く ゴトー日 {gx[2] * 100:6.2f}% 相手 {nx[2] * 100:6.2f}%  同値(ゴトー日) {sum(r['s2'] == r['s1'] for r in a)}")
def ms(v): m = sum(v) / len(v); return m, math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
ndays_sig = len({r["D"] for r in G}); ndays_bar = len({r["D"] for r in G_all})
print(f"  09:55 の数えた日数: 信号 1 つ以上の本がある日 {ndays_sig} / 足のある日 {ndays_bar} → 下限 {math.sqrt(0.25 / ndays_sig):.5f} / {math.sqrt(0.25 / ndays_bar):.5f}(読み方が 2 通り。本数 {A[0]} で置くと {math.sqrt(0.25 / A[0]):.5f}。これは登録に無い参考)")
FRES = {}
for grp, ts in (("前", FAKE_PRE), ("後", FAKE_POST)):
    m, sd = ms([FK[t][1] for t in ts]); mn, sdn = ms([FK[t][2] for t in ts]); mx, _ = ms([FK[t][3] for t in ts]); mnx, _ = ms([FK[t][4] for t in ts])
    for nm, nd in (("数えた日", ndays_sig), ("足のある日", ndays_bar)):
        bure = max(sd, math.sqrt(0.25 / nd)); thr = m + 3 * bure; FRES[(grp, nm)] = A[2] >= thr
        print(f"  {grp}の 15 通り: ゴトー日の平均 {m * 100:.3f}% 標本の標準偏差 {sd * 100:.3f}pt ぶれ({nm}の下限){bure * 100:.3f}pt → 平均 + 3 × ぶれ = {thr * 100:.3f}%  09:55 = {A[2] * 100:.3f}% → {'以上' if A[2] >= thr else '届かない'}")
    print(f"     最大 {max(FK[t][1] for t in ts) * 100:.2f}% 最小 {min(FK[t][1] for t in ts) * 100:.2f}% / ゴトー日でない営業日の同じ時刻の平均 {mn * 100:.3f}%(標準偏差 {sdn * 100:.3f}pt)/ 月曜を除いた平均 ゴトー日 {mx * 100:.3f}% 相手 {mnx * 100:.3f}%")
fmax = max(v[1] for v in FK.values()); print(f"  30 通りの最大 {fmax * 100:.3f}%(09:55 の {A[2] * 100:.3f}% がどれよりも高いか: {A[2] > fmax})/ 09:55 の相手(ゴトー日でない営業日){C0[2] * 100:.3f}%")
# ---------- 基準 ----------
print("\n[基準の判定(割合は丸めずに比べる)。P26: 勝ちを 2 本負けに置き換えた数字も並べる]")
ok = lambda b: "満たす" if b else "外れ"
def chk(name, nw, thr):
    n, w = nw[0], nw[1]; a = w / n >= thr; b = (w - 2) / n >= thr; c = (w + 2) / n >= thr
    tag = "満たす" if (a and b) else ("ぎりぎり(2 本で外れる)" if a else ("外れ(2 本以内の差 = ぎりぎり)" if c else "外れ"))
    print(f"   {name}: {w}/{n} = {w / n * 100:.3f}%(線 {thr * 100:.1f}%。線に要る勝ち {math.ceil(thr * n - 1e-9)} 本、余裕 {w - math.ceil(thr * n - 1e-9):+d} 本)2 本置き換え {(w - 2) / n * 100:.3f}% → {tag}")
    return a, a and b
res = {}
print(" (a) 主の全体・前半・後半が 58.0% 以上"); x = [chk("全体", A, PASS), chk("前半", A1, PASS), chk("後半", A2, PASS)]; res["a"] = (all(i[0] for i in x), all(i[1] for i in x))
print(" (b) 0.5 pip 不利 ≥ 55.0% かつ 1 分遅れ ≥ 55.0%"); x = [chk("0.5 pip 不利", B1, BE), chk("1 分遅れ", B2, BE)]; res["b"] = (all(i[0] for i in x), all(i[1] for i in x))
n_, w_ = st(Gd, "dwin05")[:2]; print(f"   (参考)遅れ + 0.5 pip 不利 {w_}/{n_} = {w_ / n_ * 100:.3f}%")
print(" (c) 日単位の z ≥ 2.5 かつ 直近 12 か月 ≥ 55.0%"); m, sd, n, z = dayz(G); print(f"   z = {z:.3f}(日数 {n}、平均 {m * 100:.3f}%、標準偏差 {sd:.4f})→ {ok(z >= 2.5)}")
x = chk("直近 12 か月(日数 %d。2026 年 6〜7 月を含まない)" % len({r["D"] for r in REC}), RC, BE); res["c"] = (z >= 2.5 and x[0], z >= 2.5 and x[1]); res["z"] = z
print(" (d) 55.0% 以上の年が 15 年のうち 11 年以上")
yy = [y for y in YR if YR[y][1] / YR[y][0] >= BE]; yy2 = [y for y in YR if (YR[y][1] - 2) / YR[y][0] >= BE]
print(f"   55.0% 以上の年 {len(yy)} 年(外れた年: {[(y, round(YR[y][2] * 100, 2)) for y in YR if y not in yy]})/ 各年で 2 本置き換え {len(yy2)} 年(追加で外れる年: {[y for y in yy if y not in yy2]})→ {'満たす' if len(yy2) >= 11 else ('ぎりぎり' if len(yy) >= 11 else '外れ')}")
res["d"] = (len(yy) >= 11, len(yy2) >= 11)
print(" (e) ゴトー日でない営業日より全体で 5.0pt 以上高く、前半・後半とも差がプラス")
def dif(name, g, c, thr, strict):
    d = g[1] / g[0] - c[1] / c[0]; d2 = (g[1] - 2) / g[0] - (c[1] + 2) / c[0]
    a = (d > thr) if strict else (d >= thr); b = (d2 > thr) if strict else (d2 >= thr)
    print(f"   {name}: {g[1] / g[0] * 100:.3f}% − {c[1] / c[0] * 100:.3f}% = {d * 100:+.3f}pt / 2 本ずつ置き換え {d2 * 100:+.3f}pt → {'満たす' if a and b else ('ぎりぎり' if a else '外れ')}"); return a, a and b
x = [dif("全体(線 +5.0pt)", A, C0, 0.05, False), dif("前半(> 0)", A1, C1, 0.0, True), dif("後半(> 0)", A2, C2, 0.0, True)]; res["e"] = (all(i[0] for i in x), all(i[1] for i in x))
print(" (f) にせの時刻: 上の欄。前の線・後の線・30 通りの最大のすべてを超えるか")
for nm in ("数えた日", "足のある日"):
    f = FRES[("前", nm)] and FRES[("後", nm)] and A[2] > fmax; res["f_" + nm] = f
    print(f"   下限を「{nm}」で置く読み方: 前 {ok(FRES[('前', nm)])}・後 {ok(FRES[('後', nm)])}・30 通りのどれよりも高い {ok(A[2] > fmax)} → {ok(f)}")
print(" (h) 3 通貨こみの定刻が全体・前半・後半とも 58.0% 以上"); x = [chk("全体", H0, PASS), chk("前半", H1, PASS), chk("後半", H2, PASS)]; res["h"] = (all(i[0] for i in x), all(i[1] for i in x))
print(" (r) 遅れの形の 3 通貨こみ: 全体 ≥ 58.0%、前半・後半 ≥ 55.0%"); x = [chk("全体", R_0, PASS), chk("前半", R_1, BE), chk("後半", R_2, BE)]; res["r"] = (all(i[0] for i in x), all(i[1] for i in x))
print(" 門: まだ読めていない(門待ち)。門の朝は上の暦の欄。")
print("\n[まとめ] 条件ごとの(満たす, ぎりぎりでなく満たす):", {k: v for k, v in res.items()})
F = res["f_数えた日"]; core = [res[k] for k in "abcde"]
if not res["a"][0] or not res["e"][0]: v = "不合格((a) か (e) を外した)"
elif all(c[1] for c in core) and F: v = "門待ち((a)〜(f) をぎりぎりでなく全部満たす。門がまだ)"
elif all(c[0] for c in core) and F: v = "惜しい((a)〜(f) を全部満たすが、どれかがぎりぎり)"
elif res["a"][1] and res["b"][1] and res["e"][1] and F and res["d"][1] and 2.0 <= res["z"] < 2.5 and chk("(再掲)直近 12 か月", RC, BE)[1]: v = "惜しい(外したのは z が 2.0 以上 2.5 未満だけ)"
else: v = "不合格(「惜しい」に当たらない外れ方)"
print(" 結果の割り当て(にせの時刻の下限は「数えた日」の読み方):", v)
print(" 提案の中身: (h)", res["h"], "(r)", res["r"], "→", "3 通貨の受け皿を提案できる形" if res["h"][1] and res["r"][1] else ("定刻に自分で出す形の記録にとどめる(受け皿は提案しない)" if res["h"][1] else "提案なし(記録だけ)"), "※通過と門が前提")
print(" 注: 新しい根拠は (b)・(c) の直近 12 か月・(f)・(h)・(r)・門だけ。(a)・(c) の z・(d)・(e) は確かめ直し。")
# ---------- 該当日の一覧 ----------
print("\n[落とした通貨・日(ゴトー日)の一覧]")
print(" ", " ".join(f"{d}:{p}" for d in GOT for p in PAIRS if p not in gby[d]))
print("\n[数えた通貨・日の一覧(ゴトー日・定刻・信号 1 つ以上)日付 通貨 信号の数 S(09:30) S(09:55) S(10:11) 勝ち]")
for r in G: print(f"  {r['D']} {WD[r['D'].weekday()]} {KJ[KIND[r['D']]]} {r['p']} {r['nsig']} {r['s0']} {r['s1']} {r['s2']} {int(r['win'])}")

"""Q223 の突き合わせ用の 3 本目の計算(登録文面どおり)+ あら探し(登録の条件の外。その旨を見出しに書く)。
使い方: python3 -I -B q223_rec.py <FXCM 2016〜> <FXCM 2012〜2016> <to_live.py のある場所> <gspc_daily.json> <キャッシュ pickle>
S = 買値の始値×1000 + 売値の始値×1000 の整数(0.5 pip = 10)。同値は負け。暦は本番の is_bizday / is_gotobi / gotobi_kind。
"""
import sys, os, gzip, glob, json, math, pickle, bisect, hashlib, datetime as dt, collections
from multiprocessing import Pool
sys.dont_write_bytecode = True
F1, F0, OPS, GSPC, CACHE = sys.argv[1:6]
PAIRS = ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY"); P3 = PAIRS[:3]
BE, PASS = 0.550, 0.580
D0, D1 = dt.date(2012, 1, 1), dt.date(2026, 12, 18)
HALF = dt.date(2021, 11, 30); R0 = dt.date(2025, 12, 19)
JM = lambda h, m: h * 60 + m
T0 = JM(9, 55)
PRE = [JM(8, 0) + 5 * i for i in range(15)]; POST = [JM(10, 30) + 5 * i for i in range(15)]
KEEP = set(range(JM(9, 25), JM(10, 21)))            # あら探し用に 09:25〜10:20 JST の毎分
for t in PRE + POST: KEEP |= {t - 25, t, t + 16}
KEEP_UTC = {"%02d:%02d" % (((j - 540) % 1440) // 60, (j - 540) % 60) for j in KEEP}

def milli(s):
    a, _, b = s.partition(".")
    b = (b + "000")
    v = int(a) * 1000 + int(b[:3])
    if len(b) > 6 and b[3] >= "5": v += 1          # 小数 4 桁目以降があれば四捨五入(実際には 0 行)
    return v

def load_pair(p):
    m = {}; bad = []; dup = conf = 0
    for fn in sorted(glob.glob(f"{F1}/{p}_*.csv.gz")) + sorted(glob.glob(f"{F0}/{p}_*.csv.gz")):
        try:
            with gzip.open(fn, "rt", newline="") as f:
                if not f.readline(): bad.append(os.path.basename(fn)); continue
                n = 0
                for ln in f:
                    n += 1
                    if ln[11:16] not in KEEP_UTC: continue
                    r = ln.rstrip("\r\n").split(",")
                    if len(r) < 9: continue
                    try:
                        d = dt.date(int(r[0][6:10]), int(r[0][0:2]), int(r[0][3:5]))
                        k = d.toordinal() * 1440 + int(r[0][11:13]) * 60 + int(r[0][14:16]) + 540   # JST の通し分
                        v = (milli(r[1]), milli(r[4]), milli(r[5]), milli(r[8]))
                    except Exception: continue
                    if k in m:
                        dup += 1; conf += (m[k] != v)
                    else: m[k] = v
                if n == 0: bad.append(os.path.basename(fn) + "(行なし)")
        except Exception as e: bad.append(os.path.basename(fn) + ":" + type(e).__name__)
    return p, m, bad, dup, conf

if __name__ != "__main__": raise SystemExit
if os.path.exists(CACHE): X, INFO = pickle.load(open(CACHE, "rb"))
else:
    X = {}; INFO = {}
    with Pool(4) as po:
        for p, m, bad, dup, conf in po.map(load_pair, PAIRS): X[p] = m; INFO[p] = (bad, dup, conf)
    pickle.dump((X, INFO), open(CACHE, "wb"), protocol=4)
sys.path.insert(0, OPS); import to_live as L
print("== Q223 突き合わせ(3 本目の計算)+ あら探し ==")
for p in PAIRS: print(" ", p, "足", len(X[p]), "空・壊れ", INFO[p][0], "重複", INFO[p][1], "食い違い", INFO[p][2])

def bar(p, D, jm): return X[p].get(D.toordinal() * 1440 + jm)
def S(p, D, jm):
    v = bar(p, D, jm); return None if v is None else v[0] + v[2]

ALL = [D0 + dt.timedelta(days=i) for i in range((D1 - D0).days + 1)]
GOT = [d for d in ALL if L.is_gotobi(d)]; NON = [d for d in ALL if L.is_bizday(d) and not L.is_gotobi(d)]
WD = "月火水木金土日"
print("\n[暦] ゴトー日", len(GOT), "(登録 1,073) ゴトー日でない営業日", len(NON), "(登録 2,582)",
      "曜日", dict(sorted(collections.Counter(WD[d.weekday()] for d in GOT).items(), key=lambda x: WD.index(x[0]))),
      "種類", dict(collections.Counter(L.gotobi_kind(d) for d in GOT)))
raw = open(GSPC, "rb").read(); J = json.loads(raw)["chart"]["result"][0]
SPX = [(dt.datetime.fromtimestamp(t, dt.timezone.utc).date(), c) for t, c in zip(J["timestamp"], J["indicators"]["quote"][0]["close"])]
SD = [d for d, _ in SPX]
print("[S&P]", len(SPX), SD[0], SD[-1], "欠け", sum(c is None for _, c in SPX), "sha256 一致", hashlib.sha256(raw).hexdigest() == "9decb7c5b4d391639ad373aba91b36321573df0f9f3ec59076bbc3369ca38229")
def stock(D):
    i = bisect.bisect_left(SD, D) - 1
    return SPX[i][1] > SPX[i - 1][1], (D - SD[i]).days

def legs(days, t=T0, pairs=PAIRS, need=(), sig=True):
    """t−25・t・t+16(+ need の時刻)がそろう通貨・日。sig=True なら信号 1 つ以上だけ。"""
    out = []
    for D in days:
        su, gap = stock(D)
        for p in pairs:
            a, b, c = S(p, D, t - 25), S(p, D, t), S(p, D, t + 16)
            if a is None or b is None or c is None: continue
            if any(bar(p, D, j) is None for j in need): continue
            up = b > a; n = int(up) + int(su)
            if sig and n == 0 and gap <= 5: continue
            out.append({"D": D, "p": p, "n": n, "up": up, "su": su, "s0": b, "s1": c, "w": c < b, "w05": c < b - 10})
    return out
def add_delay(rows, t=T0):
    for r in rows:
        e, j = S(r["p"], r["D"], t + 1), S(r["p"], r["D"], t + 17)
        r["wd"] = j < e; r["wd05"] = j < e - 10
    return rows
def st(rows, k="w"): return sum(r[k] for r in rows), len(rows)
def pc(w, n): return "  n/a" if not n else "%6.3f%%" % (100 * w / n)
def line(lab, rows, k="w", ex=""):
    w, n = st(rows, k); ds = sorted({r["D"] for r in rows})
    print("  %-40s %s 勝ち %5d / %5d 日数 %4d %s〜%s %s" % (lab, pc(w, n), w, n, len(ds), ds[0] if ds else "-", ds[-1] if ds else "-", ex))
    return w, n
def dayz(rows, k="w"):
    by = collections.defaultdict(list)
    for r in rows: by[r["D"]].append(r[k])
    v = [sum(x) / len(x) for x in by.values()]; n = len(v)
    if n < 2: return n, float("nan"), float("nan"), float("nan")
    m = sum(v) / n; sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1))
    return n, m, sd, (m - BE) / (sd / math.sqrt(n))
H1 = lambda rows: [r for r in rows if r["D"] <= HALF]
H2 = lambda rows: [r for r in rows if r["D"] > HALF]
L12 = lambda rows: [r for r in rows if r["D"] >= R0]
T3 = lambda rows: [r for r in rows if r["p"] in P3]
def margin(w, n, thr): return w - math.ceil(thr * n - 1e-9)      # 線ちょうどに要る勝ち数との差

# ---------- 足の有無 ----------
print("\n[足の有無 3 本]")
for nm, days in (("ゴトー日", GOT), ("ゴトー日でない営業日", NON)):
    A = legs(days, sig=False); c = collections.Counter(r["p"] for r in A); dd = collections.Counter(r["D"] for r in A)
    print(" ", nm, dict(c), "1 通貨以上", len(dd), "4 通貨とも", sum(v == 4 for v in dd.values()), "無い", len(days) - len(dd))
    D5 = legs(days, sig=False, need=(T0 + 1, T0 + 17)); print("    5 本そろう", dict(collections.Counter(r["p"] for r in D5)))
miss = [d for d in GOT if not any(S(p, d, T0) is not None and S(p, d, T0 - 25) is not None and S(p, d, T0 + 16) is not None for p in PAIRS)]
print("  どれも無いゴトー日", len(miss), "うち 12/25", sum((d.month, d.day) == (12, 25) for d in miss), "2026-05〜08", sum(d.year == 2026 for d in miss))

G = add_delay(legs(GOT, need=(T0 + 1, T0 + 17))); G0 = legs(GOT)
assert len(G) == len(G0)
C = legs(NON); Cd = add_delay(legs(NON, need=(T0 + 1, T0 + 17)))
GU = add_delay(legs(GOT, sig=False, need=(T0 + 1, T0 + 17))); CU = legs(NON, sig=False)

print("\n================ 登録の条件 ================")
res = {}
print("[a] 主(中値・定刻・信号 1 つ以上・4 通貨)58.0% 以上が全体・前半・後半")
ok = True; okp = True
for lab, rows in (("全体", G), ("前半", H1(G)), ("後半", H2(G))):
    w, n = line(lab, rows); m = margin(w, n, PASS); ok &= w / n >= PASS; okp &= (w - 2) / n >= PASS
    print("      線との差 %+d 本 / 2 本置き換え %s" % (m, pc(w - 2, n)))
res["a"] = (ok, okp)
print("[b] 0.5 pip 不利・1 分遅れ がそれぞれ 55.0% 以上")
ok = okp = True
for lab, k in (("(i) 0.5 pip 不利", "w05"), ("(ii) 1 分遅れ 09:56→10:12", "wd")):
    w, n = line(lab, G, k); ok &= w / n >= BE; okp &= (w - 2) / n >= BE
    print("      線との差 %+d 本 / 2 本置き換え %s" % (margin(w, n, BE), pc(w - 2, n)))
res["b"] = (ok, okp)
line("(iii) 遅れ + 0.5 pip(参考)", G, "wd05")
for r in G:
    b0, b1 = bar(r["p"], r["D"], T0), bar(r["p"], r["D"], T0 + 16); r["ws"] = b1[2] < b0[0]; r["wbid"] = b1[0] < b0[0]; r["wask"] = b1[2] < b0[2]
    c = bar(r["p"], r["D"], T0 + 15); r["wv"] = None if c is None else (c[1] + c[3]) < r["s0"]
    r["eq"] = None if c is None else (c[1] + c[3]) == r["s1"]
line("(iv) 厳しい側(参考)", G, "ws")
Gv = [r for r in G if r["wv"] is not None]; line("(v) 01:10 の足の終値で判定(参考)", Gv, "wv", "01:10 終値 = 01:11 始値 の本数 %d / %d" % (sum(r["eq"] for r in Gv), len(Gv)))
print("[c] 日単位 z 2.5 以上、直近 12 か月 55.0% 以上")
n, m, sd, z = dayz(G); print("   日数 %d 平均 %.5f sd %.5f z = %.3f" % (n, m, sd, z))
R = L12(G); w, n12 = line("直近 12 か月 ※2026 年 6〜7 月を含まない", R)
print("      線との差 %+d 本 / 2 本置き換え %s / 月ごと(日数,本数,勝ち)" % (margin(w, n12, BE), pc(w - 2, n12)),
      {k: (len({r["D"] for r in R if r["D"].strftime("%Y-%m") == k}), sum(1 for r in R if r["D"].strftime("%Y-%m") == k), sum(r["w"] for r in R if r["D"].strftime("%Y-%m") == k)) for k in sorted({r["D"].strftime("%Y-%m") for r in R})})
res["c"] = (z >= 2.5 and w / n12 >= BE, z >= 2.5 and (w - 2) / n12 >= BE)
print("[d] 55.0% 以上の年が 11 年以上")
yy = {}
for y in range(2012, 2027):
    rows = [r for r in G if r["D"].year == y]; w, n = st(rows); yy[y] = (w, n)
    print("   %d %s %4d/%4d  遅れ %s  3 通貨 %s  3 通貨遅れ %s  0.5pip %s%s" % (y, pc(w, n), w, n, pc(*st(rows, "wd")), pc(*st(T3(rows))), pc(*st(T3(rows), "wd")), pc(*st(rows, "w05")), "  ←2 本置き換えで外れる" if w / n >= BE > (w - 2) / n else ""))
c0 = sum(w / n >= BE for w, n in yy.values()); c2 = sum((w - 2) / n >= BE for w, n in yy.values())
print("   55.0%% 以上の年 %d / 15、2 本置き換え %d / 15、(参考)56.0%% 以上の年 %d" % (c0, c2, sum(w / n >= 0.56 for w, n in yy.values())))
res["d"] = (c0 >= 11, c2 >= 11)
print("[e] ゴトー日でない営業日との差 全体 5.0pt 以上、前半・後半プラス")
ok = okp = True
for lab, f, thr in (("全体", lambda x: x, 5.0), ("前半", H1, 0.0), ("後半", H2, 0.0)):
    w, n = st(f(G)); cw, cn = st(f(C)); d = 100 * (w / n - cw / cn); d2 = 100 * ((w - 2) / n - (cw + 2) / cn)
    good = (d >= thr) if thr else d > 0; good2 = (d2 >= thr) if thr else d2 > 0; ok &= good; okp &= good2
    print("   %s ゴトー日 %s(%d/%d) − 相手 %s(%d/%d) = %+.3fpt / 2 本ずつ置き換え %+.3fpt" % (lab, pc(w, n), w, n, pc(cw, cn), cw, cn, d, d2))
res["e"] = (ok, okp)
w, n = st(GU); cw, cn = st(CU); print("   (参考)条件なし %s(%d/%d) − %s(%d/%d) = %+.2fpt" % (pc(w, n), w, n, pc(cw, cn), cw, cn, 100 * (w / n - cw / cn)))
print("[f] にせの時刻")
main = st(G)[0] / st(G)[1]; ndays = len({r["D"] for r in G}); nbar = len({r["D"] for r in GU})
fk = {}
for grp, ts in (("前", PRE), ("後", POST)):
    vals = []
    for t in ts:
        a = legs(GOT, t=t); b = legs(NON, t=t); w, n = st(a); bw, bn = st(b)
        am = [r for r in a if r["D"].weekday() != 0]
        vals.append((w / n, bw / bn, st(am)[0] / st(am)[1]))
        print("   %s %02d:%02d ゴトー日 %s (%d/%d, %d 日)  相手 %s (%d/%d)  月曜を除く %s" % (grp, t // 60, t % 60, pc(w, n), w, n, len({r["D"] for r in a}), pc(bw, bn), bw, bn, pc(*st(am))))
    v = [x[0] for x in vals]; mu = sum(v) / 15; sd = math.sqrt(sum((x - mu) ** 2 for x in v) / 14)
    for nm_, nd in (("数えた日 %d" % ndays, ndays), ("足のある日 %d" % nbar, nbar)):
        fl = math.sqrt(0.25 / nd); sp = max(sd, fl)
        print("   %s: 平均 %.3f%% sd %.3fpt 下限(%s) %.3fpt → 平均 + 3×ぶれ = %.3f%%  09:55 との差 %+.3fpt" % (grp, 100 * mu, 100 * sd, nm_, 100 * fl, 100 * (mu + 3 * sp), 100 * (main - mu - 3 * sp)))
    print("   %s: 相手の平均 %.3f%%  月曜を除くゴトー日の平均 %.3f%%  最大 %.3f%%" % (grp, 100 * sum(x[1] for x in vals) / 15, 100 * sum(x[2] for x in vals) / 15, 100 * max(v)))
    fk[grp] = (mu, max(sd, math.sqrt(0.25 / ndays)), max(v))
okf = all(main >= fk[g][0] + 3 * fk[g][1] and main > fk[g][2] for g in fk)
res["f"] = (okf, okf)
print("   09:55 = %.3f%%。条件 (f): %s。最も近い線との差 %.2fpt = 勝ち約 %d 本ぶん" % (100 * main, okf, 100 * min(main - fk[g][0] - 3 * fk[g][1] for g in fk), int(min(main - fk[g][0] - 3 * fk[g][1] for g in fk) * len(G))))
print("[h] 3 通貨・定刻 58.0% 以上が全体・前半・後半")
ok = okp = True
for lab, rows in (("全体", T3(G)), ("前半", H1(T3(G))), ("後半", H2(T3(G)))):
    w, n = line(lab, rows); ok &= w / n >= PASS; okp &= (w - 2) / n >= PASS; print("      線との差 %+d 本" % margin(w, n, PASS))
res["h"] = (ok, okp)
print("[r] 3 通貨・遅れ 全体 58.0% 以上、前半・後半 55.0% 以上")
ok = okp = True
for lab, rows, thr in (("全体", T3(G), PASS), ("前半", H1(T3(G)), BE), ("後半", H2(T3(G)), BE)):
    w, n = line(lab, rows, "wd"); ok &= w / n >= thr; okp &= (w - 2) / n >= thr; print("      線との差 %+d 本" % margin(w, n, thr))
res["r"] = (ok, okp)
print("\n[まとめ] 条件: (満たす, 2 本置き換えても満たす)", res)
print("  → (a)〜(f) を全部ぎりぎりでなく満たす:", all(res[k][1] for k in "abcdef"), "/ 門は未読 → 門待ち。(h)(r):", res["h"], res["r"])

print("\n[並べる数字(登録の (vi)(vii) の主なもの)]")
for p in PAIRS: rows = [r for r in G if r["p"] == p]; line(p + " 定刻", rows); line(p + " 遅れ", rows, "wd")
for k, nm_ in (("25", "25 日"), ("eom", "月末"), ("other", "ほか")): rows = [r for r in G if L.gotobi_kind(r["D"]) == k]; line(nm_ + " 定刻", rows); line(nm_ + " 遅れ", rows, "wd")
for k in (2, 1, 0): rows = [r for r in GU if r["n"] == k]; line("信号 %d 定刻" % k, rows); line("信号 %d 遅れ" % k, rows, "wd")
for nm_, a, b in (("2012〜2019", 2012, 2019), ("2020〜2025", 2020, 2025), ("2026", 2026, 2026)):
    rows = [r for r in G if a <= r["D"].year <= b]; line(nm_ + " 定刻", rows); line(nm_ + " 遅れ", rows, "wd"); line(nm_ + " 3 通貨遅れ", T3(rows), "wd")
line("条件なし 定刻", GU); line("条件なし 遅れ", GU, "wd"); line("相手 信号つき", C); line("相手 遅れ", Cd, "wd"); line("相手 条件なし", CU)

print("\n================ あら探し(ここから下は登録の条件の外。合否には使わない) ================")
print("[1] 日単位の z(同じ日の通貨を 1 回と数える)を各行に当てる")
for lab, rows, k in (("主 4 通貨", G, "w"), ("0.5 pip 不利", G, "w05"), ("遅れ 4 通貨", G, "wd"), ("遅れ + 0.5pip", G, "wd05"), ("3 通貨 定刻", T3(G), "w"), ("3 通貨 遅れ", T3(G), "wd"), ("3 通貨 遅れ + 0.5pip", T3(G), "wd05"),
                     ("前半 主", H1(G), "w"), ("後半 主", H2(G), "w"), ("後半 3 通貨遅れ", H2(T3(G)), "wd"), ("直近 12 か月 主", L12(G), "w"), ("直近 12 か月 3 通貨遅れ", L12(T3(G)), "wd"),
                     ("2026 年 主", [r for r in G if r["D"].year == 2026], "w"), ("2026 年 3 通貨遅れ", [r for r in T3(G) if r["D"].year == 2026], "wd"), ("USDJPY だけ 定刻", [r for r in G if r["p"] == "USDJPY"], "w"), ("USDJPY だけ 遅れ", [r for r in G if r["p"] == "USDJPY"], "wd")):
    n, m, sd, z = dayz(rows, k); w, nn = st(rows, k)
    print("   %-24s 本数こみ %s (%d/%d)  日数 %4d 日平均 %.4f z(対 0.550) %+.2f" % (lab, pc(w, nn), w, nn, n, m, z))
print("[2] 時期のかたより")
print("   暦月ごと(全年・主 / 遅れ):", {m: "%s/%s n%d" % (pc(*st([r for r in G if r["D"].month == m])).strip(), pc(*st([r for r in G if r["D"].month == m], "wd")).strip(), sum(1 for r in G if r["D"].month == m)) for m in range(1, 13)})
print("   曜日ごと:", {WD[i]: "%s n%d" % (pc(*st([r for r in G if r["D"].weekday() == i])).strip(), sum(1 for r in G if r["D"].weekday() == i)) for i in range(5)})
lo = min(((st([r for r in G if r["D"].year != y]), y) for y in range(2012, 2027)), key=lambda x: x[0][0] / x[0][1])
print("   1 年抜いた時の最低: %d 年を抜いて %s" % (lo[1], pc(*lo[0])))
ym = collections.defaultdict(lambda: [0, 0])
for r in G: ym[r["D"].strftime("%Y-%m")][0] += r["w"]; ym[r["D"].strftime("%Y-%m")][1] += 1
v = sorted(w / n for w, n in ym.values()); print("   月(年月)ごとの率: 月数 %d、55%% 未満の月 %d、50%% 未満の月 %d、中央 %.1f%%" % (len(v), sum(x < .55 for x in v), sum(x < .5 for x in v), 100 * v[len(v) // 2]))
for lab, f in (("2026-01〜08", lambda r: r["D"].year == 2026 and r["D"].month <= 8), ("2026-09〜12", lambda r: r["D"].year == 2026 and r["D"].month >= 9),
               ("直近 12 か月から 2026-10・11 を除く", lambda r: r["D"] >= R0 and r["D"].strftime("%Y-%m") not in ("2026-10", "2026-11")), ("直近 12 か月から 2026-10 だけ除く", lambda r: r["D"] >= R0 and r["D"].strftime("%Y-%m") != "2026-10"),
               ("直近 24 か月(2024-12-19〜)", lambda r: r["D"] >= dt.date(2024, 12, 19)), ("直近 36 か月(2023-12-19〜)", lambda r: r["D"] >= dt.date(2023, 12, 19))):
    rows = [r for r in G if f(r)]; line(lab + " 主", rows); line(lab + " 遅れ", rows, "wd"); line(lab + " 3 通貨遅れ", T3(rows), "wd")
by = collections.defaultdict(list)
for r in L12(G): by[r["D"]].append(r["w"])
print("   直近 12 か月の日ごと: 全勝 %d 日 / 全敗 %d 日 / まじり %d 日(計 %d 日)" % (sum(all(x) for x in by.values()), sum(not any(x) for x in by.values()), sum(any(x) and not all(x) for x in by.values()), len(by)))
by = collections.defaultdict(list)
for r in G: by[r["D"]].append(r["w"])
print("   全期間の日ごと: 全勝 %d 日 / 全敗 %d 日 / まじり %d 日(計 %d 日)= 4 通貨は同じ日にほぼ同じ向き" % (sum(all(x) for x in by.values()), sum(not any(x) for x in by.values()), sum(any(x) and not all(x) for x in by.values()), len(by)))
print("[3] 建ての遅れ(建て 09:55 + k 分、判定はその 16 分後。信号は定刻のまま。k ごとに足がそろう本だけ)")
for k in (-2, -1, 0, 1, 2, 3, 4, 5):
    rows = []
    for r in G:
        e, j = S(r["p"], r["D"], T0 + k), S(r["p"], r["D"], T0 + k + 16)
        if e is None or j is None: continue
        rows.append({"D": r["D"], "p": r["p"], "w": j < e, "w05": j < e - 10})
    w, n = st(rows); w3, n3 = st(T3(rows)); h2 = st(H2(T3(rows))); l12 = st(L12(T3(rows)))
    print("   k=%+d 4 通貨 %s (%d/%d) 0.5pip 不利 %s | 3 通貨 %s 後半 %s 直近 12 か月 %s (n%d)" % (k, pc(w, n), w, n, pc(*st(rows, "w05")), pc(w3, n3), pc(*h2), pc(*l12), l12[1]))
print("   注: FXCM の足の始値は前の足の終値と同じ(下の [5])なので、「09:55 の始値」は 09:55:00 の直前の値。Deriv の建値は買いの後の次のティック。実際の建ては k=0 と k=1 の間に落ちる。")
print("[4] 台帳がすでに見た形との重なり(同じ建て 09:55、判定だけ変える。同じ本で)")
for jm_, lab in ((10, "10:05"), (15, "10:10(Q153・Q042 の形)"), (16, "10:11(今回)"), (17, "10:12"), (20, "10:15")):
    rows = [dict(r, wj=S(r["p"], r["D"], T0 + jm_) < r["s0"]) for r in G if S(r["p"], r["D"], T0 + jm_) is not None]
    w, n = st(rows, "wj"); same = sum(r["wj"] == r["w"] for r in rows)
    print("   判定 %-22s %s (%d/%d)  今回の勝ち負けと同じ本 %.1f%%" % (lab, pc(w, n), w, n, 100 * same / n))
print("[5] 買値・売値と判定の足")
eq = tot = 0
for p in PAIRS:
    for d in GOT + NON:
        a, b = bar(p, d, T0 + 15), bar(p, d, T0 + 16)
        if a and b: tot += 1; eq += (a[1] == b[0] and a[3] == b[2])
print("   01:10 の足の終値 = 01:11 の足の始値(買値・売値とも)の通貨・日: %d / %d → 参考 (v) は主と同じになり、何も確かめていない" % (eq, tot))
line("買値だけで数える(買値 10:11 < 買値 09:55)", G, "wbid"); line("売値だけで数える", G, "wask"); line("厳しい側 (iv)", G, "ws")
for lab, rows in (("(iv) 前半", H1(G)), ("(iv) 後半", H2(G)), ("(iv) 直近 12 か月", L12(G)), ("(iv) 2026", [r for r in G if r["D"].year == 2026]), ("(iv) 3 通貨", T3(G))): line(lab, rows, "ws")
print("   スプレッド(pip。売値 − 買値)の平均: 09:55 の足の始値 / 10:11 の足の始値 / 相手の日の 09:55")
for nm_, a, b in (("2012〜2015", 2012, 2015), ("2016〜2019", 2016, 2019), ("2020〜2023", 2020, 2023), ("2024〜2025", 2024, 2025), ("2026", 2026, 2026)):
    o = []
    for p in PAIRS:
        e = [bar(p, r["D"], T0) for r in G if r["p"] == p and a <= r["D"].year <= b]; j = [bar(p, r["D"], T0 + 16) for r in G if r["p"] == p and a <= r["D"].year <= b]
        c = [bar(p, r["D"], T0) for r in C if r["p"] == p and a <= r["D"].year <= b]
        o.append("%s %.2f/%.2f/%.2f" % (p, sum(x[2] - x[0] for x in e) / len(e) / 10, sum(x[2] - x[0] for x in j) / len(j) / 10, sum(x[2] - x[0] for x in c) / len(c) / 10))
    print("    ", nm_, " ".join(o))
mv = sorted(abs(r["s1"] - r["s0"]) / 20 for r in G)
print("   09:55 → 10:11 の動き(pip、絶対値): 中央 %.1f、1 pip 未満 %.1f%%、0.5 pip 以内 %.1f%%、3 pip 未満 %.1f%%、同値 %d 本" % (mv[len(mv) // 2], 100 * sum(x < 1 for x in mv) / len(mv), 100 * sum(x <= .5 for x in mv) / len(mv), 100 * sum(x < 3 for x in mv) / len(mv), sum(x == 0 for x in mv)))
print("   勝ちのうち 0.5 pip 以内 %d 本、負けのうち 0.5 pip 以内 %d 本" % (sum(r["w"] and r["s0"] - r["s1"] <= 10 for r in G), sum((not r["w"]) and r["s1"] - r["s0"] <= 10 for r in G)))
for pp in (0.5, 1.0, 1.5):
    k_ = int(pp * 20); w = sum(r["s1"] < r["s0"] - k_ for r in G); w3 = sum(r["s1"] < r["s0"] - k_ for r in T3(G))
    print("   %.1f pip 不利: 4 通貨 %s / 3 通貨 %s / 3 通貨遅れ %s" % (pp, pc(w, len(G)), pc(w3, len(T3(G))), pc(sum(S(r["p"], r["D"], T0 + 17) < S(r["p"], r["D"], T0 + 1) - k_ for r in T3(G)), len(T3(G)))))
print("[6] 欠けた日(P7)")
miss2 = [d for d in miss if (d.month, d.day) != (12, 25)]
print("   12/25 以外で足の無いゴトー日 %d 日。うち直近 12 か月の中 %d 日(2026-05-08〜08-05)" % (len(miss2), sum(d >= R0 for d in miss2)))
for lab, f in (("5〜8 月上旬にあたる月(5・6・7 月)の、足のある年ぜんぶ", lambda r: r["D"].month in (5, 6, 7)), ("5・6・7 月 2021〜2025", lambda r: r["D"].month in (5, 6, 7) and r["D"].year >= 2021), ("2025 年の 5・6・7 月", lambda r: r["D"].month in (5, 6, 7) and r["D"].year == 2025)):
    rows = [r for r in G if f(r)]; line(lab, rows); line("   同 3 通貨遅れ", T3(rows), "wd")
rate = len(G) / len(GU); w, n = st(G); add = round(len(miss2) * 4 * rate); w12, n12 = st(L12(G)); add12 = round(sum(d >= R0 for d in miss2) * 4 * rate)
print("   欠けた %d 日 × 4 通貨 × 信号のある割合 %.3f ≒ %d 本。全部負けと置くと全体 %s、半分勝ちなら %s" % (len(miss2), rate, add, pc(w, n + add), pc(w + add // 2, n + add)))
print("   直近 12 か月: 欠けた 18 日ぶん ≒ %d 本。全部負けなら %s、40%% 勝ちなら %s、50%% 勝ちなら %s。55.0%% を保つのに要る欠けた本の勝率 %.1f%%" % (add12, pc(w12, n12 + add12), pc(w12 + round(.4 * add12), n12 + add12), pc(w12 + add12 // 2, n12 + add12), 100 * (BE * (n12 + add12) - w12) / add12))
print("[7] 分岐が 56.0%(倍率 1.786 の水準)だった場合の同じ条件(参考)")
w, n = st(G)
print("   (a) 線 59.0%%: 全体 %s 前半 %s 後半 %s | (b) 56.0%%: %s・%s | 年 56%% 以上 %d(2 本置き換え %d)| 直近 12 か月 %s | (r) 3 通貨遅れ 線 59.0%%: %s、前半・後半 56.0%%: %s・%s" % (
    pc(w, n), pc(*st(H1(G))), pc(*st(H2(G))), pc(*st(G, "w05")), pc(*st(G, "wd")), sum(a / b >= .56 for a, b in yy.values()), sum((a - 2) / b >= .56 for a, b in yy.values()), pc(*st(L12(G))), pc(*st(T3(G), "wd")), pc(*st(H1(T3(G)), "wd")), pc(*st(H2(T3(G)), "wd"))))
n_, m_, sd_, _ = dayz(G); print("   日単位 z(対 0.560) %.2f、3 通貨遅れの z(対 0.560) %.2f" % ((m_ - .56) / (sd_ / math.sqrt(n_)), (lambda q: (q[1] - .56) / (q[2] / math.sqrt(q[0])))(dayz(T3(G), "wd"))))
print("[8] 逆向き・土台")
line("CALL(10:11 > 09:55。同値は負け)ゴトー日", [dict(r, wc=r["s1"] > r["s0"]) for r in G], "wc")
line("相手の日 信号 2 つ", [r for r in C if r["n"] == 2]); line("ゴトー日 直前に上げた本だけ", [r for r in G if r["up"]]); line("相手の日 直前に上げた本だけ", [r for r in C if r["up"]])
line("ゴトー日 直前に上げていない(株高だけ)", [r for r in G if not r["up"]]); line("相手の日 直前に上げていない(株高だけ)", [r for r in C if not r["up"]])
for y in (2024, 2025, 2026): line("相手の日 %d 年" % y, [r for r in C if r["D"].year == y])
for lab, f in (("2026-01〜04", lambda d: d.year == 2026 and d.month <= 4), ("2026-08〜12", lambda d: d.year == 2026 and d.month >= 8)):
    line("ゴトー日 " + lab, [r for r in G if f(r["D"])]); line("相手の日 " + lab, [r for r in C if f(r["D"])])
print("[9] 受け皿の形(3 通貨・遅れ)の年ごとの 55% 以上の年数:", sum((lambda q: q[0] / q[1] >= BE)(st([r for r in T3(G) if r["D"].year == y], "wd")) for y in range(2012, 2027)), "/ 15、遅れ + 0.5 pip では", sum((lambda q: q[0] / q[1] >= BE)(st([r for r in T3(G) if r["D"].year == y], "wd05")) for y in range(2012, 2027)), "/ 15")
print("    3 通貨・遅れ + 0.5 pip: 全体 %s 前半 %s 後半 %s 直近 12 か月 %s" % (pc(*st(T3(G), "wd05")), pc(*st(H1(T3(G)), "wd05")), pc(*st(H2(T3(G)), "wd05")), pc(*st(L12(T3(G)), "wd05"))))

"""Q217・Q218(Q216 の派生 1 巡目): スポ末(その日 + 2 営業日 = 月の最終営業日。ゴトー日を除く)の仲値の前後。
Q217 = 09:55 → 10:05 の HIGH(Q216 の逆向き)。Q218 = 09:41 → 09:55 の LOW(仲値に向けた下げ)。どちらも 15 分の商品(1.85 倍、分岐 54.05%、合格線 57.05%)。
向きは Q216 の結果を見た後に決めた形なので、通過しても紙上追跡まで。型と合格条件は ideas.csv に先に登録済み。
使い方: python3 -I -B q217_q218_spot_month_end_reverse.py <FXCM(2016〜)> <FXCM(2012〜2016)> <to_live.py のある場所> <キャッシュ json(無ければ作る)>
FXCM の 1 分足の中値(買値と売値の始値の平均)。CHFJPY・CADJPY は USDJPY ÷ USDCHF・USDCAD。同値は負け。同じ日の 5 通貨は 1 回(日ごとの勝率の平均で z)。
"""
import sys, os, csv, gzip, glob, json, math, calendar, datetime as dt, collections
F1, F0, OPS, CACHE = sys.argv[1:5]
sys.dont_write_bytecode = True   # to_live.py のある場所に __pycache__ を作らない(-B を付け忘れても)
sys.path.insert(0, OPS); import to_live as L
BE, PASS, H = 1 / 1.85, 1 / 1.85 + 0.03, dt.date(2021, 11, 30)
SRC = ("USDJPY", "EURJPY", "GBPJPY", "USDCHF", "USDCAD"); CUR = ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")
if os.path.exists(CACHE): X = json.load(open(CACHE))
else:
    X = {}
    for p in SRC:
        m = {}
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz") + glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn, "rt")):
                    if (r[0][11:13] == "00" and r[0][14:16] >= "30") or (r[0][11:13] == "01" and r[0][14:16] <= "10"): m[r[0][:16]] = (float(r[1]) + float(r[5])) / 2
            except Exception: pass
        X[p] = m
    json.dump(X, open(CACHE, "w"))
def px(p, d, hm):
    k = d.strftime("%m/%d/%Y") + " " + hm
    if p in ("CHFJPY", "CADJPY"):
        u = X["USDJPY"].get(k); c = X["USD" + p[:3]].get(k); return u / c if u and c else None
    return X[p].get(k)
def nth(y, m, wd, n): a = dt.date(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (n - 1))
def us_hol(d):   # Q216 と同じ
    y = d.year; s = {nth(y, 1, 0, 3), nth(y, 2, 0, 3), nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)}; m = dt.date(y, 5, 31); s.add(m - dt.timedelta(days=m.weekday()))
    for mm, dd in ((1, 1), (7, 4), (11, 11), (12, 25)) + (((6, 19),) if y >= 2021 else ()):
        x = dt.date(y, mm, dd); s.add(x + dt.timedelta(days=1) if x.weekday() == 6 else x)
    return d in s
both = lambda d: L.is_bizday(d) and not us_hol(d)
def step(d, n):
    s = 1 if n > 0 else -1
    for _ in range(abs(n)):
        d += dt.timedelta(days=s)
        while not both(d): d += dt.timedelta(days=s)
    return d
def month_last(y, m):
    d = dt.date(y, m, calendar.monthrange(y, m)[1])
    while not both(d): d -= dt.timedelta(days=1)
    return d
TALL, CTRL = set(), set()
for y in range(2012, 2027):
    for m in range(1, 13):
        ml = month_last(y, m)
        for d in (ml - dt.timedelta(days=k) for k in range(1, 12)):
            if L.is_bizday(d) and step(d, 2) == ml: TALL.add(d)
        for k in (-1, -3):
            c = step(ml, k)
            if L.is_bizday(c) and c.month == m: CTRL.add(c)
CTRL -= TALL; TG = {d for d in TALL if L.is_gotobi(d)}; TARGET = TALL - TG; CTRL = {d for d in CTRL if not L.is_gotobi(d)}
T = []   # (日, 通貨, 09:55→10:05 の動き pip, 09:41→09:55 の動き pip, 種類)  種類: T = スポ末 / G = スポ末かつゴトー日 / C = 3・1 営業日前 / O = ほかの平日 / X = ほかのゴトー日
d = dt.date(2012, 1, 4)
while d <= dt.date(2026, 12, 18):
    if L.is_bizday(d):
        kind = "T" if d in TARGET else "G" if d in TG else "X" if L.is_gotobi(d) else "C" if d in CTRL else "O"
        for p in CUR:
            a, e, j = px(p, d, "00:41"), px(p, d, "00:55"), px(p, d, "01:05")
            if e and (j or a): T.append((d, p, (j - e) * 100 if j else None, (e - a) * 100 if a else None, kind))   # Q218 は 10:05 の足が無くても数える(検算で直した)
    d += dt.timedelta(days=1)
f = lambda v: "%.1f%%(n%d)" % (100 * sum(v) / len(v), len(v)) if v else "—"
def dayz(ws):   # ws = [(日, 勝ち)]
    g = collections.defaultdict(list)
    for dd, w in ws: g[dd].append(w)
    v = [sum(x) / len(x) for x in g.values()]
    if len(v) < 2: return 0.0, 0.0, len(v)
    m = sum(v) / len(v); sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1)); return m, (m - BE) / (sd / math.sqrt(len(v))) if sd else 0.0, len(v)
def report(title, idx, sign):
    """idx = 動きの列(2 = 09:55→10:05、3 = 09:41→09:55)。sign = +1 なら HIGH、−1 なら LOW。"""
    print("\n================ %s(分岐 54.05%%・合格線 57.05%%)================" % title)
    R = [r for r in T if r[idx] is not None]; win = lambda r, a=0.0: sign * r[idx] > a + 1e-9
    def blk(lab, k):
        g = [r for r in R if r[4] == k]; a = [r for r in g if r[0] <= H]; b = [r for r in g if r[0] > H]; m, z, nd = dayz([(r[0], win(r)) for r in g])
        print("  %s: 全体 %s / 前半 %s / 後半 %s | 日単位 %.1f%%(%d 日)z %+.2f | 0.5 pip 不利 %s" % (lab, f([win(r) for r in g]), f([win(r) for r in a]), f([win(r) for r in b]), 100 * m, nd, z, f([win(r, 0.5) for r in g])))
        return g, a, b
    tg, ta, tb = blk("スポ末(該当日)        ", "T"); cg, ca, cb = blk("同じ月の 3・1 営業日前  ", "C"); og, oa, ob = blk("ゴトー日以外のほかの平日", "O")
    blk("スポ末かつゴトー日(参考)", "G"); blk("ほかのゴトー日(参考)    ", "X")
    r_ = lambda v: sum(win(x) for x in v) / len(v) if v else float("nan"); m, z, nd = dayz([(r[0], win(r)) for r in tg])
    print("  (a) 全体・前半・後半とも 57.05%% 以上か: %s" % all(r_(v) >= PASS for v in (tg, ta, tb)))
    print("  (b) 日単位の z %+.2f(2.5 以上か: %s、2.0〜2.5 は惜しい)" % (z, z >= 2.5))
    yrs = collections.defaultdict(list)
    for r in tg: yrs[r[0].year].append(win(r))
    ok = sum(sum(v) / len(v) > BE for v in yrs.values())
    print("  (c) 年ごと: " + " ".join("%d:%.0f%%(%d)" % (y, 100 * sum(v) / len(v), len(v)) for y, v in sorted(yrs.items())) + " → 分岐超 %d / %d 年(7 割以上か: %s)" % (ok, len(yrs), ok >= 0.7 * len(yrs)))
    l12 = [r for r in tg if r[0] > dt.date(2025, 12, 18)]; print("  (d) 直近 12 か月: %s(54.05%% 以上か: %s)" % (f([win(r) for r in l12]), r_(l12) >= BE))
    print("  (e) 比べる相手との差: 3・1 営業日前 %+.1fpt(前半 %+.1f / 後半 %+.1f)、ほかの平日 %+.1fpt(前半 %+.1f / 後半 %+.1f)→ どちらも 5pt 以上・前後半とも同じ向きか: %s" % (
        100 * (r_(tg) - r_(cg)), 100 * (r_(ta) - r_(ca)), 100 * (r_(tb) - r_(cb)), 100 * (r_(tg) - r_(og)), 100 * (r_(ta) - r_(oa)), 100 * (r_(tb) - r_(ob)),
        r_(tg) - r_(cg) >= 0.05 and r_(tg) - r_(og) >= 0.05 and min(r_(ta) - r_(ca), r_(tb) - r_(cb), r_(ta) - r_(oa), r_(tb) - r_(ob)) > 0))
    print("  (f) 0.5 pip 不利: %s(54.05%% 以上か: %s)" % (f([win(r, 0.5) for r in tg]), sum(win(r, 0.5) for r in tg) / len(tg) >= BE))
    print("  通貨ごと: " + " ".join("%s %s" % (p, f([win(r) for r in tg if r[1] == p])) for p in CUR))
    print("  曜日ごと: " + " ".join("%s %s" % ("月火水木金"[w], f([win(r) for r in tg if r[0].weekday() == w])) for w in range(5)))
    print("  四半期末の月(3・6・9・12 月)%s / ほかの月 %s | 同値(引き分け)の割合 %.1f%%" % (f([win(r) for r in tg if r[0].month % 3 == 0]), f([win(r) for r in tg if r[0].month % 3]), 100 * sum(abs(r[idx]) <= 1e-9 for r in tg) / len(tg)))
    # 日ごとの勝率の差(スポ末 − ほかの平日)の z
    def dm(g):
        q = collections.defaultdict(list)
        for r in g: q[r[0]].append(win(r))
        v = [sum(x) / len(x) for x in q.values()]; mm = sum(v) / len(v); return mm, sum((x - mm) ** 2 for x in v) / (len(v) - 1) / len(v)
    (m1, v1), (m2, v2) = dm(tg), dm(og); print("  スポ末 − ほかの平日(日単位): %+.1fpt、差の z %+.2f" % (100 * (m1 - m2), (m1 - m2) / math.sqrt(v1 + v2)))
print("日数: スポ末 %d(うちゴトー日と重なる %d → 除いて %d)/ 3・1 営業日前 %d" % (len(TALL), len(TG), len(TARGET), len(CTRL)))
report("Q217: スポ末の 09:55 → 10:05 の HIGH", 2, +1)
report("Q218: スポ末の 09:41 → 09:55 の LOW", 3, -1)

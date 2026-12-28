"""Q216: 直物の受け渡し日が月の最終営業日になる日(いわゆるスポ末 = 月末の 2 営業日前)の、仲値の後の反落。
USDJPY・EURJPY・GBPJPY・CHFJPY・CADJPY、09:55 JST の LOW → 10:05(15 分の商品の 09:50 開場の枠、1.85 倍、分岐 54.05%、合格線 57.05%)。暦だけ・値動きの条件なし。
型と合格条件は ideas.csv に先に登録済み。ゴトー日に当たる日は除く(本番の仲値で既に買っている)。
使い方: python3 -I -B q216_spot_month_end_nakane.py <FXCM(2016〜)> <FXCM(2012〜2016)> <to_live.py のある場所> <キャッシュ json(無ければ作る)> [該当日の一覧の出力先 json]
FXCM の 1 分足の中値(買値と売値の始値の平均)。CHFJPY・CADJPY は USDJPY ÷ USDCHF・USDCAD。同値は負け。同じ日の 5 通貨は 1 回と数える(日ごとの勝率の平均で z)。
"""
import sys, os, csv, gzip, glob, json, math, calendar, datetime as dt, collections
F1, F0, OPS, CACHE = sys.argv[1:5]; OUT = sys.argv[5] if len(sys.argv) > 5 else None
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
                    if r[0][11:16] in ("00:30", "00:55", "01:05"): m[r[0][:16]] = (float(r[1]) + float(r[5])) / 2
            except Exception: pass
        X[p] = m
    json.dump(X, open(CACHE, "w"))
def px(p, d, hm):
    k = d.strftime("%m/%d/%Y") + " " + hm
    if p in ("CHFJPY", "CADJPY"):
        u = X["USDJPY"].get(k); c = X["USD" + p[:3]].get(k); return u / c if u and c else None
    return X[p].get(k)
# ---------- 暦 ----------
def nth(y, m, wd, n): a = dt.date(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (n - 1))
def us_hol(d):
    """米国の銀行休業日(連邦準備銀行の暦)。日曜に当たる日は月曜に振り替え。土曜に当たる日は振り替えなし。"""
    y = d.year; s = {nth(y, 1, 0, 3), nth(y, 2, 0, 3), nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)}; m = dt.date(y, 5, 31); s.add(m - dt.timedelta(days=m.weekday()))
    for mm, dd in ((1, 1), (7, 4), (11, 11), (12, 25)) + (((6, 19),) if y >= 2021 else ()):
        x = dt.date(y, mm, dd); s.add(x + dt.timedelta(days=1) if x.weekday() == 6 else x)
    return d in s
both = lambda d: L.is_bizday(d) and not us_hol(d)                      # 日本・米国とも営業
def step(d, n):                                                         # 両方が営業の日を n 日ぶん進む(n < 0 は戻る)
    s = 1 if n > 0 else -1
    for _ in range(abs(n)):
        d += dt.timedelta(days=s)
        while not both(d): d += dt.timedelta(days=s)
    return d
def month_last(y, m):
    d = dt.date(y, m, calendar.monthrange(y, m)[1])
    while not both(d): d -= dt.timedelta(days=1)
    return d
TARGET, CTRL = {}, set()
for y in range(2012, 2027):
    for m in range(1, 13):
        ml = month_last(y, m)
        for d in (ml - dt.timedelta(days=k) for k in range(1, 12)):
            if L.is_bizday(d) and step(d, 2) == ml: TARGET[d] = ml       # その日 + 2 営業日 = 月の最終営業日
        for k in (-1, -3):
            c = step(ml, k)
            if L.is_bizday(c) and c.month == m: CTRL.add(c)
CTRL -= set(TARGET); n_all = len(TARGET)
TARGET = {d: s for d, s in TARGET.items() if not L.is_gotobi(d)}; CTRL = {d for d in CTRL if not L.is_gotobi(d)}
days = sorted(TARGET); print("該当日(スポ末): 全部で %d 日、ゴトー日を除いて %d 日(%s〜%s)。曜日: %s" % (n_all, len(days), days[0], days[-1], " ".join("%s %d" % ("月火水木金"[w], sum(d.weekday() == w for d in days)) for w in range(5))))
print("  例(日付・曜日・受け渡し日):", " / ".join("%s(%s)→%s" % (d, "月火水木金"[d.weekday()], TARGET[d]) for d in days[-8:]))
if OUT: json.dump([[str(d), "月火水木金"[d.weekday()], str(TARGET[d])] for d in days], open(OUT, "w"), ensure_ascii=False)
# ---------- 取引 ----------
T = []   # (日, 通貨, 中値の動き pip, 09:30→09:55 の上げ bp, 種類)
d = dt.date(2012, 1, 4)
while d <= dt.date(2026, 12, 18):
    if L.is_bizday(d) and not L.is_gotobi(d):
        kind = "T" if d in TARGET else ("C" if d in CTRL else "O")
        for p in CUR:
            q, e, j = px(p, d, "00:30"), px(p, d, "00:55"), px(p, d, "01:05")
            if e and j: T.append((d, p, (j - e) * 100, (e / q - 1) * 1e4 if q else None, kind))
    d += dt.timedelta(days=1)
win = lambda r, a=0.0: r[2] < -a - 1e-9
f = lambda v: "%.1f%%(n%d)" % (100 * sum(v) / len(v), len(v)) if v else "—"
def dayz(rows, a=0.0):
    g = collections.defaultdict(list)
    for r in rows: g[r[0]].append(win(r, a))
    v = [sum(x) / len(x) for x in g.values()]
    if len(v) < 2: return 0.0, 0.0, len(v)
    m = sum(v) / len(v); sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1)); return m, (m - BE) / (sd / math.sqrt(len(v))) if sd else 0.0, len(v)
def block(lab, rows):
    a = [r for r in rows if r[0] <= H]; b = [r for r in rows if r[0] > H]; m, z, nd = dayz(rows)
    print("  %s: 全体 %s / 前半 %s / 後半 %s | 日単位 %.1f%%(%d 日)z %+.2f | 0.5 pip 不利 %s" % (lab, f([win(r) for r in rows]), f([win(r) for r in a]), f([win(r) for r in b]), 100 * m, nd, z, f([win(r, 0.5) for r in rows])))
    return rows, a, b
print("\n09:55 → 10:05 の LOW(中値、同値は負け)。分岐 54.05%・合格線 57.05%")
tg, ta, tb = block("スポ末(該当日)        ", [r for r in T if r[4] == "T"])
cg, ca, cb = block("同じ月の 3・1 営業日前  ", [r for r in T if r[4] == "C"])
og, oa, ob = block("ゴトー日以外のほかの平日", [r for r in T if r[4] == "O"])
r_ = lambda v: sum(win(x) for x in v) / len(v) if v else float("nan")
m, z, nd = dayz(tg)
print("  (a) 全体・前半・後半とも 57.05%% 以上か: %s" % all(r_(v) >= PASS for v in (tg, ta, tb)))
print("  (b) 日単位の z %+.2f(2.5 以上か: %s、2.0〜2.5 は惜しい)" % (z, z >= 2.5))
yrs = collections.defaultdict(list)
for r in tg: yrs[r[0].year].append(win(r))
ok = sum(sum(v) / len(v) > BE for v in yrs.values())
print("  (c) 年ごと: " + " ".join("%d:%.0f%%(%d)" % (y, 100 * sum(v) / len(v), len(v)) for y, v in sorted(yrs.items())) + " → 分岐超 %d / %d 年(7 割以上か: %s)" % (ok, len(yrs), ok >= 0.7 * len(yrs)))
l12 = [r for r in tg if r[0] > dt.date(2025, 12, 18)]
print("  (d) 直近 12 か月: %s(54.05%% 以上か: %s)" % (f([win(r) for r in l12]), r_(l12) >= BE))
print("  (e) 比べる相手との差: 3・1 営業日前 %+.1fpt(前半 %+.1f / 後半 %+.1f)、ほかの平日 %+.1fpt(前半 %+.1f / 後半 %+.1f)→ どちらも 5pt 以上・前後半とも同じ向きか: %s" % (
    100 * (r_(tg) - r_(cg)), 100 * (r_(ta) - r_(ca)), 100 * (r_(tb) - r_(cb)), 100 * (r_(tg) - r_(og)), 100 * (r_(ta) - r_(oa)), 100 * (r_(tb) - r_(ob)),
    r_(tg) - r_(cg) >= 0.05 and r_(tg) - r_(og) >= 0.05 and min(r_(ta) - r_(ca), r_(tb) - r_(cb), r_(ta) - r_(oa), r_(tb) - r_(ob)) > 0))
ru = lambda rows: sum(r[3] for r in rows if r[3] is not None) / max(1, sum(r[3] is not None for r in rows))
print("  (f) 09:30 → 09:55 の平均の上げ(bp): スポ末 %+.2f / 3・1 営業日前 %+.2f / ほかの平日 %+.2f → スポ末がいちばん大きいか: %s" % (ru(tg), ru(cg), ru(og), ru(tg) > max(ru(cg), ru(og))))
print("  通貨ごと(スポ末): " + " ".join("%s %s" % (p, f([win(r) for r in tg if r[1] == p])) for p in CUR))
print("  USDJPY だけ: スポ末 %s / 3・1 営業日前 %s / ほかの平日 %s" % (f([win(r) for r in tg if r[1] == "USDJPY"]), f([win(r) for r in cg if r[1] == "USDJPY"]), f([win(r) for r in og if r[1] == "USDJPY"])))
print("  曜日ごと(スポ末): " + " ".join("%s %s" % ("月火水木金"[w], f([win(r) for r in tg if r[0].weekday() == w])) for w in range(5)))
got = {r[0] for r in tg}; print("  値のある該当日 %d / %d 日(欠け %d 日: %s)" % (len(got), len(days), len(days) - len(got), " ".join(str(d) for d in days if d not in got)[:200]))

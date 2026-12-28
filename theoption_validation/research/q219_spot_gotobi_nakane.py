"""Q219(Q217 の派生 2 巡目): 直物の受け渡し日が、月末以外のゴトー日(5・10・15・20・25 日)になる日の 09:55 → 10:05 の HIGH。
15 分の商品(1.85 倍、分岐 54.05%、合格線 57.05%)。その日自体がゴトー日の日・スポ末の日は除く。暦だけ・条件なし。型と合格条件は ideas.csv に先に登録済み。
使い方: python3 -I -B q219_spot_gotobi_nakane.py <to_live.py のある場所> <q217 のキャッシュ json>
"""
import sys, json, math, calendar, datetime as dt, collections
OPS, CACHE = sys.argv[1:3]
sys.dont_write_bytecode = True   # to_live.py のある場所に __pycache__ を作らない(-B を付け忘れても)
sys.path.insert(0, OPS); import to_live as L
BE, PASS, H = 1 / 1.85, 1 / 1.85 + 0.03, dt.date(2021, 11, 30); X = json.load(open(CACHE)); CUR = ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")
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
SPO = set()
for y in range(2012, 2028):
    for m in range(1, 13):
        ml = month_last(y, m)
        for d in (ml - dt.timedelta(days=k) for k in range(1, 12)):
            if L.is_bizday(d) and step(d, 2) == ml: SPO.add(d)
T = []; kinds = collections.Counter(); d = dt.date(2012, 1, 4)
while d <= dt.date(2026, 12, 18):
    if L.is_bizday(d) and not L.is_gotobi(d) and d not in SPO:
        s = step(d, 2); k = L.gotobi_kind(s) if L.is_gotobi(s) else None; kind = "T" if k in ("25", "other") else "O"; kinds[(kind, k)] += 1
        for p in CUR:
            e, j = px(p, d, "00:55"), px(p, d, "01:05")
            if e and j: T.append((d, p, (j - e) * 100, kind, k))
    d += dt.timedelta(days=1)
print("日数(ゴトー日・スポ末を除く平日): 受け渡しがゴトー日 = %d(うち 25 日 %d)/ そのほか %d(うち受け渡しが月末のゴトー日だがスポ末でない %d)" % (kinds[("T", "25")] + kinds[("T", "other")], kinds[("T", "25")], sum(v for (a, b), v in kinds.items() if a == "O"), kinds[("O", "eom")]))
win = lambda r, a=0.0: r[2] > a + 1e-9; f = lambda v: "%.1f%%(n%d)" % (100 * sum(v) / len(v), len(v)) if v else "—"; r_ = lambda v: sum(win(x) for x in v) / len(v) if v else float("nan")
def dm(g):
    q = collections.defaultdict(list)
    for r in g: q[r[0]].append(win(r))
    v = [sum(x) / len(x) for x in q.values()]; m = sum(v) / len(v); return m, sum((x - m) ** 2 for x in v) / (len(v) - 1) / len(v), len(v)
def blk(lab, g):
    a = [r for r in g if r[0] <= H]; b = [r for r in g if r[0] > H]; m, v, nd = dm(g)
    print("  %s: 全体 %s / 前半 %s / 後半 %s | 日単位 %.1f%%(%d 日)z %+.2f | 0.5 pip 不利 %s" % (lab, f([win(r) for r in g]), f([win(r) for r in a]), f([win(r) for r in b]), 100 * m, nd, (m - BE) / math.sqrt(v), f([win(r, 0.5) for r in g]))); return g, a, b
print("09:55 → 10:05 の HIGH(中値、同値は負け)。分岐 54.05%・合格線 57.05%")
tg, ta, tb = blk("受け渡しがゴトー日の日(5・10・15・20・25)", [r for r in T if r[3] == "T"]); og, oa, ob = blk("そのほかの平日                          ", [r for r in T if r[3] == "O"])
blk("  うち受け渡しが 25 日                   ", [r for r in T if r[4] == "25"])
m, v, nd = dm(tg); z = (m - BE) / math.sqrt(v); (m2, v2, _) = dm(og)
print("  (a) 全体・前半・後半とも 57.05%% 以上か: %s / (b) 日単位の z %+.2f(2.5 以上か: %s)" % (all(r_(x) >= PASS for x in (tg, ta, tb)), z, z >= 2.5))
yrs = collections.defaultdict(list)
for r in tg: yrs[r[0].year].append(win(r))
ok = sum(sum(x) / len(x) > BE for x in yrs.values()); print("  (c) 年ごと: " + " ".join("%d:%.0f%%" % (y, 100 * sum(x) / len(x)) for y, x in sorted(yrs.items())) + " → 分岐超 %d / %d 年" % (ok, len(yrs)))
l12 = [r for r in tg if r[0] > dt.date(2025, 12, 18)]; print("  (d) 直近 12 か月: %s" % f([win(r) for r in l12]))
print("  (e) そのほかの平日との差: %+.1fpt(前半 %+.1f / 後半 %+.1f)、日単位の差の z %+.2f → 5pt 以上か: %s" % (100 * (r_(tg) - r_(og)), 100 * (r_(ta) - r_(oa)), 100 * (r_(tb) - r_(ob)), (m - m2) / math.sqrt(v + v2), r_(tg) - r_(og) >= 0.05))
print("  (f) 0.5 pip 不利: %s" % f([win(r, 0.5) for r in tg]))
print("  参考: LOW の勝率 受け渡しがゴトー日 %s / そのほか %s" % (f([r[2] < -1e-9 for r in tg]), f([r[2] < -1e-9 for r in og])))

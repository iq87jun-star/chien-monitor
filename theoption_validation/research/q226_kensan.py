#!/usr/bin/env python3
"""Q226 の検算(突き合わせ役が、登録文面だけから作り直した 3 本目)。手順 0 だけ。勝ち負け・建値・判定の値は一切読まない。

使い方(research フォルダーから):
  python3 -I -B q226_kensan.py <HistData の zip の置き場> data calendars/policy_rates.json <本体の出力フォルダー>
本体と違う作り方:
  時計 = zoneinfo の New York / London から NY 17:00 の表示時刻を出す。受け渡し日 = 通貨ごとに 2 営業日を数えて遅いほう(ペソ)。東京の休みは、門の中の年の日付を 1 日ずつ書いた一覧。
  メキシコと米国の休み・金利は登録の表をそのまま使う(決まりからの作り直しは本体の側)。順位和は組の数え上げ。
見るもの: (1) 時計: 週の最後の足が NY 17:00 の何分前か(夏時間のずれる週を分けて)、(2) 手順 0 の数字と本体の夜ごとの表との一致、(3) 抜き取りの夜の生の足。
"""
import sys, csv, json, os, zipfile, bisect, random, collections
from datetime import date, datetime, timedelta as td
from zoneinfo import ZoneInfo
from fractions import Fraction as F
import numpy as np
RAW, DATA, POL, OUT = sys.argv[1:5]
NY, LO, UTC = ZoneInfo("America/New_York"), ZoneInfo("Europe/London"), ZoneInfo("UTC")
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig", newline="")))
hol = lambda n: {r["date"] for r in rd(os.path.join(DATA, "q226_" + n))}
MX, US = hol("mx_bank_holidays_2010_2026.csv"), hol("us_fed_holidays_2010_2026.csv")
JP = set("""2018-07-16 2018-09-17 2018-09-24 2018-10-08 2018-11-23 2018-12-24 2018-12-31 2019-01-01 2019-01-02 2019-01-03 2019-01-14 2019-02-11 2019-03-21 2019-04-29 2019-04-30 2019-05-01
2019-05-02 2019-05-03 2019-05-06 2019-07-15 2019-08-12 2019-09-16 2019-09-23 2019-10-14 2019-10-22 2019-11-04 2022-08-11 2022-09-19 2022-09-23 2022-10-10 2022-11-03 2022-11-23 2023-01-02 2023-01-03
2023-01-09 2023-02-23 2023-03-21 2023-05-03 2023-05-04 2023-05-05 2023-07-17 2023-08-11 2023-09-18 2023-10-09 2023-11-03 2023-11-23 2024-01-01 2024-01-02 2024-01-03 2024-01-08 2024-02-12 2024-02-23
2024-03-20 2024-04-29 2024-05-03 2024-05-06 2024-07-15 2024-08-12 2024-09-16 2024-09-23 2024-10-14 2024-11-04 2024-12-31 2025-01-01 2025-01-02 2025-01-03 2025-01-13 2025-02-11 2025-02-24 2025-03-20
2025-04-29 2025-05-05 2025-05-06 2025-07-21 2025-08-11 2025-09-15 2025-09-23 2025-10-13 2025-11-03 2025-11-24 2025-12-31""".split())
op = lambda d, h: d.weekday() < 5 and str(d) not in h
def plus(d, h, k):
    while k: d += td(1); k -= op(d, h)
    return d
def up(d, *hs):
    while not all(op(d, h) for h in hs): d += td(1)
    return d
spot = {"USDMXN": lambda t: up(max(plus(t, MX, 2), plus(t, US, 2)), MX, US), "USDJPY": lambda t: up(plus(t, JP, 1) + td(1), JP, US)}
PR = json.load(open(os.path.join(DATA, "q226_policy_rates_mxn_usd.json"))); PR["JPY"] = json.load(open(POL))["JPY"]
def rate(c, d):
    i = bisect.bisect_right([x[0] for x in PR[c]], str(d)); return F(str(PR[c][i - 1][1])) if i else F(1, 10)   # 日銀の表の始まりより前は 0.1(門の外)
def label(d):          # NY の日付 d の NY 17:00 の、HistData の表示時刻
    u = datetime(d.year, d.month, d.day, 17, tzinfo=NY).astimezone(UTC); z = NY if d.year < 2019 else LO
    summer = datetime(d.year, d.month, d.day, 12, tzinfo=UTC).astimezone(z).dst() != td(0)
    return (u - td(hours=4 if summer else 5)).replace(tzinfo=None)
def bars(p):
    m = {}
    for y in range(2010, 2026):
        with zipfile.ZipFile(os.path.join(RAW, f"{p}_{y}.zip")) as z, z.open(f"DAT_ASCII_{p}_M1_{y}.csv") as f:
            for ln in f: m.setdefault(ln[:13].decode(), ln.strip().decode())
    return m
key = lambda t: t.strftime("%Y%m%d %H%M")
def lastbar(m, P, a, b): return next((m[k] for k in (key(P + td(minutes=i)) for i in range(b, a - 1, -1)) if k in m), None)
def zval(a, b):        # 順位和の z(組の数え上げ。a, b は分数のまま並べた順位)
    o = {v: i for i, v in enumerate(sorted(set(a) | set(b)))}; x = np.array([o[v] for v in a]); y = np.sort([o[v] for v in b])
    U = (np.searchsorted(y, x, "left") + np.searchsorted(y, x, "right")).sum() / 2; k, l = len(a), len(b)
    return (U - k * l / 2) / (k * l * (k + l + 1) / 12) ** .5
def med(v): v = sorted(v); k = len(v); return (v[(k - 1) // 2] + v[k // 2]) / 2
D0, D1, H2 = date(2010, 11, 15), date(2025, 12, 12), date(2018, 6, 1)
DAYS = [D0 + td(i) for i in range((D1 - D0).days + 1)]
main = {"USDMXN": {r["ny_date"]: r for r in rd(os.path.join(OUT, "q226_nights.csv"))}, "USDJPY": {r["ny_date"]: r for r in rd(os.path.join(OUT, "q226_usdjpy_step0_nights.csv"))}}
RESM = json.load(open(os.path.join(OUT, "q226_result.json"), encoding="utf-8")); bad = 0
for p in ("USDMXN", "USDJPY"):
    m = bars(p); print("==", p, "足", len(m))
    # (1) 時計: 金曜の最後の足は NY 17:00 の少し前のはず。夏時間のずれる週(表示 16:00)も同じになるか
    c = collections.defaultdict(list)
    for d in DAYS:
        if d.weekday() == 4:
            P = label(d); k = next((i for i in range(180, -180, -1) if key(P + td(minutes=i)) in m), None)
            c["2010〜11年" if d.year < 2012 else "2012〜18年" if d.year < 2019 else "2019年〜・表示17:00" if P.hour == 17 else "2019年〜・表示16:00"].append((k, str(d)))
    for t, v in sorted(c.items()):
        w = [x[0] for x in v if x[0] is not None]; q = collections.Counter("-1〜-15分" if -15 <= x < 0 else "0分以後" if x >= 0 else "-16分より前" for x in w)
        print(f"  時計 {t}: 金曜 {len(v)}(足なし {len(v) - len(w)}) 最後の足 − NY17:00 の中央値 {med(w)} 分 {dict(q)} 0 分以後の日 {[x for x in v if x[0] is not None and x[0] >= 0][:6]}")
    # (2) 手順 0
    g3, g1, seen, yr = [], [], set(), 360 if p == "USDMXN" else 365
    for d in DAYS:
        if d.weekday() > 3 or str(d)[5:] >= "12-23" or str(d)[5:] <= "01-03": continue
        gap = rate("MXN", d) - rate("USD", d) if p == "USDMXN" else rate("USD", d) - rate("JPY", d)
        if gap < 2: continue
        n = (spot[p](d + td(1)) - spot[p](d)).days; r = main[p][str(d)]; bad += int(r["n"]) != n
        P = label(d); a, b = lastbar(m, P, -15, -6), lastbar(m, P, 45, 59)
        q = None if not (a and b) else (F(b.split(";")[4]) - F(a.split(";")[4])) / (gap / 100 * F(a.split(";")[4]) / yr)
        bad += (q is None) != (r["q"] == "") or (q is not None and abs(float(q) - float(r["q"])) > 6e-7)
        for x, col in ((a, "step0_pre_bar" if p == "USDMXN" else "pre_bar"), (b, "step0_post_bar" if p == "USDMXN" else "post_bar")): bad += (x[9:11] + ":" + x[11:13] if x else "") != r[col]
        if q is None or not (n >= 3 or n == 1 and d.weekday() != 2): continue
        assert d not in seen; seen.add(d); (g3 if n >= 3 else g1).append((d, n, q, P, gap, a, b))
    Q3, Q1 = [x[2] for x in g3], [x[2] for x in g1]; m1 = med(Q1); s = RESM["step0"][p]
    mine = dict(N3=len(Q3), N1=len(Q1), m3=med(Q3), m1=m1, R=med([(x[2] - m1) / (x[1] - 1) for x in g3]), z=zval(Q3, Q1), q_zero=sum(x == 0 for x in Q3 + Q1))
    if p == "USDMXN":
        mine["z_star"] = zval([x[2] - (x[1] - 1) for x in g3], Q1)
        for h, f in (("前半", lambda d: d < H2), ("後半", lambda d: d >= H2)):
            u, v = [x[2] for x in g3 if f(x[0])], [x[2] for x in g1 if f(x[0])]
            print(f"  {h} {len(u)}・{len(v)} 中央値 {float(med(u)):.6f} > {float(med(v)):.6f} {med(u) > med(v)}"); bad += abs(float(med(u)) - s[h]["m3"]) + abs(float(med(v)) - s[h]["m1"]) > 1e-9
    for k, v in mine.items(): e = abs(float(v) - s[k]); bad += e > 1e-9; print(f"  {k} 検算 {float(v):.6f} 本体 {s[k]:.6f}")
    # (3) 抜き取り: 端の夜・夏時間のずれる週・切り替えの前後・乱数
    al = {x[0]: x for x in g3 + g1}; rnd = random.Random(20261228)
    pick = {g3[0][0], g3[-1][0]} | set(rnd.sample([x for x in al if al[x][3].hour == 16], 5 if p == "USDMXN" else 3)) | set(rnd.sample(sorted(al), 9 if p == "USDMXN" else 4))
    for d in (date(2018, 3, 14), date(2019, 3, 13), date(2019, 4, 3), date(2024, 10, 30), date(2025, 11, 5)):
        if d in al: pick.add(d)
    for d in sorted(pick):
        _, n, q, P, gap, a, b = al[d]; around = "".join("#" if key(P + td(minutes=i)) in m else "." for i in range(-15, 60))
        print(f"  {d} n={n} 金利差={float(gap):.2f} P表示={P:%H:%M} 前={a[9:13]} {a.split(';')[4]} 後={b[9:13]} {b.split(';')[4]} q={float(q):.6f} 本体={main[p][str(d)]['q']}\n     足の有無(P-15〜P+59) {around}")
    del m
print("食い違いの数:", bad); sys.exit(1 if bad else 0)

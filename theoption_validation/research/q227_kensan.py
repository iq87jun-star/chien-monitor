#!/usr/bin/env python3
"""Q227 の検算(q227_usdmxn_deriv_roll.py を読み込まない、別の書き方の 3 本目)と、あら探し。

使い方: python3 -I -B q227_kensan.py <足のフォルダ> <research フォルダ> <q227_*.csv と q227_result.json のあるフォルダ>
作り方の違い: 休みは手で打った一覧。受け渡し日は「両方とも営業の日」の並びから番号で引く。NY 17:00 は時差の表(America/New_York)から。
  段差は 10 進の値から整数の分子・分母で作り、z は順位和ではなく組どうしの総当たりの勝ち数(U)から出す。
建値・判定の値・勝ち負けは、登録の「中止」の決まりにより計算も表示もしない(手順 0 の足だけを読む)。
"""
import sys, gzip, json, csv, hashlib, bisect, math, pathlib, statistics as st
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction
from zoneinfo import ZoneInfo

SRC, RS, OUT = map(pathlib.Path, sys.argv[1:4])
NY = ZoneInfo("America/New_York")
S = lambda t: {date.fromisoformat(x) for x in t.split()}
MXH = S("2025-12-25 2026-01-01 2026-02-02 2026-03-16 2026-04-02 2026-04-03 2026-05-01 2026-09-16 2026-11-02 2026-11-16 2026-12-25 2027-01-01")
USH = S("2025-12-25 2026-01-01 2026-01-19 2026-02-16 2026-05-25 2026-06-19 2026-09-07 2026-10-12 2026-11-11 2026-11-26 2026-12-25 2027-01-01 2027-01-18")
JPH = S("2025-12-31 2026-01-01 2026-01-02 2026-01-12 2026-02-11 2026-02-23 2026-03-20 2026-04-29 2026-05-04 2026-05-05 2026-05-06 2026-07-20 2026-08-11 "
        "2026-09-21 2026-09-22 2026-09-23 2026-10-12 2026-11-03 2026-11-23 2026-12-31 2027-01-01 2027-01-11")
WK = [d for d in (date(2025, 12, 26) + timedelta(i) for i in range(395)) if d.weekday() < 5]
MU = [d for d in WK if d not in MXH | USH]
J = [d for d in WK if d not in JPH]
JU = [d for d in J if d not in USH]
nxt = lambda L, d: L[bisect.bisect_right(L, d)]
V_MXN = lambda d: MU[bisect.bisect_right(MU, d) + 1]
V_JPY = lambda d: nxt(JU, nxt(J, d))
# 金利差は文面の一覧を手で打ったもの(ファイルの金利の表は使わない)
GAP_MXN = [("2025-12-29", "3.25"), ("2026-03-27", "3.00"), ("2026-05-08", "2.75"), ("2026-09-17", "2.50"), ("2026-11-06", "2.25"), ("2026-12-10", "2.00")]
gmx = lambda d: Fraction([v for s, v in GAP_MXN if s <= str(d)][-1])
PR = json.loads((RS / "calendars/policy_rates.json").read_text())
at = lambda c, d: Fraction(str([v for s, v in PR[c] if s <= str(d)][-1]))
bad = []


def check(name, ok):
    """1 項目の結果を出し、合わなければ覚えておく"""
    print(("一致  " if ok else "違う  ") + name)
    if not ok:
        bad.append(name)


def read(sym, want):
    """指紋と一覧を確かめ、足の形の数と、要る時刻の終値だけを返す"""
    man = {l.split()[1]: l.split() for l in (RS / f"data/q227_deriv_files_manifest_{sym}.txt").read_text().splitlines() if l.strip()}
    h, okm, close, minutes, order, copy, pairs, prev = hashlib.sha256(), True, {}, set(), True, 0, 0, None
    dup = shape = 0
    for p in sorted((SRC / sym).iterdir(), key=lambda q: q.name):
        b = p.read_bytes()
        x = hashlib.sha256(b).hexdigest()
        h.update(f"{x} {p.name}\n".encode())
        okm &= man.pop(p.name, None) == [x, p.name, str(len(b))]
        if p.name.endswith(".none"):
            continue
        for k in json.loads(gzip.decompress(b), parse_float=Decimal, parse_int=Decimal):
            e = int(k["epoch"])
            dup += e in minutes
            minutes.add(e)
            order &= prev is None or e > prev[0]
            shape += e % 60 != 0 or datetime.fromtimestamp(e, timezone.utc).date().isoformat() != p.name[:10] or not k["low"] <= min(k["open"], k["close"]) <= max(k["open"], k["close"]) <= k["high"]
            if prev and e - prev[0] == 60:
                pairs += 1
                copy += k["open"] == prev[1]
            prev = (e, k["close"])
            if e in want:
                close[e] = Decimal(k["close"])
    return h.hexdigest()[:16], okm and not man, minutes, close, dup, shape, order, copy / pairs


utc = lambda d, h, m: int(datetime(d.year, d.month, d.day, h, m, tzinfo=NY).timestamp())
ye = lambda d: str(d)[5:] >= "12-23" or str(d)[5:] <= "01-03"
DAYS = [d for d in WK if date(2025, 12, 29) <= d <= date(2026, 12, 24)]
tab = {r["ny_date"]: r for r in csv.DictReader(open(RS / "data/q227_usdmxn_roll_n_2025-12-29_2026-12-24.csv", encoding="utf-8-sig"))}
night = {(r["pair"], r["ny_date"]): r for r in csv.DictReader(open(OUT / "q227_step0_nights.csv", encoding="utf-8"))}
res = json.loads((OUT / "q227_result.json").read_text(encoding="utf-8"))
CFG = {"frxUSDMXN": (V_MXN, "n", "group", ("ア", "イ"), "2b9e474c5b782389", 1, 360, gmx),
       "frxUSDJPY": (V_JPY, "jpy_n", "jpy_group", ("J3", "J1"), "376834de2f37dcd0", -1, 365, lambda d: at("USD", d) - at("JPY", d))}
SPOT = S("2026-01-07 2026-02-11 2026-03-05 2026-03-09 2026-03-11 2026-03-18 2026-03-25 2026-03-30 2026-06-16 2026-07-01 2026-09-16 2026-10-26 2026-10-28 2026-11-02 2026-11-04 2026-11-11 2026-11-24 2026-12-22")
mins = {}
for sym, (V, nc, gc, (g3, g1), fp, sg, yr, gap) in CFG.items():
    print("==", sym)
    f, okm, minutes, C, dup, shape, order, cp = read(sym, {utc(d, 16, 59) for d in DAYS} | {utc(d, 17, 4) for d in DAYS})
    mins[sym] = minutes
    check(f"指紋 {f}", f == fp)
    check("ファイルごとの sha256・名前・大きさ(270 個)", okm)
    check(f"足 {len(minutes)} 本、重なり {dup}、時刻や高安のおかしい足 {shape}、時刻の順", len(minutes) == 361886 and dup == shape == 0 and order)
    print(f"      となりの足で「始値 = 前の終値」の割合 {cp:.3f}(写しではない)")
    three, one, nd = {}, {}, 0
    for i, d in enumerate(WK):
        if d not in DAYS:
            continue
        n = (V(WK[i + 1]) - V(d)).days
        g = "金" if d.weekday() == 4 else "年末" if ye(d) else g3 if n >= 3 else g1 if n == 1 and d.weekday() != 2 else None
        t = tab[str(d)]
        nd += int(t[nc]) != n or (g is not None and t[gc] != g) or (g is None and t[gc] in (g3, g1))
        if g not in (g3, g1):
            continue
        a, b = C[utc(d, 16, 59)], C[utc(d, 17, 4)]
        r = Fraction(sg * (b - a)) * yr * 100 / (gap(d) * Fraction(a))
        (three if g == g3 else one)[d] = (r, a, b, n)
        q = night[(sym, str(d))]
        nd += abs(float(q["r"]) - float(r)) > 6e-7 or Decimal(q["c0"]) != a or Decimal(q["c1"]) != b
    check("暦の n・組と、夜ごとの c0・c1・r", nd == 0)
    X, Y = [v[0] for v in three.values()], [v[0] for v in one.values()]
    U2 = sum(2 * (x > y) + (x == y) for x in X for y in Y)
    N, M = len(X), len(Y)
    z = (U2 / 2 - N * M / 2) / math.sqrt(N * M * (N + M + 1) / 12)
    Dv = st.median(X) - st.median(Y)
    still = sum(v[1] == v[2] for v in [*three.values(), *one.values()])
    K = sum(x > st.median(Y) for x in X)
    m = res["手順0"]["測り"][sym]
    check(f"N3 {N}・N1 {M}・動かない夜 {still}・D {float(Dv):.4f}・z {z:.4f}・K {K}",
          (N, M, still, K) == (m["N3"], m["N1"], m["動かない夜"], m["K"]) and abs(z - m["z"]) < 1e-9 and abs(float(Dv) - m["D"]) < 1e-9)
    ok = z >= 1.645 and Fraction(1, 2) <= Dv <= 4
    check(f"段差の条件: {'満たす' if ok else '満たさない'}", ok == m["段差 満たす"])
    print("   [登録の条件の外・説明だけ] r の四分位: 3 日以上 " + " / ".join("%.2f" % float(v) for v in st.quantiles(X, n=4)) + "、1 日 " + " / ".join("%.2f" % float(v) for v in st.quantiles(Y, n=4))
          + "、標準偏差 %.2f / %.2f" % (st.stdev(map(float, X)), st.stdev(map(float, Y))))
    for d in sorted(SPOT & (three.keys() | one.keys())):
        r, a, b, n = {**three, **one}[d]
        u = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%H:%M")
        print(f"   {d} {'3日以上' if d in three else '1日'} n={n} {u(utc(d,16,59))}={a} {u(utc(d,17,4))}={b} 金利差 {float(gap(d)):.2f} r={float(r):+.4f}")
check("2 つの組の足のある分が同じ", mins["frxUSDMXN"] == mins["frxUSDJPY"])
head = open(OUT / "q227_nights.csv", encoding="utf-8").readline().strip().split(",")
check("中止なので、夜ごとの表に建値・判定の値・勝ち負けの列が無い", not {"entry", "exit", "win", "tie", "adverse_win"} & set(head) and not (OUT / "placebo.csv").exists())
check("結果 = 中止", res["結果"] == "中止")
print("全体:", "一致" if not bad else "違いあり " + "・".join(bad))

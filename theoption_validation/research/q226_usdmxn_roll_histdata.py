#!/usr/bin/env python3
"""Q226: USDMXN のロール(受け渡し日が 3 日以上進む夜の NY 17:00 の 70 分前 → 240 分・上)を HistData の 1 分足(買値)15 年で確かめる行の計算。
登録文面(ideas.csv の Q226)どおり。結果は手順 0 で止まったので、このプログラムは手順 0 まで。勝ち負け・建値・判定の値は計算しない。

使い方(research フォルダーから):
  python3 -I -B q226_usdmxn_roll_histdata.py <HistData の zip の置き場> data calendars/fomc_dates.json <出力フォルダー>
読むもの:
  <zip の置き場>/USDMXN_YYYY.zip・USDJPY_YYYY.zip(2010〜2025 年。展開せずに読む。先に sha256 を data/q226_histdata_sha256.txt と突き合わせ、違えば止まる)
  data/q226_*(登録の時の暦・金利・足の表示時刻の表。値は入っていない)。暦と時計は文面の決まりから作り直し、表との違いを全部書き出す
  calendars/fomc_dates.json(夜の数の確かめに使う)、同じ場所の policy_rates.json(日銀の金利)
書くもの(出力フォルダー):
  q226_result.json(条件・数字・並べるだけの表・夜の数の確かめ)
  q226_nights.csv(USDMXN の月〜木の夜ごと。使う足の表示時刻と q。建値・判定の値・勝ち負けは、止まったので無い)
  q226_usdjpy_step0_nights.csv(対照の USDJPY。金利差 2.0 以上の月〜木の夜ごと)
にせの時刻は足の有無だけを登録の表と比べる(手順 0 で止まったので、にせの時刻の勝ち負けの表は作らない)。
値は全部 × 10^6 の整数、金利は分数で持ち、線との比べは丸める前の値で行う。金額は扱わない。
"""
import sys, os, csv, io, json, math, hashlib, zipfile, collections, datetime as dt
from fractions import Fraction as F
from decimal import Decimal
import numpy as np
sys.dont_write_bytecode = True
if len(sys.argv) != 5: sys.exit(__doc__)
RAW, DATA, FOMC, OUT = sys.argv[1:5]
D = dt.date; ONE = dt.timedelta(days=1); WD = "月火水木金土日"
A0, Z0 = D(2010, 11, 15), D(2025, 12, 12)
H2 = D(2018, 6, 1); R3 = D(2022, 12, 13); R1 = D(2024, 12, 13)
YEARS = range(2010, 2026)
T = lambda name: os.path.join(DATA, "q226_" + name)
RES = collections.OrderedDict(row="Q226"); DIFF = collections.OrderedDict()
def table(name):
    with open(T(name), encoding="utf-8-sig", newline="") as f: return list(csv.DictReader(f))

# ---------- 0. 指紋 ----------
want = dict(reversed(l.split()) for l in open(T("histdata_sha256.txt")) if l.strip())
names = [f"{p}_{y}.zip" for p in ("USDMXN", "USDJPY") for y in YEARS]
bad = [n for n in names if hashlib.sha256(open(os.path.join(RAW, n), "rb").read()).hexdigest() != want.get(n)]
if bad or len(want) != 32: sys.exit("指紋が違うので止める: " + ", ".join(bad))
RES["sha256"] = {"files": len(names), "mismatch": 0}

# ---------- 1. 暦(文面から作り直す) ----------
def nth(y, m, wd, k): a = D(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (k - 1))
def last(y, m, wd): b = (D(y, m, 28) + dt.timedelta(days=4)).replace(day=1) - ONE; return b - dt.timedelta(days=(b.weekday() - wd) % 7)
def easter(y):
    a = y % 19; b, c = divmod(y, 100); d, e = divmod(b, 4); g = (8 * b + 13) // 25; h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4); l = (32 + 2 * e + 2 * i - h - k) % 7; m = (a + 11 * h + 22 * l) // 451
    return D(y, (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1)
def mx_h(y):
    e = easter(y)
    s = {D(y, 1, 1), nth(y, 2, 0, 1), nth(y, 3, 0, 3), e - 3 * ONE, e - 2 * ONE, D(y, 5, 1), D(y, 9, 16), D(y, 11, 2), nth(y, 11, 0, 3), D(y, 12, 12), D(y, 12, 25)}
    if y in (2012, 2018): s.add(D(y, 12, 1))
    if y >= 2024 and (y - 2024) % 6 == 0: s.add(D(y, 10, 1))
    if y == 2010: s.add(D(2010, 9, 17))          # 文面: 期間の外の 1 日、表に足した
    return s
def us_h(y):
    s = {nth(y, 1, 0, 3), nth(y, 2, 0, 3), last(y, 5, 0), nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)}
    for m, d in [(1, 1), (7, 4), (11, 11), (12, 25)] + ([(6, 19)] if y >= 2021 else []):
        x = D(y, m, d); s.add(x + ONE if x.weekday() == 6 else x)
    return s
MXH = set().union(*(mx_h(y) for y in range(2010, 2027))); USH = set().union(*(us_h(y) for y in range(2010, 2027)))
def eq(y, base): return int(base + 0.242194 * (y - 1980) - (y - 1980) // 4)
def jp_h(y):                                    # 東京(Q220 の決まり)
    s = {D(y, m, d) for m, d in ((1, 1), (2, 11), (4, 29), (5, 3), (5, 4), (5, 5), (11, 3), (11, 23))} | {nth(y, 1, 0, 2), nth(y, 9, 0, 3)}
    v, a = D(y, 3, eq(y, 20.8431)), D(y, 9, eq(y, 23.2488)); s |= {v, a}
    if y <= 2018: s.add(D(y, 12, 23))
    if y >= 2020: s.add(D(y, 2, 23))
    if y == 2020: s |= {D(y, 7, 23), D(y, 7, 24), D(y, 8, 10)}
    elif y == 2021: s |= {D(y, 7, 22), D(y, 7, 23), D(y, 8, 8)}
    else:
        s |= {nth(y, 7, 0, 3), nth(y, 10, 0, 2)}
        if y >= 2016: s.add(D(y, 8, 11))
    if y == 2019: s |= {D(y, 4, 30), D(y, 5, 1), D(y, 5, 2), D(y, 10, 22)}
    for h in sorted(s):
        if h.weekday() == 6:
            x = h + ONE
            while x in s: x += ONE
            s.add(x)
    if (a - nth(y, 9, 0, 3)).days == 2: s.add(a - ONE)
    return s | {D(y, 1, 2), D(y, 1, 3), D(y, 12, 31)}
JPH = set().union(*(jp_h(y) for y in range(2010, 2027)))
def biz(*H): return lambda d: d.weekday() < 5 and not any(d in h for h in H)
def after(d, ok):
    d += ONE
    while not ok(d): d += ONE
    return d
wkday = lambda d: d.weekday() < 5
mxus, mx, jpus, jp = biz(MXH, USH), biz(MXH), biz(JPH, USH), biz(JPH)
VA = lambda t: after(after(t, mxus), mxus)
VB = lambda t: after(after(t, mx), mxus)
VJ = lambda t: after(after(t, jp), jpus)
roll = lambda V, d: (V(after(d, wkday)) - V(d)).days
PR = json.load(open(T("policy_rates_mxn_usd.json")), parse_float=Decimal, parse_int=Decimal)
def rate(tab, d):
    s = d.isoformat(); return F([v for a, v in tab if a <= s][-1])
jpy_tab = [["2010-10-06", Decimal("0.1")]] + json.load(open(os.path.join(os.path.dirname(FOMC), "policy_rates.json")), parse_float=Decimal, parse_int=Decimal)["JPY"]
us_dst = lambda d: nth(d.year, 3, 6, 2) <= d < nth(d.year, 11, 6, 1)
eu_dst = lambda d: last(d.year, 3, 6) <= d < last(d.year, 10, 6)
hd_off = lambda d: 4 if (us_dst(d) if d.year <= 2018 else eu_dst(d)) else 5
yend = lambda d: (d.month == 12 and d.day >= 23) or (d.month == 1 and d.day <= 3)
EPOCH = dt.datetime(2010, 1, 1)
mi = lambda t: int((t - EPOCH).total_seconds()) // 60
fm = lambda m: "" if m is None else (EPOCH + dt.timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M")
N = []; d = A0
while d <= Z0:
    if wkday(d):
        r = dict(d=d, w=d.weekday(), n=roll(VA, d), nB=roll(VB, d), V=VA(d), VB=VB(d), mxn=rate(PR["MXN"], d), usd=rate(PR["USD"], d), ye=yend(d), dst=us_dst(d), off=hd_off(d), nJ=roll(VJ, d), VJ=VJ(d))
        r["gap"] = r["mxn"] - r["usd"]; r["gapJ"] = r["usd"] - rate(jpy_tab, d)
        r["band"] = "L" if r["gap"] < 4 else "M" if r["gap"] < F(11, 2) else "H"
        r["P"] = mi(dt.datetime(d.year, d.month, d.day, 21 if r["dst"] else 22) - dt.timedelta(hours=r["off"])); r["E"] = r["P"] - 70; r["X"] = r["E"] + 240
        r["g"] = "金" if r["w"] == 4 else "門の外" if r["gap"] < 2 else "年末" if r["ye"] else "ア" if r["n"] >= 3 else "ウ" if r["w"] == 2 and r["n"] <= 1 else "イ" if r["w"] in (0, 1, 3) and r["n"] == 1 else "エ" if r["w"] != 2 else "?"
        r["gJ"] = "金" if r["w"] == 4 else "門の外" if r["gapJ"] < 2 else "年末" if r["ye"] else "J3" if r["nJ"] >= 3 else "J1" if r["w"] != 2 and r["nJ"] == 1 else "J他"
        r["half"] = "前半" if d < H2 else "後半"; r["yb"] = max(d.year, 2011)
        N.append(r)
    d += ONE
BY = {r["d"]: r for r in N}; NT = [r for r in N if r["w"] < 4]
def rec(name, items): DIFF[name] = items
rec("休みの表(メキシコ)", sorted(str(x) for x in MXH ^ {D.fromisoformat(r["date"]) for r in table("mx_bank_holidays_2010_2026.csv")}))
rec("休みの表(米国)", sorted(str(x) for x in USH ^ {D.fromisoformat(r["date"]) for r in table("us_fed_holidays_2010_2026.csv")}))
df = []; tn = table("usdmxn_roll_nights.csv")
for t in tn:
    r = BY.get(D.fromisoformat(t["ny_date"]))
    if r is None: df.append(t["ny_date"] + " 余分"); continue
    u = lambda m: fm(m + 60 * r["off"])
    mine = dict(wd=WD[r["w"]], spot=str(r["V"]), n=str(r["n"]), spot_B=str(r["VB"]), n_B=str(r["nB"]), gap_band=r["band"], year_end=str(int(r["ye"])), us_dst=str(int(r["dst"])), hd_offset=str(r["off"]),
                ny17_utc=u(r["P"]), entry_utc=u(r["E"]), exit_utc=u(r["X"]), ny17_hd=fm(r["P"]), entry_hd=fm(r["E"]), exit_hd=fm(r["X"]))
    df += [f"{t['ny_date']} {k} 表={t[k]} 自={v}" for k, v in mine.items() if t[k] != v]
    df += [f"{t['ny_date']} {k}" for k in ("mxn", "usd", "gap") if F(Decimal(t[k])) != r[k]]
    if r["g"] != t["group"] and not (r["g"] == "金"): df.append(f"{t['ny_date']} group 表={t['group']} 自={r['g']}")
if len(tn) != len(N): df.append(f"行数 表={len(tn)} 自={len(N)}")
rec("夜の表 usdmxn_roll_nights", df); RES["friday_group_label_in_table"] = sorted({t["group"] for t in tn if t["wd"] == "金"})
df = []
for t in table("usdjpy_control_nights.csv"):
    r = BY[D.fromisoformat(t["ny_date"])]
    if (t["jpy_spot"], t["jpy_n"], t["ny17_hd"]) != (str(r["VJ"]), str(r["nJ"]), fm(r["P"])) or F(Decimal(t["jpy_gap"])) != r["gapJ"]: df.append(f"{t['ny_date']} 表 n={t['jpy_n']} gap={t['jpy_gap']} 自 n={r['nJ']} gap={float(r['gapJ'])}")
    r["tJ"] = t["jpy_group"]
rec("対照の表 usdjpy_control_nights(受け渡し日・n・金利差・時刻)", df)
rec("対照の組の名前の対応(自分 / 表 → 夜数)", {f"{a} / {b}": c for (a, b), c in sorted(collections.Counter((r["gJ"], r["tJ"]) for r in N).items())})

# ---------- 2. 足 ----------
SIZE = mi(dt.datetime(2026, 1, 2)); INFO = collections.OrderedDict()
def load(pair):
    A = np.full((SIZE, 4), -1, dtype=np.int64); c = collections.Counter(); dup = []; day = {}
    for y in YEARS:
        with zipfile.ZipFile(os.path.join(RAW, f"{pair}_{y}.zip")) as z, z.open(f"DAT_ASCII_{pair}_M1_{y}.csv") as fh:
            for line in io.TextIOWrapper(fh, encoding="ascii"):
                p = line.rstrip().split(";")
                if len(p) != 6: c["壊れた行"] += 1; continue
                ts = p[0]; k = day.get(ts[:8])
                if k is None: k = day[ts[:8]] = mi(dt.datetime(int(ts[:4]), int(ts[4:6]), int(ts[6:8])))
                if ts[13:] != "00": c["秒が 00 でない行"] += 1; continue
                k += int(ts[9:11]) * 60 + int(ts[11:13]); v = []
                for s in p[1:5]:
                    a, _, b = s.partition(".")
                    if len(b) > 6: sys.exit("小数 7 桁以上: " + line)
                    v.append(int(a) * 10**6 + int(b.ljust(6, "0") or 0))
                c["行"] += 1
                if A[k, 0] >= 0: c["同じ時刻の 2 行目(先の行を使う)"] += 1; dup.append(k); continue
                A[k] = v
    c["足"] = int((A[:, 0] >= 0).sum()); INFO[pair] = dict(c, 重複の表示時刻=[fm(dup[0]), fm(dup[-1])] if dup else [])
    return A, set(dup)
BM, DM = load("USDMXN"); BJ, DJ = load("USDJPY")
def first(A, a, b):
    for m in range(a, b + 1):
        if A[m, 0] >= 0: return m
def lastb(A, a, b):
    for m in range(b, a - 1, -1):
        if A[m, 0] >= 0: return m
used = set()
for r in NT: used.update(range(r["P"] - 460, r["P"] + 535))
INFO["窓の中の重複の分"] = len(used & (DM | DJ)); RES["bars"] = INFO; del used
prc = lambda A, m, c: int(A[m, c])

# ---------- 3. 手順 0 ----------
def median(v):
    v = sorted(v); k = len(v); return None if not k else v[k // 2] if k % 2 else (v[k // 2 - 1] + v[k // 2]) / 2
def zrank(a, b):
    s = sorted([(x, 1) for x in a] + [(x, 0) for x in b]); W2 = i = 0
    while i < len(s):
        j = i
        while j < len(s) and s[j][0] == s[i][0]: j += 1
        W2 += (i + 1 + j) * sum(t for _, t in s[i:j]); i = j
    n3, n1 = len(a), len(b)
    return (W2 / 2 - n3 * (n3 + n1 + 1) / 2) / math.sqrt(n3 * n1 * (n3 + n1 + 1) / 12)
for pair, A, nk, gk, base in (("M", BM, "n", "gap", 360), ("J", BJ, "nJ", "gapJ", 365)):
    for r in NT:
        pre = lastb(A, r["P"] - 15, r["P"] - 6); r["pre" + pair] = pre
        for h in (15, 30, 60, 120):
            po = lastb(A, r["P"] + h - 15, r["P"] + h - 1); r[f"po{pair}{h}"] = po
            a = None if pre is None else prc(A, pre, 3)
            r[f"q{pair}{h}"] = None if pre is None or po is None or r[gk] <= 0 else F(prc(A, po, 3) - a) / (r[gk] / 100 * a / base)
df = []; tb = table("step0_bars.csv")
for t in tb:
    r = BY[D.fromisoformat(t["ny_date"])]; k = t["pair"][3] if t["pair"] == "USDMXN" else "J"
    if t["pre_bar"] != fm(r["pre" + k]): df.append(f"{t['pair']} {t['ny_date']} 前")
    df += [f"{t['pair']} {t['ny_date']} {h}分後 表={t[f'post{h}_bar']} 自={fm(r[f'po{k}{h}'])}" for h in (15, 30, 60, 120) if t[f"post{h}_bar"] != fm(r[f"po{k}{h}"])]
rec("手順 0 の足 step0_bars", df)
def fl(x): return None if x is None else float(x)
def step0(k, h, g3, g1, gkey, nkey, keep=lambda r: True):
    Q = f"q{k}{h}"; a, b = ([r for r in NT if r[gkey] == g and r[Q] is not None and keep(r)] for g in (g3, g1))
    m1 = median([r[Q] for r in b]); o = collections.OrderedDict()
    R = median([(r[Q] - m1) / (r[nkey] - 1) for r in a]); o["N3"], o["N1"] = len(a), len(b)
    o["first_last_G3"] = [str(a[0]["d"]), str(a[-1]["d"])]; o["first_last_G1"] = [str(b[0]["d"]), str(b[-1]["d"])]
    o["m3"], o["m1"] = fl(median([r[Q] for r in a])), fl(m1); o["R"] = fl(R)
    o["z"] = zrank([r[Q] for r in a], [r[Q] for r in b]); o["z_star"] = zrank([r[Q] - (r[nkey] - 1) for r in a], [r[Q] for r in b]) if k == "M" else None
    o["q_zero"] = sum(r[Q] == 0 for r in a + b)
    for s in ("前半", "後半"):
        x, y = [r[Q] for r in a if r["half"] == s], [r[Q] for r in b if r["half"] == s]
        o[s] = dict(N3=len(x), N1=len(y), m3=fl(median(x)), m1=fl(median(y)), m3_gt_m1=median(x) > median(y) if x and y else None)
    return o, R
SM, RM = step0("M", 60, "ア", "イ", "g", "n"); SJ, RJ = step0("J", 60, "J3", "J1", "gJ", "nJ")
a0 = all(s["q_zero"] * 10 <= s["N3"] + s["N1"] for s in (SM, SJ))
a1z, a1r = SJ["z"] <= -2.0, F(-2) <= RJ <= F(-1, 4); a1 = a1z and a1r
a2z, a2r, a2h = SM["z"] >= 2.5, F(1, 4) <= RM <= 2, SM["前半"]["m3_gt_m1"] and SM["後半"]["m3_gt_m1"]; a2 = a2z and a2r and a2h
giri_a = [x for x, c in (("(a1) z が −2.2 より大きい", a1 and SJ["z"] > -2.2), ("(a2) z が 2.7 未満", a2 and SM["z"] < 2.7)) if c]
note = lambda R: "理論の半分に満たない" if abs(R) < F(1, 2) else "理論の 1.5 倍を超える" if F(3, 2) < abs(R) <= 2 else "理論の 2 倍を超える" if abs(R) > 2 else ""
if not (a0 and a1): lab0 = "中止"
elif not a2: lab0 = "不合格(手順 0)" if SM["z_star"] <= -2.0 else "中止"
else: lab0 = "満たす"
RES["step0"] = dict(USDMXN=SM, USDJPY=SJ, a0=dict(met=a0, zero_share={"USDMXN": SM["q_zero"] / (SM["N3"] + SM["N1"]), "USDJPY": SJ["q_zero"] / (SJ["N3"] + SJ["N1"])}, line="1 割以下"),
    a1=dict(met=a1, z=SJ["z"], z_line="≤ -2.0", z_met=a1z, R=SJ["R"], R_line="-2.0〜-0.25", R_met=a1r, note=note(RJ)),
    a2=dict(met=a2, z=SM["z"], z_line="≥ 2.5", z_met=a2z, R=SM["R"], R_line="0.25〜2.0", R_met=a2r, halves_met=a2h, note=note(RM), z_star=SM["z_star"]), giri=giri_a, outcome=lab0)
def qtab(rows, key):
    c = collections.OrderedDict()
    for r in rows: c.setdefault(key(r), []).append(r["qM60"])
    return {str(k): dict(n=sum(x is not None for x in v), cal=len(v), median_q=fl(median([x for x in v if x is not None]))) for k, v in sorted(c.items(), key=lambda t: str(t[0]))}
MAINN = [r for r in NT if r["g"] in "アイウエ"]
B42 = [r for r in MAINN if r["n"] != r["nB"] and (r["n"] >= 3 or (r["w"] == 2 and r["n"] == 0 and r["nB"] >= 3))]
yq = collections.OrderedDict()   # 年ごとの符号。2010 年は、分けた形と 2011 年に合わせた形(yq11)の両方を出す
for y in YEARS:
    a, b = ([r["qM60"] for r in NT if r["g"] == g and r["d"].year == y and r["qM60"] is not None] for g in "アイ")
    yq[y] = dict(N3=len(a), N1=len(b), diff=fl(median(a) - median(b)) if a and b else None)
yq11 = [[r["qM60"] for r in NT if r["g"] == g and r["yb"] == 2011 and r["qM60"] is not None] for g in "アイ"]; yq11 = dict(N3=len(yq11[0]), N1=len(yq11[1]), diff=fl(median(yq11[0]) - median(yq11[1])))
for r in NT: r["gB"] = "" if r["ye"] else "B3" if r["nB"] >= 3 else "B1" if r["w"] != 2 and r["nB"] == 1 else ""   # 決まり B の組(並べるだけ)
SHIFT = [r for r in NT if r["g"] == "ア" and fm(r["P"])[11:] == "16:00"]
RES["step0_display"] = collections.OrderedDict(
    other_h={p: {str(h): step0(k, h, *g)[0] for h in (15, 30, 120)} for p, k, g in (("USDMXN", "M", ("ア", "イ", "g", "n")), ("USDJPY", "J", ("J3", "J1", "gJ", "nJ")))},
    by_band={b: step0("M", 60, "ア", "イ", "g", "n", lambda r, b=b: r["band"] == b)[0] for b in "LMH"}, rule_B_groups=step0("M", 60, "B3", "B1", "gB", "nB")[0],
    by_n_excl_yearend=qtab(MAINN, lambda r: "4以上" if r["n"] >= 4 else r["n"]), by_group=qtab(NT, lambda r: r["g"]), E_by_n=qtab([r for r in NT if r["g"] == "エ"], lambda r: r["n"]), U_by_n=qtab([r for r in NT if r["g"] == "ウ"], lambda r: r["n"]),
    yearend_by_n=qtab([r for r in NT if r["g"] == "年末"], lambda r: "3以上" if r["n"] >= 3 else r["n"]),
    USDJPY_by_n_in_gate={str(k): dict(n=len(v), median_q=fl(median(v))) for k, v in ((k, [r["qJ60"] for r in NT if r["gJ"] in ("J3", "J1", "J他") and (r["nJ"] >= 4 if k == "4以上" else r["nJ"] == k) and r["qJ60"] is not None]) for k in (0, 1, 2, 3, "4以上"))},
    by_year=yq, year_2010_2011_joined=yq11, years_diff_positive=[y for y in yq if yq[y]["diff"] is not None and yq[y]["diff"] > 0],
    B42_nights=[dict(ny_date=str(r["d"]), nA=r["n"], nB=r["nB"], group_A=r["g"], q=fl(r["qM60"])) for r in B42],
    B42_by_nA_nB=qtab(B42, lambda r: "A n≥3 / B n=%d" % r["nB"] if r["n"] >= 3 else "A n=0 / B n≥3"), shifted25=qtab(SHIFT, lambda r: "表示が 1 時間ずれる夜(ア)"))
wr = lambda name: csv.writer(open(os.path.join(OUT, name), "w", encoding="utf-8", newline=""), lineterminator="\n")
w = wr("q226_usdjpy_step0_nights.csv"); w.writerow("ny_date wd n group pre_bar post_bar q".split())
for r in NT:
    if r["gJ"] != "門の外": w.writerow([r["d"], WD[r["w"]], r["nJ"], r["gJ"], fm(r["preJ"])[11:], fm(r["poJ60"])[11:], "" if r["qJ60"] is None else f"{float(r['qJ60']):.6f}"])

# ---------- 4. 建てと判定の足の有無(値は見ない) ----------
def leg(r, t, elen=4, xback=10, dur=240): return first(BM, t, t + elen), lastb(BM, t + dur - xback, t + dur - 1)
FORMS = {"主": (0, 4, 10, 240), "遅れ1分": (1, 4, 10, 240), "遅れ2分": (2, 4, 10, 240), "ゆるい限度": (0, 9, 30, 240), "330分": (0, 4, 10, 330), "480分": (0, 4, 10, 480)}
PLAC = [("前", k, -(260 + 20 * k)) for k in range(24)] + [("後", k, 70 + 20 * k) for k in range(12)]
for r in NT:
    r["leg"] = {f: leg(r, r["E"] + s, e, x, L) for f, (s, e, x, L) in FORMS.items()}
    r["pl"] = {(s, k): leg(r, r["P"] + o) for s, k, o in PLAC}
full = lambda t: None not in t
df = []; dp = []
for t in table("usdmxn_trade_bars.csv"):
    r = BY[D.fromisoformat(t["ny_date"])]
    for i, f in enumerate(("主", "遅れ1分", "遅れ2分")):
        if (t[f"entry_bar_{i}"], t[f"exit_bar_{i}"], t[f"ok_{i}"]) != (fm(r["leg"][f][0]), fm(r["leg"][f][1]), str(int(full(r["leg"][f])))): df.append(f"{t['ny_date']} {f}")
    df += [f"{t['ny_date']} {f}" for f, c in (("330分", "ok_330"), ("480分", "ok_480"), ("ゆるい限度", "ok_loose")) if t[c] != str(int(full(r["leg"][f])))]
    dp += [f"{t['ny_date']} {s}{k:02d}" for s, k, _ in PLAC if t[f"pl_{s}{k:02d}"] != str(int(full(r["pl"][s, k])))]
rec("建てと判定の足 usdmxn_trade_bars", df); rec("にせの時刻の足の有無", dp)
cnt = lambda g, c=lambda r: True: sum(r["g"] == g and c(r) for r in NT)
ok0 = lambda r: full(r["leg"]["主"])
miss = lambda r: {(1, 0): "判定の足なし", (0, 1): "建ての足なし", (0, 0): "両方なし", (1, 1): ""}[tuple(int(x is not None) for x in r["leg"]["主"])]
MH = lambda d: d in MXH or d in USH
FD = {D.fromisoformat(x) for x in json.load(open(FOMC))}
draft = [("月〜金の日", len(N), 3935), ("月〜木の夜", len(NT), 3148), ("金曜 n0", sum(r["w"] == 4 and r["n"] == 0 for r in N), 151), ("金曜 n1", sum(r["w"] == 4 and r["n"] == 1 for r in N), 615), ("金曜 n2", sum(r["w"] == 4 and r["n"] == 2 for r in N), 21),
    ("ア 暦", cnt("ア"), 764), ("ア 足あり", cnt("ア", ok0), 736), ("イ 暦", cnt("イ"), 2123), ("イ 足あり", cnt("イ", ok0), 2035), ("ウ 暦", cnt("ウ"), 58), ("ウ 足あり", cnt("ウ", ok0), 57), ("エ 暦", cnt("エ"), 100), ("エ 足あり", cnt("エ", ok0), 92),
    ("年末 暦", cnt("年末"), 103), ("年末 足あり", cnt("年末", ok0), 66), ("年末 n≥3 足あり", cnt("年末", lambda r: ok0(r) and r["n"] >= 3), 16), ("ア n3 足あり", cnt("ア", lambda r: ok0(r) and r["n"] == 3), 565), ("ア n4 足あり", cnt("ア", lambda r: ok0(r) and r["n"] == 4), 157), ("ア n5 足あり", cnt("ア", lambda r: ok0(r) and r["n"] == 5), 14),
    ("ア 水曜 足あり", cnt("ア", lambda r: ok0(r) and r["w"] == 2), 678), ("ア 夏 足あり", cnt("ア", lambda r: ok0(r) and r["dst"]), 490), ("ア 前半", cnt("ア", lambda r: ok0(r) and r["d"] < H2), 369), ("ア 後半", cnt("ア", lambda r: ok0(r) and r["d"] >= H2), 367), ("ア 直近 3 年", cnt("ア", lambda r: ok0(r) and r["d"] >= R3), 137), ("ア 直近 12 か月", cnt("ア", lambda r: ok0(r) and r["d"] >= R1), 50),
    ("ア L", cnt("ア", lambda r: ok0(r) and r["band"] == "L"), 222), ("ア M", cnt("ア", lambda r: ok0(r) and r["band"] == "M"), 230), ("ア H", cnt("ア", lambda r: ok0(r) and r["band"] == "H"), 284), ("イ L", cnt("イ", lambda r: ok0(r) and r["band"] == "L"), 620), ("イ H", cnt("イ", lambda r: ok0(r) and r["band"] == "H"), 782),
    ("ア 遅れ1分", cnt("ア", lambda r: full(r["leg"]["遅れ1分"])), 736), ("ア 遅れ2分", cnt("ア", lambda r: full(r["leg"]["遅れ2分"])), 736), ("ア ゆるい", cnt("ア", lambda r: full(r["leg"]["ゆるい限度"])), 744), ("ア 330分", cnt("ア", lambda r: full(r["leg"]["330分"])), 733), ("ア 480分", cnt("ア", lambda r: full(r["leg"]["480分"])), 737),
    ("ア 2012 年以降", cnt("ア", lambda r: ok0(r) and r["d"].year >= 2012), 689), ("ア 約定日が休み(暦)", cnt("ア", lambda r: MH(r["d"])), 16), ("ア FOMC 暦", cnt("ア", lambda r: r["d"] in FD), 97), ("ア FOMC 足あり", cnt("ア", lambda r: r["d"] in FD and ok0(r)), 94), ("ア 1 時間ずれ 暦", len(SHIFT), 25), ("ア 1 時間ずれ 足あり", sum(map(ok0, SHIFT)), 23),
    ("A と B で n が違う(月〜木・年末を除く)", sum(r["n"] != r["nB"] for r in MAINN), 155), ("A/B の 42 夜", len(B42), 42), ("A/B の 42 夜 足あり", sum(map(ok0, B42)), 40),
    ("手順 0 USDMXN G3", SM["N3"], 710), ("手順 0 USDMXN G1", SM["N1"], 1940), ("手順 0 G3 前半", SM["前半"]["N3"], 366), ("手順 0 G1 前半", SM["前半"]["N1"], 1002), ("手順 0 USDJPY J3", SJ["N3"], 219), ("手順 0 USDJPY J1", SJ["N1"], 578)]
RES["count_check"] = [dict(item=a, computed=b, text=c, same=b == c) for a, b, c in draft]
pc = {(g, s): [sum(full(r["pl"][s, k]) for r in NT if r["g"] == g) for t, k, _ in PLAC if t == s] for g in "アイ" for s in "前後"}
RES["placebo_night_ranges"] = {g + s: [min(v), max(v)] for (g, s), v in pc.items()}
RES["table_diffs"] = DIFF
yrs = sorted({r["yb"] for r in NT}); ycal = {y: (cnt("ア", lambda r: r["yb"] == y), cnt("ア", lambda r: r["yb"] == y and ok0(r))) for y in yrs}
RES["A_by_yearbin_cal_bars"] = ycal; YOUT = [y for y in yrs if ycal[y][1] * 3 < ycal[y][0] * 2]; RES["years_dropped"] = YOUT
RES["A_missing"] = {k: [str(r["d"]) for r in NT if r["g"] == "ア" and miss(r) == k] for k in ("判定の足なし", "建ての足なし", "両方なし")}
RES["I_missing"] = [str(r["d"]) for r in NT if r["g"] == "イ" and not ok0(r)]
# ---------- 5. 書き出し(手順 0 で止まった形) ----------
if lab0 == "満たす": sys.exit("手順 0 を満たした。このプログラムは手順 0 までなので、(b) 以降は登録文面から別に作ること")   # 登録の指紋のファイルでは起きない
w = wr("q226_nights.csv"); w.writerow("ny_date wd n n_B group gap gap_band half year_bin counted reason_if_not_counted entry_bar exit_bar step0_pre_bar step0_post_bar q".split())
for r in NT:
    e, x = r["leg"]["主"]
    w.writerow([r["d"], WD[r["w"]], r["n"], r["nB"], r["g"], f"{float(r['gap']):.2f}", r["band"], r["half"], r["yb"], int(ok0(r)), miss(r), fm(e)[11:], fm(x)[11:], fm(r["preM"])[11:], fm(r["poM60"])[11:], "" if r["qM60"] is None else f"{float(r['qM60']):.6f}"])
RES["final"] = dict(label=lab0, stopped_at="手順 0", note="勝ち負けは数えていない(文面のとおり)")
with open(os.path.join(OUT, "q226_result.json"), "w", encoding="utf-8") as f: json.dump(RES, f, ensure_ascii=False, indent=1, default=str)
print("文面の夜の数と違う項目:", [x["item"] for x in RES["count_check"] if not x["same"]] or "なし", f"({len(RES['count_check'])} 項目)")
for k, v in DIFF.items(): print("[表との違い]", k, f"{len(v)} 件 {v[:5]}" if isinstance(v, list) else v)
print("[手順 0]", json.dumps(RES["step0"], ensure_ascii=False, indent=1)); print("結果:", RES["final"]["label"])

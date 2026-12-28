"""Q222 突き合わせとあら探し(3 本目の独立した計算)。登録の文面(ideas.csv の Q222 行)どおり。型・線・日の集合は変えない。
使い方: python3 -I -B q222_rec.py <FXCM 2016〜> <FXCM 2012〜2016> <policy_rates.json> <policy_rates_chf_nzd_cad.json> <キャッシュのフォルダ> [to_live.py のフォルダ]
【登録どおり】と【登録の外(あら探し)】を見出しで分けて出す。
"""
import sys, os, glob, gzip, io, json, math, collections, datetime as dt
sys.dont_write_bytecode = True
import numpy as np, pandas as pd
from zoneinfo import ZoneInfo
F_NEW, F_OLD, RT, RT2, CACHE = sys.argv[1:6]
TOLIVE = sys.argv[6] if len(sys.argv) > 6 else None
MAIN = [("USDJPY", "USD", "JPY"), ("GBPJPY", "GBP", "JPY"), ("AUDJPY", "AUD", "JPY"), ("EURJPY", "EUR", "JPY")]
SIDE = [("USDCHF", "USD", "CHF"), ("GBPCHF", "GBP", "CHF")]
NYZ = ZoneInfo("America/New_York"); UTC = dt.timezone.utc; EP = dt.datetime(1970, 1, 1)
P330, P240, P240B = 1.90, 1.785, 1.819
BE, LINE = 0.5263, 0.5663
D0, D1 = dt.date(2012, 1, 4), dt.date(2026, 12, 16)
def P(*a): print(*a); sys.stdout.flush()
def pc(x): return "  —  " if x is None or x != x else "%.2f%%" % (100 * x)

# ---------------- 金利 ----------------
R = json.load(open(RT)); R["CHF"] = json.load(open(RT2))["CHF"]
PRE = {"USD": [["2008-12-17", 0.25]], "JPY": [["2010-10-06", 0.1]], "GBP": [["2009-03-06", 0.5]],
       "EUR": [["2011-12-14", 0.25], ["2012-07-11", 0.0], ["2014-06-11", -0.1], ["2014-09-10", -0.2], ["2015-12-09", -0.3]],
       "AUD": [["2011-12-07", 4.25], ["2012-05-02", 3.75], ["2012-06-06", 3.5], ["2012-10-03", 3.25], ["2012-12-05", 3.0], ["2013-05-08", 2.75],
               ["2013-08-07", 2.5], ["2015-02-04", 2.25], ["2015-05-06", 2.0]]}
TAB = {}
for c in ("USD", "JPY", "GBP", "EUR", "AUD", "CHF"):
    rows = [(str(a), float(b)) for a, b in R[c]]
    if c in PRE: rows = [tuple(x) for x in PRE[c]] + [x for x in rows if x[0] > PRE[c][-1][0]]
    TAB[c] = sorted(rows)
def rate(c, d):
    s = d.isoformat(); v = None
    for a, b in TAB[c]:
        if a <= s: v = b
        else: break
    return v
def gap(a, b, d):
    x, y = rate(a, d), rate(b, d)
    return None if x is None or y is None else round(x - y, 3)
def excl(d): return (d.month, d.day) >= (12, 23) or (d.month, d.day) <= (1, 3)

# ---------------- 足 ----------------
def read_one(fn):
    try:
        raw = gzip.open(fn, "rb").read()
    except Exception as e:
        return None, "こわれ(" + type(e).__name__ + ")"
    if len(raw.strip()) == 0: return None, "空"
    try:
        df = pd.read_csv(io.BytesIO(raw), usecols=[0, 1, 5], header=0, names=None, dtype=str, encoding_errors="replace")
        if len(df) == 0: return None, "見出しだけ"
        s = df.iloc[:, 0].str.strip()
        t = pd.to_datetime(s.str.slice(0, 16), format="%m/%d/%Y %H:%M", errors="coerce")
        b = pd.to_numeric(df.iloc[:, 1], errors="coerce"); a = pd.to_numeric(df.iloc[:, 2], errors="coerce")
        ok = t.notna() & b.notna() & a.notna()
        if ok.sum() == 0: return None, "読める行なし"
        m = ((t[ok] - pd.Timestamp(EP)) // pd.Timedelta(minutes=1)).to_numpy(np.int64)
        return (m, b[ok].to_numpy(float), a[ok].to_numpy(float)), ("読めない行 %d" % int((~ok).sum()) if (~ok).sum() else "")
    except Exception as e:
        return None, "読めない(" + type(e).__name__ + ")"
def load(p):
    cf = os.path.join(CACHE, p + ".npz"); lf = os.path.join(CACHE, p + ".json")
    if os.path.exists(cf) and os.path.exists(lf):
        z = np.load(cf); return z["m"], z["b"], z["a"], json.load(open(lf))
    log = {"skip": [], "note": []}; part = []
    for folder in (F_OLD, F_NEW):
        M, B, A = [np.zeros(0, np.int64)], [np.zeros(0)], [np.zeros(0)]
        for fn in sorted(glob.glob(os.path.join(folder, p + "_*.csv.gz"))):
            r, note = read_one(fn)
            if r is None: log["skip"].append(os.path.basename(fn) + ":" + note); continue
            if note: log["note"].append(os.path.basename(fn) + ":" + note)
            M.append(r[0]); B.append(r[1]); A.append(r[2])
        m, b, a = np.concatenate(M), np.concatenate(B), np.concatenate(A)
        o = np.argsort(m, kind="stable"); m, b, a = m[o], b[o], a[o]
        k = np.ones(len(m), bool); k[1:] = m[1:] != m[:-1]; log.setdefault("dup", 0); log["dup"] += int((~k).sum())
        part.append((m[k], b[k], a[k]))
    (m0, b0, a0), (m1, b1, a1) = part
    cm, i0, i1 = np.intersect1d(m0, m1, return_indices=True)
    log["overlap"] = int(len(cm)); log["overlap_diff"] = int(((b0[i0] != b1[i1]) | (a0[i0] != a1[i1])).sum())
    k0 = ~np.isin(m0, m1)    # 重なりは新しいフォルダを残す(値は同じはず。違えば overlap_diff に出る)
    m = np.concatenate([m0[k0], m1]); b = np.concatenate([b0[k0], b1]); a = np.concatenate([a0[k0], a1])
    o = np.argsort(m, kind="stable"); m, b, a = m[o], b[o], a[o]
    log["n"] = int(len(m)); log["first"] = str(EP + dt.timedelta(minutes=int(m[0]))); log["last"] = str(EP + dt.timedelta(minutes=int(m[-1])))
    log["neg_spread"] = int((a < b).sum())
    os.makedirs(CACHE, exist_ok=True); np.savez_compressed(cf, m=m, b=b, a=a); json.dump(log, open(lf, "w"), ensure_ascii=False)
    return m, b, a, log
BAR = {}; LOG = {}
for p, _, _ in MAIN + SIDE:
    m, b, a, LOG[p] = load(p); BAR[p] = (m, b, a)
def px(p, t):
    m, b, a = BAR[p]; i = int(np.searchsorted(m, t))
    for j in (i, i + 1, i + 2):
        if j < len(m) and 0 <= m[j] - t <= 2: return float(b[j]), float(a[j]), int(m[j] - t)
        if j < len(m) and m[j] - t > 2: break
    return None
def ny17(d): return int((dt.datetime(d.year, d.month, d.day, 17, 0, tzinfo=NYZ).astimezone(UTC).replace(tzinfo=None) - EP).total_seconds() // 60)
def dst(d): return dt.datetime(d.year, d.month, d.day, 17, 0, tzinfo=NYZ).utcoffset() == dt.timedelta(hours=-4)
def dg(p): return 3 if p.endswith("JPY") else 5
def pipm(p): return 100 if p.endswith("JPY") else 10000
def band(w): return 0 if w < 2.5 else 1 if w < 4 else 2 if w < 6 else 3
BN = ["2.5 未満", "2.5〜4", "4〜6", "6 以上"]

def trade(p, hi, lo, d, k_entry=-70, holds=(240, 330), extra=()):
    """1 本。戻り値 dict か ('nogate'|'nobar')。"""
    g = gap(hi, lo, d)
    if g is None or g < 2.0: return "nogate"
    t0 = ny17(d) + k_entry
    e = px(p, t0); xs = [px(p, t0 + h) for h in holds]
    if e is None or any(x is None for x in xs): return "nobar"
    n = dg(p); r = {"p": p, "d": d, "g": g, "eb": e[0], "ea": e[1], "es": e[2]}
    for h, x in zip(holds, xs):
        r["b%d" % h], r["a%d" % h], r["s%d" % h] = x
        r["w%d" % h] = 1 if round(x[1], n) < round(e[0], n) else 0
    mid = (e[0] + e[1]) / 2
    r["w"] = g / 100 * mid * 3 / 365 * pipm(p); r["bd"] = band(r["w"])
    for h in extra:
        x = px(p, t0 + h); r["w%d" % h] = None if x is None else (1 if round(x[1], n) < round(e[0], n) else 0)
    return r
def wednesdays():
    d = D0
    while d <= D1:
        yield d; d += dt.timedelta(days=7)
def build(legs):
    cal, ok, nobar = [], [], []
    for d in wednesdays():
        for p, hi, lo in legs:
            r = trade(p, hi, lo, d, extra=(360, 480))
            if r == "nogate": continue
            cal.append((d, p))
            if excl(d): continue
            if r == "nobar": nobar.append((d, p)); continue
            ok.append(r)
    return cal, ok, nobar
def nightvals(recs, key, flt=None):
    D = collections.defaultdict(list)
    for r in recs:
        if flt is None or flt(r):
            v = key(r)
            if v is not None: D[r["d"]].append(v)
    return {d: sum(v) / len(v) for d, v in D.items()}
def msd(v):
    v = list(v); n = len(v)
    if n == 0: return None, None, 0
    m = sum(v) / n; sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1)) if n > 1 else float("nan")
    return m, sd, n
def zval(m, sd, n, base): return (m - base) / (sd / math.sqrt(n)) if n > 1 and sd > 0 else float("nan")

P("=" * 110); P("Q222 突き合わせ(3 本目の独立した計算)。水曜の夜・PUT・建て NY17:00 の 70 分前・330 分(1.90)と 240 分(1.785)・夜単位・厳しい側"); P("=" * 110)
P("\n【0】足の読み込み")
for p, _, _ in MAIN + SIDE:
    L = LOG[p]; P("  %s 足 %d(%s 〜 %s)飛ばしたファイル %s / 同じフォルダ内の重なり %d / 2 つのフォルダの重なり %d 分・値のちがい %d / 売値<買値 の足 %d" % (p, L["n"], L["first"], L["last"], L["skip"], L["dup"], L["overlap"], L["overlap_diff"], L["neg_spread"]))

CAL, OK, NOBAR = build(MAIN)
calx = [(d, p) for d, p in CAL if not excl(d)]
NV3 = nightvals(OK, lambda r: r["w330"]); NV2 = nightvals(OK, lambda r: r["w240"]); DAYS = sorted(NV3)
N = len(DAYS)
P("\n【1】数の確認(登録の下書きとの突き合わせ)")
def chk(nm, got, want): P("  %-40s 計算 %-12s 登録 %-12s %s" % (nm, got, want, "一致" if str(got) == str(want) else "★ちがう"))
chk("暦 本/夜", "%d/%d" % (len(CAL), len({d for d, _ in CAL})), "1053/486")
chk("12/23〜1/3 を外した後", "%d/%d" % (len(calx), len({d for d, _ in calx})), "1019/471")
chk("足のそろう 本/夜", "%d/%d" % (len(OK), N), "952/451")
chk("夏/冬 夜", "%d/%d" % (sum(dst(d) for d in DAYS), sum(not dst(d) for d in DAYS)), "302/149")
early = lambda d: d <= dt.date(2019, 12, 31); late = lambda d: d >= dt.date(2022, 1, 1); last12 = lambda d: dt.date(2025, 12, 17) <= d <= dt.date(2026, 12, 16)
chk("前/後/直近 12 か月 夜", "%d/%d/%d" % (sum(map(early, DAYS)), sum(map(late, DAYS)), sum(map(last12, DAYS))), "249/202/37")
for p, w in (("USDJPY", 271), ("GBPJPY", 193), ("AUDJPY", 375), ("EURJPY", 113)):
    ds = sorted(r["d"] for r in OK if r["p"] == p); chk(p + " 本", len(ds), w); P("       %s 〜 %s" % (ds[0], ds[-1]))
for i, w in enumerate(("267/261", "265/200", "246/191", "174/106")):
    rs = [r for r in OK if r["bd"] == i]; chk("帯 " + BN[i] + " 本/夜", "%d/%d" % (len(rs), len({r["d"] for r in rs})), w)
chk("帯 2.5〜4 のうち前の時期の夜", len({r["d"] for r in OK if r["bd"] == 1 and early(r["d"])}), 18)
chk("前の時期のうち 2.5 未満の夜", len({r["d"] for r in OK if r["bd"] == 0 and early(r["d"])}), 231)
chk("足なし 本", len(NOBAR), 67)
okd = {r["d"] for r in OK}; alln = sorted({d for d, _ in NOBAR} - okd); chk("全部の通貨が落ちる夜", len(alln), 20)
P("    全部落ちる夜:", " ".join(str(d) for d in alln))
P("    一部だけ落ちる夜:", "; ".join("%s %s" % (d, p) for d, p in NOBAR if d in okd))
near = sorted(OK, key=lambda r: min(abs(r["w"] - x) for x in (2.5, 4, 6)))[:6]
P("    帯の境に近い本:", "; ".join("%s %s 幅 %.5f(金利差 %.3f・中値 %.4f)" % (r["d"], r["p"], r["w"], r["g"], (r["eb"] + r["ea"]) / 2) for r in near))
P("    ずれた足(1〜2 分後)を使った本: 建て %d / 240 分 %d / 330 分 %d" % (sum(r["es"] > 0 for r in OK), sum(r["s240"] > 0 for r in OK), sum(r["s330"] > 0 for r in OK)))
P("    門の名指し: " + "; ".join("%s %s %.3f" % (d, p, gap(h, l, dt.date.fromisoformat(d))) for d, p, h, l in (("2015-05-06", "AUDJPY", "AUD", "JPY"), ("2016-05-04", "AUDJPY", "AUD", "JPY"), ("2025-04-23", "EURJPY", "EUR", "JPY"), ("2022-07-27", "USDJPY", "USD", "JPY"), ("2022-09-07", "AUDJPY", "AUD", "JPY"), ("2022-12-21", "EURJPY", "EUR", "JPY"), ("2019-10-30", "USDJPY", "USD", "JPY"))))

# ---------------- 比べる相手・にせの時刻 ----------------
LEG = {p: (h, l) for p, h, l in MAIN + SIDE}
def compare(recs, offs=(-2, -1, 1)):
    out = []
    for r in recs:
        for o in offs:
            d = r["d"] + dt.timedelta(days=o)
            if excl(d): continue
            t = trade(r["p"], *LEG[r["p"]], d)
            if isinstance(t, dict): t["wd"] = d.weekday(); out.append(t)
    return out
CMP = compare(OK)
def fake(recs, k, dayoff=0):
    D = collections.defaultdict(list); n = 0
    for r in recs:
        d = r["d"] + dt.timedelta(days=dayoff); t0 = ny17(d) + k
        e = px(r["p"], t0); x = px(r["p"], t0 + 330)
        if e is None or x is None: continue
        q = dg(r["p"]); D[r["d"]].append(1 if round(x[1], q) < round(e[0], q) else 0); n += 1
    m, sd, nn = msd([sum(v) / len(v) for v in D.values()])
    return m, nn, n
KF = list(range(-810, -344, 15)); KB = list(range(60, 526, 15))
FK = {k: fake(OK, k) for k in KF + KB}; FKT = {k: fake(OK, k, -1) for k in KB}

# ---------------- 【2】登録どおりの条件 ----------------
P("\n【2】登録どおりの条件(主の 4 通貨・夜単位・厳しい側)")
def rate_of(flt_d=None, flt_r=None, key="w330", recs=None):
    nv = nightvals(OK if recs is None else recs, lambda r: r[key], flt_r)
    v = [nv[d] for d in sorted(nv) if flt_d is None or flt_d(d)]
    return msd(v)
m3, sd3, n3 = rate_of(); m2, sd2, _ = rate_of(key="w240")
z3 = zval(m3, sd3, n3, BE); z3x = zval(m3, sd3, n3, 1 / 1.9); z3lo = zval(m3 - 2 / n3, sd3, n3, BE)
bm3, bsd3, bn3 = rate_of(flt_r=lambda r: r["bd"] == 1); bm2, _, _ = rate_of(flt_r=lambda r: r["bd"] == 1, key="w240")
P("  (b) 全体 330 分 %s(%d 夜・%d 本。夜の値の合計 %.3f)線 56.63%% 差×夜 %+.2f / z %+.3f(分岐 1/1.90 なら %+.3f。2/n 下げて %+.3f)線 2.5" % (pc(m3), n3, len(OK), m3 * n3, (m3 - LINE) * n3, z3, z3x, z3lo))
P("      2.5〜4 の帯 330 分 %s(%d 夜・%d 本。夜の値の合計 %.3f)線 56.63%% 差×夜 %+.2f  〔240 分は %s〕" % (pc(bm3), bn3, sum(r["bd"] == 1 for r in OK), bm3 * bn3, (bm3 - LINE) * bn3, pc(bm2)))
P("      帯の z(分岐との差): %+.3f。帯の 54.63%% との差×夜 %+.2f" % (zval(bm3, bsd3, bn3, BE), (bm3 - 0.5463) * bn3))
# 境の 1 本を 4〜6 に置く読み方
alt = lambda r: r["bd"] == 1 and not (r["p"] == "USDJPY" and r["d"] == dt.date(2026, 12, 16))
am3, asd3, an3 = rate_of(flt_r=alt)
P("      〔境の 1 本 2026-12-16 USDJPY を 4〜6 に置くと: %s(%d 夜・%d 本)差×夜 %+.2f、54.63%% との差×夜 %+.2f〕" % (pc(am3), an3, sum(alt(r) for r in OK), (am3 - LINE) * an3, (am3 - 0.5463) * an3))
b_ok = m3 >= LINE and (m3 - LINE) * n3 >= 2 and z3 >= 2.5 and z3lo >= 2.5 and bm3 >= LINE and (bm3 - LINE) * bn3 >= 2
P("      → (b) %s(全体の勝率と z は満たす。帯が外れる)" % ("満たす" if b_ok else "満たさない"))
c_ok = True
for nm, f in (("前の時期", early), ("後の時期", late), ("直近 12 か月", last12), ("夏", dst), ("冬", lambda d: not dst(d))):
    m, sd, n = rate_of(flt_d=f); mm2, _, _ = rate_of(flt_d=f, key="w240"); mar = (m - BE) * n
    ds = [d for d in DAYS if f(d)]
    P("  (c) %-10s 330 分 %s(%d 夜、%s〜%s)分岐 52.63%% 差×夜 %+.2f %s 〔240 分 %s〕" % (nm, pc(m), n, ds[0], ds[-1], mar, "満たす" if m > BE and mar >= 2 else ("きわどい" if m > BE else "満たさない"), pc(mm2)))
    c_ok &= (m > BE and mar >= 2)
cv = collections.defaultdict(list)
for t in CMP: cv[t["d"]].append(t["w330"])
cm, csd, cn = msd([sum(v) / len(v) for v in cv.values()])
cv2 = collections.defaultdict(list)
for t in CMP: cv2[t["d"]].append(t["w240"])
cm2, _, _ = msd([sum(v) / len(v) for v in cv2.values()])
d_ok = (m3 - 2 / n3 - cm) >= 0.08
P("  (d) 水曜 %s − 月火木 %s(%d 日・%d 本)= %+.2fpt(2/n 下げて %+.2fpt)線 +8pt → %s" % (pc(m3), pc(cm), cn, len(CMP), 100 * (m3 - cm), 100 * (m3 - 2 / n3 - cm), "満たす" if d_ok else "満たさない"))
for wd, nm in ((0, "月"), (1, "火"), (3, "木")):
    x = collections.defaultdict(list)
    for t in CMP:
        if t["wd"] == wd: x[t["d"]].append(t["w330"])
    a, _, b = msd([sum(v) / len(v) for v in x.values()]); P("        %s曜 %s(%d 日)" % (nm, pc(a), b))
e_ok = True; floor = 0.5 / math.sqrt(n3)
for nm, ks in (("前の 32 通り", KF), ("後の 32 通り", KB)):
    v = [FK[k][0] for k in ks]; fm, fsd, _ = msd(v); br = max(fsd, floor); ln = fm + 2 * br
    ok_ = (m3 - 2 / n3) > ln; e_ok &= ok_
    P("  (e) %s: 平均 %s・標準偏差 %.2fpt・下限 %.2fpt → ぶれ %.2fpt・線 %s / 水曜 %s(2/n 下げて %s)→ %s。範囲 %s〜%s、水曜以上の時刻 %d、線を超える時刻 %s、本数 %d〜%d" % (nm, pc(fm), 100 * fsd, 100 * floor, 100 * br, pc(ln), pc(m3), pc(m3 - 2 / n3), "満たす" if ok_ else "満たさない", pc(min(v)), pc(max(v)), sum(x >= m3 for x in v), [k for k in ks if FK[k][0] > ln], min(FK[k][2] for k in ks), max(FK[k][2] for k in ks)))
tm, tsd, _ = msd([FKT[k][0] for k in KB]); P("      同じ週の火曜・後の 32 通り(並べるだけ): 平均 %s・標準偏差 %.2fpt" % (pc(tm), 100 * tsd))
common = b_ok and c_ok and d_ok and e_ok
P("  共通の条件: (b) %s (c) %s (d) %s (e) %s → %s" % (*("○" if x else "×" for x in (b_ok, c_ok, d_ok, e_ok)), "全部満たす" if common else "満たさない = 止める条件(記録だけ)"))

def Dvals(flt_d=None, flt_r=None, p240=P240, recs=None):
    rs = OK if recs is None else recs
    a = nightvals(rs, lambda r: r["w330"], flt_r); b = nightvals(rs, lambda r: r["w240"], flt_r)
    return [P330 * a[d] - p240 * b[d] for d in sorted(a) if flt_d is None or flt_d(d)]
P("  --- (A) 置き換え(共通の条件を外したので合否には入らない。数字だけ)")
dm, dsd, dn = msd(Dvals()); zD = dm / (dsd / math.sqrt(dn))
P("  (f1) D の平均 %+.4f(線 +0.03、差×夜 %+.2f)zD %+.3f(線 2.0)→ 満たさない" % (dm, (dm - 0.03) * dn, zD))
bdm, bdsd, bdn = msd(Dvals(flt_r=lambda r: r["bd"] == 1)); P("  (f2) 2.5〜4 の帯の D %+.4f(%d 夜、zD %+.2f)→ 満たさない" % (bdm, bdn, bdm / (bdsd / math.sqrt(bdn))))
e1, _, en1 = msd(Dvals(flt_d=early)); l1, _, ln1 = msd(Dvals(flt_d=late)); P("  (f3) D 前の時期 %+.4f(%d 夜)・後の時期 %+.4f(%d 夜)→ 満たさない(後の時期がマイナス)" % (e1, en1, l1, ln1))
d2m, _, _ = msd(Dvals(p240=P240B)); P("  (f4) D2(240 分 1.819)%+.4f、差×夜 %+.2f(3.8 未満 = きわどい → 満たさない扱い)" % (d2m, d2m * dn))
P("  --- (B) 半分ずつ(共通の条件を全部満たした時だけ見る。ここでは数字だけ)")
def series(drop=(), flt=None):
    X = collections.defaultdict(float); H = collections.defaultdict(float)
    for r in OK:
        if r["d"] in drop or (flt and not flt(r["d"])): continue
        x = 0.785 if r["w240"] else -1.0; y = 0.90 if r["w330"] else -1.0
        X[r["d"]] += x; H[r["d"]] += 0.5 * x + 0.5 * y
    return X, H
def path(S):
    c = pk = dd = 0.0
    for d in sorted(S):
        c += S[d]; pk = max(pk, c); dd = max(dd, pk - c)
    return c, dd
def negy(S):
    Y = collections.defaultdict(float)
    for d, v in S.items(): Y[d.year] += v
    return sorted(y for y, v in Y.items() if v < 0)
def evalB(drop=()):
    out = []
    for nm, f in (("全体", None), ("後の時期", late)):
        X, H = series(drop, f); xf, xd = path(X); hf, hd = path(H)
        out.append((nm, xf, xd, hf, hd, hf / hd >= xf / xd, hd <= 1.05 * xd))
    X, H = series(drop); return out, negy(X), negy(H)
X, H = series(); top2 = sorted(X, key=lambda d: H[d] - X[d], reverse=True)[:3]
P("      H − X の大きい夜(上位 3): " + ", ".join("%s %+.3f" % (d, H[d] - X[d]) for d in top2))
for lab, drop in (("そのまま", ()), ("H−X 上位 2 夜を除く", tuple(top2[:2]))):
    o, nx, nh = evalB(drop)
    for nm, xf, xd, hf, hd, g1, g2 in o:
        P("      [%s] %s: X %+.3f / 落ち込み %.3f = %.2f、H %+.3f / %.3f = %.2f → (g1) %s、落ち込みの比 %.3f → (g2) %s" % (lab, nm, xf, xd, xf / xd, hf, hd, hf / hd, "○" if g1 else "×", hd / xd, "○" if g2 else "×"))
    P("      [%s] マイナスの年 X %s / H %s → (g3) %s" % (lab, nx, nh, "○" if len(nh) <= len(nx) else "×"))

# ---------------- 【3】並べるだけ(登録が求める行) ----------------
P("\n【3】並べるだけ(合否に使わない)")
def four(rs):
    c = collections.Counter((r["w240"], r["w330"]) for r in rs); return "両方勝ち %d / 240 だけ %d / 330 だけ %d / 両方負け %d(%d 本)" % (c[(1, 1)], c[(1, 0)], c[(0, 1)], c[(0, 0)], len(rs))
P("  4 通り: 全体 " + four(OK)); P("          前の時期 " + four([r for r in OK if early(r["d"])])); P("          後の時期 " + four([r for r in OK if late(r["d"])])); P("          帯 2.5〜4 " + four([r for r in OK if r["bd"] == 1]))
def line(nm, flt_d=None, flt_r=None, recs=None):
    a, _, n = rate_of(flt_d, flt_r, "w330", recs); b, _, _ = rate_of(flt_d, flt_r, "w240", recs)
    if not n: P("  %-22s 0 夜" % nm); return
    dv = Dvals(flt_d, flt_r, recs=recs); dm_, ds_, _ = msd(dv)
    rs = [r for r in (OK if recs is None else recs) if (flt_r is None or flt_r(r)) and (flt_d is None or flt_d(r["d"]))]
    ds = sorted(r["d"] for r in rs)
    P("  %-22s %4d 夜 %4d 本(%s〜%s)330 分 %s / 240 分 %s / D %+.4f" % (nm, n, len(rs), ds[0], ds[-1], pc(a), pc(b), dm_))
for p, _, _ in MAIN: line(p, flt_r=lambda r, p=p: r["p"] == p)
for i in range(4): line("帯 " + BN[i], flt_r=lambda r, i=i: r["bd"] == i)
for y in sorted({d.year for d in DAYS}): line("%d 年" % y, flt_d=lambda d, y=y: d.year == y)
line("夏", flt_d=dst); line("冬", flt_d=lambda d: not dst(d))
CALS, OKS, NOBS = build(SIDE)
P("  フランの組: 暦 %d 本 → 足のそろう %d 本・%d 夜、足なし %d" % (len(CALS), len(OKS), len({r["d"] for r in OKS}), len(NOBS)))
line("USDCHF+GBPCHF", recs=OKS); line("USDCHF", flt_r=lambda r: r["p"] == "USDCHF", recs=OKS); line("GBPCHF", flt_r=lambda r: r["p"] == "GBPCHF", recs=OKS)
sdv = Dvals(recs=OKS); a_, b_, c_ = msd(sdv); P("     フランの組の zD %+.2f(%d 夜)" % (a_ / (b_ / math.sqrt(c_)), c_))
# ゴトー日・休業日
def us_hol(y):
    def nth(m, wd, k): a = dt.date(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (k - 1))
    S = {nth(1, 0, 3), nth(2, 0, 3), nth(9, 0, 1), nth(10, 0, 2), nth(11, 3, 4)}
    m = dt.date(y, 5, 31); S.add(m - dt.timedelta(days=m.weekday()))
    for mm, dd in ((1, 1), (7, 4), (11, 11), (12, 25)) + (((6, 19),) if y >= 2021 else ()):
        x = dt.date(y, mm, dd); S.add(x + dt.timedelta(days=1) if x.weekday() == 6 else x)
    return S
if TOLIVE:
    sys.path.insert(0, TOLIVE)
    try:
        import to_live as TL
        thu = lambda d: d + dt.timedelta(days=1)
        go = lambda d: bool(TL.is_gotobi(thu(d)))
        line("判定の日がゴトー日", flt_d=go); line("ゴトー日でない", flt_d=lambda d: not go(d))
        jph = getattr(TL, "is_jp_holiday", None)
        if jph:
            hol = lambda d: bool(jph(d) or jph(thu(d)) or d in us_hol(d.year) or thu(d) in us_hol(thu(d).year))
            line("水/木が日米の休業日", flt_d=hol); line("それ以外", flt_d=lambda d: not hol(d))
    except Exception as e:
        P("  to_live の読み込みに失敗:", repr(e))
    sys.path.pop(0)
# 12/23〜1/3
EXR = []
for d in wednesdays():
    if excl(d):
        for p, h, l in MAIN:
            r = trade(p, h, l, d)
            if isinstance(r, dict): EXR.append(r)
line("12/23〜1/3 の夜", recs=EXR)
# 価格の側
def side_rate(h, fe, fx, rnd):
    D = collections.defaultdict(list)
    for r in OK:
        e = fe(r); x = fx(r, h); D[r["d"]].append(1 if round(x, rnd) < round(e, rnd) else 0)
    return msd([sum(v) / len(v) for v in D.values()])[0]
for h in (240, 330):
    P("  %d 分: 厳しい側 %s / 中値どうし(3 桁に丸め)%s・(4 桁)%s・(丸めなし)%s / 買値どうし %s / 売値どうし %s" % (h, pc(rate_of(key="w%d" % h)[0]),
      pc(side_rate(h, lambda r: (r["eb"] + r["ea"]) / 2, lambda r, h: (r["b%d" % h] + r["a%d" % h]) / 2, 3)), pc(side_rate(h, lambda r: (r["eb"] + r["ea"]) / 2, lambda r, h: (r["b%d" % h] + r["a%d" % h]) / 2, 4)),
      pc(side_rate(h, lambda r: (r["eb"] + r["ea"]) / 2, lambda r, h: (r["b%d" % h] + r["a%d" % h]) / 2, 9)),
      pc(side_rate(h, lambda r: r["eb"], lambda r, h: r["b%d" % h], 3)), pc(side_rate(h, lambda r: r["ea"], lambda r, h: r["a%d" % h], 3))))
    tie = [r for r in OK if round(r["a%d" % h], 3) == round(r["eb"], 3)]; P("      同値(判定の売値 = 建ての買値): %d 本(%.2f%%)" % (len(tie), 100 * len(tie) / len(OK)))
for h in (360, 480):
    rs = [r for r in OK if r["w%d" % h] is not None]; a, _, n = rate_of(key="w%d" % h, recs=rs); P("  %d 分後: %s(%d 夜・%d 本)" % (h, pc(a), n, len(rs)))
Y = collections.defaultdict(float)
for r in OK: Y[r["d"]] += (0.785 if r["w240"] else -1) + (0.90 if r["w330"] else -1)
yf, yd = path(Y); P("  列 Y(240 分と 330 分を 1 ずつ): 最後 %+.3f / 落ち込み %.3f = %.2f、マイナスの年 %s" % (yf, yd, yf / yd, negy(Y)))
Z = collections.defaultdict(float)
for r in OK: Z[r["d"]] += (0.90 if r["w330"] else -1)
zf, zd = path(Z); P("  330 分だけの列: 最後 %+.3f / 落ち込み %.3f = %.2f、マイナスの年 %s" % (zf, zd, zf / zd, negy(Z)))

# ---------------- 【4】登録の外(あら探し) ----------------
P("\n" + "=" * 110); P("【4】登録の外(あら探し)。合否には使わない。条件を取り直すものではない"); P("=" * 110)
P("\n[A1] 満たした条件は 1〜2 本で決まっていないか(線との差を夜の数で)")
P("   (b) 全体 %+.1f 夜 / (c) 前 %+.1f・後 %+.1f・直近 12 か月 %+.1f・夏 %+.1f・冬 %+.1f 夜 / (d) 線まで %.1f 夜ぶん / (e) 後の線まで %.1f 夜ぶん" % ((m3 - LINE) * n3, *[(rate_of(flt_d=f)[0] - BE) * rate_of(flt_d=f)[2] for f in (early, late, last12, dst, lambda d: not dst(d))], (m3 - cm - 0.08) * n3, (m3 - (msd([FK[k][0] for k in KB])[0] + 2 * floor)) * n3))
P("   外れた条件: 帯 2.5〜4 は線まで %.2f 夜ぶん足りない(54.63%% の線までは %.2f 夜ぶん)" % ((LINE - bm3) * bn3, (0.5463 - bm3) * bn3))
m12, _, n12 = rate_of(flt_d=last12); miss12 = [d for d in alln if last12(d)]
P("   直近 12 か月: %d 夜で %s。足の無い水曜が %d 夜(%s〜%s)。それが全部負けなら %s(差×夜 %+.2f)、分岐どおり(52.63%%)なら %s" % (n12, pc(m12), len(miss12), miss12[0], miss12[-1], pc(m12 * n12 / (n12 + len(miss12))), (m12 * n12 / (n12 + len(miss12)) - BE) * (n12 + len(miss12)), pc((m12 * n12 + BE * len(miss12)) / (n12 + len(miss12)))))
P("\n[A2] 帯 2.5〜4 の中身(外れた条件はどこで決まっているか)")
B1 = [r for r in OK if r["bd"] == 1]
for nm, f in [("前の時期", lambda r: early(r["d"])), ("後の時期", lambda r: late(r["d"])), ("夏", lambda r: dst(r["d"])), ("冬", lambda r: not dst(r["d"]))] + [(p, (lambda r, p=p: r["p"] == p)) for p, _, _ in MAIN] + [("%d 年" % y, (lambda r, y=y: r["d"].year == y)) for y in sorted({r["d"].year for r in B1})]:
    line("帯2.5〜4 " + nm, flt_r=lambda r, f=f: r["bd"] == 1 and f(r))
se = bsd3 / math.sqrt(bn3); P("   帯の 330 分 %s ± %.2fpt(標準誤差)。線 56.63%% は %.2f 標準誤差の上。240 分との差 %.2fpt" % (pc(bm3), 100 * se, (LINE - bm3) / se, 100 * (bm3 - bm2)))
bv3 = nightvals(B1, lambda r: r["w330"]); bv2 = nightvals(B1, lambda r: r["w240"]); dd = [bv3[d] - bv2[d] for d in bv3]; a_, b_, c_ = msd(dd)
P("   帯の中の夜ごとの(330 − 240)の平均 %+.4f、z %+.2f(%d 夜)" % (a_, a_ / (b_ / math.sqrt(c_)), c_))
P("   年を 1 つ除いた時の帯の 330 分: " + ", ".join("%d 抜き %s" % (y, pc(rate_of(flt_d=lambda d, y=y: d.year != y, flt_r=lambda r: r["bd"] == 1)[0])) for y in sorted({r["d"].year for r in B1})))
P("\n[A3] 年・月のかたより(全体)")
P("   年を 1 つ除いた時の全体: " + ", ".join("%d 抜き %s/z%+.2f" % (y, pc(a), zval(a, b, c, BE)) for y in sorted({d.year for d in DAYS}) for a, b, c in [rate_of(flt_d=lambda d, y=y: d.year != y)]))
for mth in range(1, 13): line("%2d 月" % mth, flt_d=lambda d, mth=mth: d.month == mth)
yr = {y: rate_of(flt_d=lambda d, y=y: d.year == y)[0] for y in sorted({d.year for d in DAYS})}
P("   330 分が分岐 52.63%% を超える年 %d / %d、56.63%% 以上の年 %d。240 分より高い年: %s" % (sum(v > BE for v in yr.values()), len(yr), sum(v >= LINE for v in yr.values()), [y for y in yr if yr[y] > rate_of(flt_d=lambda d, y=y: d.year == y, key="w240")[0]]))
P("   通貨の数の重み: 前の時期は 1 夜 = 1 通貨(%d 夜のうち複数通貨の夜 %d)、後の時期は 1 夜平均 %.2f 通貨" % (sum(map(early, DAYS)), sum(1 for d in DAYS if early(d) and sum(r["d"] == d for r in OK) > 1), sum(late(r["d"]) for r in OK) / sum(map(late, DAYS))))
P("   本数こみの率: 330 分 %s・240 分 %s" % (pc(sum(r["w330"] for r in OK) / len(OK)), pc(sum(r["w240"] for r in OK) / len(OK))))
P("\n[A4] 買値・売値の差と、売値<買値 の足")
for nm, f in (("全体", lambda r: True), ("夏", lambda r: dst(r["d"])), ("冬", lambda r: not dst(r["d"])), ("前の時期", lambda r: early(r["d"])), ("後の時期", lambda r: late(r["d"]))):
    rs = [r for r in OK if f(r)]
    P("   %-6s 差の平均 pip: 建て %.2f / 240 分 %.2f / 330 分 %.2f(中央値 %.2f / %.2f / %.2f)" % (nm, *[np.mean([(r[a] - r[b]) * 100 for r in rs]) for a, b in (("ea", "eb"), ("a240", "b240"), ("a330", "b330"))], *[np.median([(r[a] - r[b]) * 100 for r in rs]) for a, b in (("ea", "eb"), ("a240", "b240"), ("a330", "b330"))]))
neg = [r for r in OK if r["ea"] < r["eb"] or r["a240"] < r["b240"] or r["a330"] < r["b330"]]
P("   売値<買値 の足を使う本 %d: " % len(neg) + "; ".join("%s %s(建 %+.1f/240 %+.1f/330 %+.1f pip、240 %s・330 %s)" % (r["d"], r["p"], (r["ea"] - r["eb"]) * 100, (r["a240"] - r["b240"]) * 100, (r["a330"] - r["b330"]) * 100, "勝" if r["w240"] else "負", "勝" if r["w330"] else "負") for r in neg))
flip = 0
for r in neg:
    eb = min(r["eb"], r["ea"]);
    for h in (240, 330):
        if (1 if round(max(r["a%d" % h], r["b%d" % h]), 3) < round(eb, 3) else 0) != r["w%d" % h]: flip += 1
P("   その足で「建て = 低い方・判定 = 高い方」に直すと勝ち負けが変わる数: %d" % flip)
for adv in (0.5, 1.0):
    D = collections.defaultdict(list); D2 = collections.defaultdict(list)
    for r in OK:
        D[r["d"]].append(1 if round(r["a330"] + adv / 100, 3) < round(r["eb"], 3) else 0); D2[r["d"]].append(1 if round(r["a240"] + adv / 100, 3) < round(r["eb"], 3) else 0)
    P("   さらに %.1f pip 不利: 330 分 %s / 240 分 %s" % (adv, pc(msd([sum(v) / len(v) for v in D.values()])[0]), pc(msd([sum(v) / len(v) for v in D2.values()])[0])))
P("   値幅の小さい勝ち負け(判定の売値 − 建ての買値 が ±3 pip 以内): 330 分 %d 本(%.1f%%)、240 分 %d 本(%.1f%%)" % (sum(abs(r["a330"] - r["eb"]) * 100 <= 3 for r in OK), 100 * sum(abs(r["a330"] - r["eb"]) * 100 <= 3 for r in OK) / len(OK), sum(abs(r["a240"] - r["eb"]) * 100 <= 3 for r in OK), 100 * sum(abs(r["a240"] - r["eb"]) * 100 <= 3 for r in OK) / len(OK)))
P("   値幅の平均(建ての買値 − 判定の売値、pip。+ は下げ): 240 分 %+.2f(中央値 %+.2f)/ 330 分 %+.2f(中央値 %+.2f)" % (np.mean([(r["eb"] - r["a240"]) * 100 for r in OK]), np.median([(r["eb"] - r["a240"]) * 100 for r in OK]), np.mean([(r["eb"] - r["a330"]) * 100 for r in OK]), np.median([(r["eb"] - r["a330"]) * 100 for r in OK])))
P("\n[A5] 建て・判定が遅れた時(同じ夜・同じ通貨。足が無い本はその列からだけ外す)")
def shifted(de, dx):
    D3 = collections.defaultdict(list); D2 = collections.defaultdict(list); n = 0
    for r in OK:
        t0 = ny17(r["d"]) - 70 + de; e = px(r["p"], t0); x2 = px(r["p"], t0 + 240 + dx); x3 = px(r["p"], t0 + 330 + dx)
        if e is None or x2 is None or x3 is None: continue
        n += 1; D3[r["d"]].append(1 if round(x3[1], 3) < round(e[0], 3) else 0); D2[r["d"]].append(1 if round(x2[1], 3) < round(e[0], 3) else 0)
    a = msd([sum(v) / len(v) for v in D3.values()]); b = msd([sum(v) / len(v) for v in D2.values()])
    Bv = collections.defaultdict(list)
    return a[0], b[0], n
for de in (-10, -5, -2, -1, 1, 2, 5, 10, 20, 30):
    a, b, n = shifted(de, 0); P("   建てが %+d 分(長さは同じ): 330 分 %s / 240 分 %s(%d 本)" % (de, pc(a), pc(b), n))
for dx in (-5, -2, -1, 1, 2, 5):
    a, b, n = shifted(0, dx); P("   判定だけ %+d 分: 330 分 %s / 240 分 %s(%d 本)" % (dx, pc(a), pc(b), n))
P("\n[A6] 足の無い夜は偶然か")
P("   足なし %d 本の月ごと: %s / 年ごと: %s" % (len(NOBAR), dict(sorted(collections.Counter(d.month for d, _ in NOBAR).items())), dict(sorted(collections.Counter(d.year for d, _ in NOBAR).items()))))
P("   全部落ちる 20 夜のうち夏時間 %d 夜、後の時期 %d 夜、直近 12 か月 %d 夜" % (sum(dst(d) for d in alln), sum(late(d) for d in alln), sum(last12(d) for d in alln)))
line("5〜8 月(足のある年)", flt_d=lambda d: 5 <= d.month <= 8); line("5〜8 月・後の時期", flt_d=lambda d: 5 <= d.month <= 8 and late(d)); line("9〜4 月・後の時期", flt_d=lambda d: not (5 <= d.month <= 8) and late(d))
ma, _, na = rate_of(); la, _, nl = rate_of(flt_d=late); s58 = rate_of(flt_d=lambda d: 5 <= d.month <= 8 and late(d))[0]
P("   20 夜が全部負けなら全体 %s(z は出さない)、後の時期の 5〜8 月の率(%s)で入れば全体 %s" % (pc(ma * na / (na + 20)), pc(s58), pc((ma * na + s58 * 20) / (na + 20))))
bandmiss = collections.Counter()
for d, p in NOBAR:
    g = gap(*LEG[p], d)
    # 建ての足が無いので幅は近くの足で概算(その夜の前の最後の足)
    m, b, a = BAR[p]; i = int(np.searchsorted(m, ny17(d) - 70)) - 1
    if i >= 0: bandmiss[BN[band(g / 100 * (b[i] + a[i]) / 2 * 3 / 365 * 100)]] += 1
P("   足なしの本の帯(直前の足の中値で概算): %s" % dict(bandmiss))
P("\n[A7] 台帳が先に見ていたものとの重なり(240 分との重なり)")
c = collections.Counter((r["w240"], r["w330"]) for r in OK); same = (c[(1, 1)] + c[(0, 0)]) / len(OK)
p2 = sum(r["w240"] for r in OK) / len(OK); p3 = sum(r["w330"] for r in OK) / len(OK); phi = (c[(1, 1)] / len(OK) - p2 * p3) / math.sqrt(p2 * (1 - p2) * p3 * (1 - p3))
P("   本単位: 勝ち負けが同じ %.1f%%(%d / %d)、相関(ファイ)%.3f。240 分で勝った %d 本のうち 330 分も勝ち %.1f%%、240 分で負けた %d 本のうち 330 分で勝ち %.1f%%" % (100 * same, c[(1, 1)] + c[(0, 0)], len(OK), phi, c[(1, 1)] + c[(1, 0)], 100 * c[(1, 1)] / (c[(1, 1)] + c[(1, 0)]), c[(0, 1)] + c[(0, 0)], 100 * c[(0, 1)] / (c[(0, 1)] + c[(0, 0)])))
nvsame = sum(1 for d in DAYS if NV3[d] == NV2[d]); x = np.array([NV2[d] for d in DAYS]); y = np.array([NV3[d] for d in DAYS])
P("   夜単位: 夜の値が同じ夜 %d / %d、相関 %.3f。入れ替わりの本: 240 だけ勝ち %d・330 だけ勝ち %d(差 %d 本、符号検定の z %+.2f)" % (nvsame, N, float(np.corrcoef(x, y)[0, 1]), c[(1, 0)], c[(0, 1)], c[(1, 0)] - c[(0, 1)], (c[(0, 1)] - c[(1, 0)]) / math.sqrt(c[(0, 1)] + c[(1, 0)])))
# 240→330 の 90 分だけの向き(中値どうし)。水曜と月火木
def leg90(rs):
    D = collections.defaultdict(list)
    for r in rs: D[r["d"]].append(1 if (r["b330"] + r["a330"]) < (r["b240"] + r["a240"]) else 0)
    return msd([sum(v) / len(v) for v in D.values()])
for nm, f in (("全体", lambda r: True), ("夏(08:50→10:20 JST。仲値をまたぐ)", lambda r: dst(r["d"])), ("冬(09:50→11:20 JST)", lambda r: not dst(r["d"])), ("後の時期", lambda r: late(r["d"])), ("帯 2.5〜4", lambda r: r["bd"] == 1)):
    a = leg90([r for r in OK if f(r)]); b = leg90([r for r in CMP if f(r)])
    P("   240→330 分の 90 分だけの下げの率(中値どうし)%-32s 水曜 %s(%d 夜)/ 月火木 %s(%d 日)" % (nm, pc(a[0]), a[2], pc(b[0]), b[2]))
cD = collections.defaultdict(list); cD2 = collections.defaultdict(list)
for t in CMP: cD[t["d"]].append(t["w330"]); cD2[t["d"]].append(t["w240"])
P("   月火木の 330 分 %s / 240 分 %s(同じ日・同じ数え方)。水曜は 330 分 %s / 240 分 %s → 水曜の上乗せ: 240 分 %+.2fpt・330 分 %+.2fpt" % (pc(cm), pc(cm2), pc(m3), pc(m2), 100 * (m2 - cm2), 100 * (m3 - cm)))
P("   帯ごとの水曜 − 月火木(330 分。月火木はその日の幅ではなく、同じ週の水曜の帯で分ける):")
wb = {(r["d"], r["p"]): r["bd"] for r in OK}
for i in range(4):
    xs = collections.defaultdict(list)
    for t in CMP:
        wd = t["d"] + dt.timedelta(days=2 - t["d"].weekday())
        if wb.get((wd, t["p"])) == i: xs[t["d"]].append(t["w330"])
    a, _, n = msd([sum(v) / len(v) for v in xs.values()]); w = rate_of(flt_r=lambda r, i=i: r["bd"] == i)
    P("      帯 %-8s 水曜 %s(%d 夜)/ 月火木 %s(%d 日)/ 差 %+.2fpt" % (BN[i], pc(w[0]), w[2], pc(a), n, 100 * (w[0] - a)))
P("\n[A8] にせの時刻の中身(時間帯のくせ)")
P("   前: " + " ".join("%d:%.1f" % (k, 100 * FK[k][0]) for k in KF)); P("   後: " + " ".join("+%d:%.1f" % (k, 100 * FK[k][0]) for k in KB)); P("   火曜の後: " + " ".join("+%d:%.1f" % (k, 100 * FKT[k][0]) for k in KB))
P("   建て時刻のまわり(登録の外): " + " ".join("%+d:%.1f" % (k, 100 * fake(OK, k)[0]) for k in (-330, -300, -240, -180, -120, -100, -85, -70, -55, -40, -25, -10, 0, 15, 30, 45)))
P("\n[A9] 倍率の置き方への感度(計算し直しではなく、線の位置を見るだけ)")
for po in (1.80, 1.82, 1.85, 1.90, 1.95, 2.00, 2.024):
    dv = [po * NV3[d] - P240 * NV2[d] for d in DAYS]; a, b, n = msd(dv)
    P("   330 分の倍率が %.3f なら: 分岐 %s、全体の差 %+.2fpt、帯 2.5〜4 の差 %+.2fpt、D %+.4f(zD %+.2f)" % (po, pc(1 / po), 100 * (m3 - 1 / po), 100 * (bm3 - 1 / po), a, a / (b / math.sqrt(n))))
P("   夜あたりの見込み(賭け金 1 あたり): 330 分 %+.4f(1.90)・240 分 %+.4f(1.785)・240 分 %+.4f(1.819)。帯 2.5〜4: 330 分 %+.4f・240 分 %+.4f" % (P330 * m3 - 1, P240 * m2 - 1, P240B * m2 - 1, P330 * bm3 - 1, P240 * bm2 - 1))
P("\n[A10] 今の水準に近い所(後の時期・直近)での 330 − 240")
for nm, f in (("後の時期", late), ("直近 12 か月", last12), ("2025〜2026", lambda d: d.year >= 2025)):
    dv = Dvals(flt_d=f); a, b, n = msd(dv); P("   %-10s D %+.4f(zD %+.2f、%d 夜)" % (nm, a, a / (b / math.sqrt(n)), n))
if TOLIVE:
    left = [x for x in ("__pycache__", "to_config.json") if os.path.exists(os.path.join(TOLIVE, x))]
    P("\n   to_live のフォルダに残したもの: %s" % (left or "なし"))
P("\n終わり")

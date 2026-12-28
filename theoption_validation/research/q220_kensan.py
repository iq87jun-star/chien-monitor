#!/usr/bin/env python3
# Q220 突き合わせと攻め(Q220_rec)。登録の文面だけから作り直した 3 本目の計算。
# 使い方: python3 -I -B q220_rec.py --fxcm DIR --fxcm-old DIR --rates policy_rates.json --daylist q220_usdjpy_roll_days.txt --cache my.npz
# 勝ち負けは 1 つも数えない(登録: (a) を満たさなければ (b)〜(e) は計算しない)。
import sys; sys.dont_write_bytecode = True
import argparse, csv, gzip, io, json, os, re, datetime as dt, math, glob
import numpy as np

D = dt.date; ONE = dt.timedelta(days=1)
def nth(y, m, wd, k):
    d = D(y, m, 1); d += dt.timedelta(days=(wd - d.weekday()) % 7); return d + dt.timedelta(days=7 * (k - 1))
def last(y, m, wd):
    d = D(y + (m == 12), m % 12 + 1, 1) - ONE
    while d.weekday() != wd: d -= ONE
    return d
SPRING = {2018: 21, 2019: 21, 2022: 21, 2023: 21, 2024: 20, 2025: 20, 2026: 20}
AUTUMN = {2018: 23, 2019: 23, 2022: 23, 2023: 23, 2024: 22, 2025: 23, 2026: 23}
def eqx(y, sp):
    t = SPRING if sp else AUTUMN
    if y in t: return t[y]
    return int((20.8431 if sp else 23.2488) + 0.242194 * (y - 1980) - (y - 1980) // 4)   # 門の外の年(合否に関係なし)
_jp = {}
def jp_hol(y):
    if y in _jp: return _jp[y]
    h = {D(y, 1, 1), nth(y, 1, 0, 2), D(y, 2, 11), D(y, 3, eqx(y, 1)), D(y, 4, 29), D(y, 5, 3), D(y, 5, 4), D(y, 5, 5),
         nth(y, 9, 0, 3), D(y, 9, eqx(y, 0)), D(y, 11, 3), D(y, 11, 23)}
    if y <= 2018: h.add(D(y, 12, 23))
    if y >= 2020: h.add(D(y, 2, 23))
    if y == 2020: h |= {D(y, 7, 23), D(y, 7, 24), D(y, 8, 10)}
    elif y == 2021: h |= {D(y, 7, 22), D(y, 7, 23), D(y, 8, 8)}
    else:
        h |= {nth(y, 7, 0, 3), nth(y, 10, 0, 2)}
        if y >= 2016: h.add(D(y, 8, 11))
    if y == 2019: h |= {D(y, 4, 30), D(y, 5, 1), D(y, 5, 2), D(y, 10, 22)}
    r, a = nth(y, 9, 0, 3), D(y, 9, eqx(y, 0))
    if (a - r).days == 2: h.add(r + ONE)                       # 国民の休日
    for d in sorted(h):                                         # 振替休日(祝日だけ)
        if d.weekday() == 6:
            s = d + ONE
            while s in h: s += ONE
            h.add(s)
    h |= {D(y, 12, 31), D(y, 1, 2), D(y, 1, 3)}                 # 銀行の休み
    _jp[y] = h; return h
_us = {}
def us_hol(y):
    if y in _us: return _us[y]
    h = [D(y, 1, 1), nth(y, 1, 0, 3), nth(y, 2, 0, 3), last(y, 5, 0), D(y, 7, 4), nth(y, 9, 0, 1), nth(y, 10, 0, 2), D(y, 11, 11), nth(y, 11, 3, 4), D(y, 12, 25)]
    if y >= 2021: h.append(D(y, 6, 19))
    s = set()
    for d in h: s.add(d + ONE if d.weekday() == 6 else d)
    _us[y] = s; return s
def jp_biz(d): return d.weekday() < 5 and d not in jp_hol(d.year)
def us_biz(d): return d.weekday() < 5 and d not in us_hol(d.year)
def VA(t):
    a = t + ONE
    while not jp_biz(a): a += ONE
    v = a + ONE
    while not (jp_biz(v) and us_biz(v)): v += ONE
    return v
def VB(t):
    v = VA(t)
    while True:
        if jp_biz(v) and us_biz(v) and any(us_biz(t + dt.timedelta(days=i)) for i in range(1, (v - t).days)): return v
        v += ONE
def nxt(d):
    d += ONE
    while d.weekday() > 4: d += ONE
    return d
def nroll(d, V=VA): return (V(nxt(d)) - V(d)).days
def dst(d): return nth(d.year, 3, 6, 2) <= d < nth(d.year, 11, 6, 1)
def yearend(d): return (d.month == 12 and d.day >= 23) or (d.month == 1 and d.day <= 3)

def load(dirs, cache, log):
    if os.path.exists(cache):
        z = np.load(cache); return z["t"], z["v"]
    T, V, bad = [], [], []
    files = []
    for i, dd in enumerate(dirs): files += [(i, f) for f in sorted(glob.glob(os.path.join(dd, "USDJPY_*.csv.gz")))]
    for i, f in files:
        try:
            raw = gzip.open(f, "rb").read().decode("utf-8", "replace")
        except Exception as e:
            bad.append(os.path.basename(f) + " 読めない"); continue
        k = 0
        for ln in raw.splitlines()[1:]:
            p = ln.strip().split(",")
            if len(p) < 9: continue
            try:
                s = p[0]; t = (D(int(s[6:10]), int(s[0:2]), int(s[3:5])).toordinal() - 719163) * 1440 + int(s[11:13]) * 60 + int(s[14:16])
                v = (float(p[1]), float(p[4]), float(p[5]), float(p[8]))
            except Exception: continue
            T.append(t); V.append(v + (i,)); k += 1
        if k == 0: bad.append(os.path.basename(f) + " 中身なし")
    t = np.array(T, dtype=np.int64); v = np.array(V)
    o = np.lexsort((v[:, 4], t)); t, v = t[o], v[o]            # 同じ分は fxcm(0)を残す
    keep = np.r_[True, t[1:] != t[:-1]]
    log("  ファイル %d 個、読めた足 %d 本、同じ分の重なり %d 本を落とした。空・読めない: %s" % (len(files), len(t), int((~keep).sum()), bad or "無し"))
    t, v = t[keep], v[keep, :4]
    np.savez(cache, t=t, v=v); return t, v

def med(x): return float(np.median(x)) if len(x) else float("nan")
def kbin(N):
    k, c = 0, 0.0
    for i in range(N + 1):
        c += math.comb(N, i) * 0.5 ** N                          # P(X <= i) = P(X < i+1)
        if c <= 0.025: k = i + 1
        else: break
    return k
def rng(x):
    x = sorted(x); k = kbin(len(x))
    return (x[k - 1], x[-k], k) if k >= 1 else (float("nan"), float("nan"), 0)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fxcm", required=True); ap.add_argument("--fxcm-old", required=True)
    ap.add_argument("--rates", required=True); ap.add_argument("--daylist", default=""); ap.add_argument("--cache", required=True)
    a = ap.parse_args()
    P = print
    P("=" * 100); P("Q220_rec  USDJPY ロール × 受け渡し日の日数 n — 突き合わせ(3 本目の計算)と攻め。勝ち負けは数えていない"); P("=" * 100)
    P("【0】足")
    t, v = load([a.fxcm, a.fxcm_old], a.cache, P)
    P("  足 %d 本" % len(t))
    idx = {}
    def bar(m):
        i = np.searchsorted(t, m)
        return i if i < len(t) and t[i] == m else -1
    def first(m, k):                                            # m〜m+k 分の最初の足
        i = np.searchsorted(t, m)
        return i if i < len(t) and t[i] <= m + k else -1
    def lastbar(m0, m1):                                        # m0〜m1 の最後の足
        i = np.searchsorted(t, m1, side="right") - 1
        return i if i >= 0 and t[i] >= m0 else -1
    rates = json.load(open(a.rates))
    def rate(c, d):
        s = d.isoformat(); r = None
        for dd, x in rates[c]:
            if dd <= s: r = x
        return r
    def gap(d):
        u, j = rate("USD", d), rate("JPY", d)
        return None if u is None or j is None else u - j
    # ---- 夜
    N = []
    d = D(2012, 1, 2); nfri = 0
    while d <= D(2026, 12, 18):
        g = gap(d)
        if d.weekday() < 5 and g is not None and g >= 2.0 - 1e-9:
            nfri += 1
            if d.weekday() < 4:
                off = 4 if dst(d) else 5
                ny17 = (d.toordinal() - 719163) * 1440 + (17 + off) * 60
                e = first(ny17 - 70, 2); j = first(ny17 - 70 + 240, 2)
                p = bar(ny17 - 1); q = first(ny17, 4)
                N.append(dict(d=d, n=nroll(d), nb=nroll(d, VB), g=g, ny17=ny17, e=e, j=j, p=p, q=q, ye=yearend(d), wd=d.weekday(), dst=dst(d)))
        d += ONE
    core = [x for x in N if not x["ye"]]; hb = [x for x in core if x["e"] >= 0 and x["j"] >= 0]
    P("【1】暦と夜の数(かっこ内は登録)")
    P("  門の中の月〜金 %d(1516。登録の数は 12/31 まで数えている。12/18 までなら 1507)" % nfri)
    P("  門の中・月〜木・年末を除く: 暦 %d(1169)、建てと判定の足あり %d(1085)、夏時間の暦 %d(817)" % (len(core), len(hb), sum(x["dst"] for x in core)))
    ye = [x for x in N if x["ye"]]
    P("  年末: 暦 %d(36)、足あり %d(18)" % (len(ye), sum(1 for x in ye if x["e"] >= 0 and x["j"] >= 0)))
    sets = [("ア 水 n≤1", lambda x: x["wd"] == 2 and x["n"] <= 1, "18/17"), ("イ 水 n=3", lambda x: x["wd"] == 2 and x["n"] == 3, "203/188"),
            ("ウ 水 n≥4", lambda x: x["wd"] == 2 and x["n"] >= 4, "71/66"), ("水 n=2", lambda x: x["wd"] == 2 and x["n"] == 2, "0/0"),
            ("エ 月火木 n≥3", lambda x: x["wd"] != 2 and x["n"] >= 3, "16/15"), ("オ 月火木 n=1", lambda x: x["wd"] != 2 and x["n"] == 1, "772/715"),
            ("カ 月火木 n=0", lambda x: x["wd"] != 2 and x["n"] == 0, "67/63"), ("カ 月火木 n=2", lambda x: x["wd"] != 2 and x["n"] == 2, "22/21")]
    for nm, f, reg in sets:
        P("   %-14s 暦 %4d / 足あり %4d (登録 %s)" % (nm, sum(1 for x in core if f(x)), sum(1 for x in hb if f(x)), reg))
    w = [x for x in hb if x["wd"] != 2 and x["n"] >= 3]
    ww = [(x["d"], x["g"] * (v[x["e"], 0] + v[x["e"], 2]) / 2 * x["n"] / 365) for x in w]
    P("   エ 幅 2.5 以上: %d(14)。外れる夜: %s" % (sum(1 for _, z in ww if z >= 2.5), ["%s 幅 %.3f" % (dd, z) for dd, z in ww if z < 2.5]))
    P("   足の無い夜(年末を除く)%d(84)。n が負の夜 %d" % (len(core) - len(hb), sum(1 for x in N if x["n"] < 0)))
    P("   A と B で n が違う夜 %d(55)" % sum(1 for x in core if x["n"] != x["nb"]))
    if a.daylist and os.path.exists(a.daylist):
        txt = open(a.daylist, encoding="utf-8").read(); mine = {x["d"].isoformat(): x for x in N}
        tot = bad = 0
        for dd, nn in re.findall(r"(\d{4}-\d\d-\d\d)\([月火水木],n(\d+)\)", txt):
            tot += 1; bad += (dd not in mine or mine[dd]["n"] != int(nn))
        for dd, na, nb_ in re.findall(r"(\d{4}-\d\d-\d\d)\([月火水木],A(\d+),B(\d+)\)", txt):
            tot += 1; bad += (dd not in mine or mine[dd]["n"] != int(na) or mine[dd]["nb"] != int(nb_))
        P("   登録に付いた日付の一覧(q220_usdjpy_roll_days.txt)の %d 件と、こちらの n の食い違い: %d 件" % (tot, bad))
    # ---- 手順 0(登録どおり)
    S = [x for x in core if x["p"] >= 0 and x["q"] >= 0]
    for x in S:
        p, q = v[x["p"]], v[x["q"]]
        th = x["g"] / 100 * (p[1] + p[3]) / 2 / 365 * 100       # 1 日分の理論幅(pip)
        x["th"] = th
        x["rb"] = (p[1] - q[0]) * 100 / th; x["ra"] = (p[3] - q[2]) * 100 / th; x["rm"] = (x["rb"] + x["ra"]) / 2
    G = lambda x: min(x["n"], 4); GL = ["n=0", "n=1", "n=2", "n=3", "n≥4"]
    P("=" * 100); P("【(a) 手順 0】登録どおり: 16:59 の足の終値 − 17:00〜17:04 の最初の足の始値"); P("=" * 100)
    P("  夜 %d(1021)。n ごと %s(68・675・21・185・72)。水曜だけ n≤1 %d(16)・n=3 %d(179)・n≥4 %d(64)" % (
        len(S), [sum(1 for x in S if G(x) == g) for g in range(5)], sum(1 for x in S if x["wd"] == 2 and x["n"] <= 1),
        sum(1 for x in S if x["wd"] == 2 and x["n"] == 3), sum(1 for x in S if x["wd"] == 2 and x["n"] >= 4)))
    M = {}
    for g in range(5):
        R = [x for x in S if G(x) == g]
        M[g] = [med([x[k] for x in R]) for k in ("rb", "ra", "rm")]
        lo, hi, k = rng([x["rm"] for x in R])
        P("   %s N=%3d r の中央値 買値 %.4f 売値 %.4f 中値 %.4f / 中値の 95%% の範囲 %.4f〜%.4f(k=%d)/ %s〜%s" % (GL[g], len(R), M[g][0], M[g][1], M[g][2], lo, hi, k, R[0]["d"], R[-1]["d"]))
    nz = sum(1 for x in S if abs(x["rb"]) > 1e-12 or abs(x["ra"]) > 1e-12)
    P("   段差が 0 でない夜(買値か売値のどちらか): %d / %d" % (nz, len(S)))
    c = [M[1][i] - 1 for i in range(3)]
    a1 = all(M[0][i] < M[1][i] < M[3][i] for i in range(3)) and M[3][2] < M[4][2]
    lo, hi, k = rng([x["rm"] for x in S if G(x) == 0])
    a2 = (lo <= c[2] <= hi) and hi < M[1][2]
    a3 = (2.0 <= M[3][2] - c[2] <= 4.0) and (M[4][2] - c[2] >= 3.0)
    P("   c(中値)= %.4f。 (a1) 順番 n0<n1<n3(買・売・中)と中値 n3<n≥4: %s / (a2) n=0 の範囲 %.4f〜%.4f が c を含み、上の端 < n=1 の中央値 %.4f: %s / (a3) n=3−c = %.4f(2.0〜4.0)、n≥4−c = %.4f(3.0 以上): %s" % (
        c[2], "満たす" if a1 else "満たさない", lo, hi, M[1][2], "満たす" if a2 else "満たさない", M[3][2] - c[2], M[4][2] - c[2], "満たす" if a3 else "満たさない"))
    okA = a1 and a2 and a3
    P("   ⇒ (a) %s" % ("満たす" if okA else "満たさない → 登録どおり (b)〜(e) は計算せず中止。記録は「暦か測り方が確かめられない」"))
    if okA:
        P("   (a) を満たした場合の (b)〜(e) はこの台本には入れていない。Q220_a / Q220_b の台本で計算すること。");
    # ================= ここから下は登録の外(攻め)。合否には使わない =================
    P(""); P("=" * 100); P("【攻め】ここから下は全部、登録の外。合否には使わない。勝ち負けは数えていない"); P("=" * 100)
    P("[攻め 1] 「始値 = 前の足の終値」は本当か(年ごと。となりの分の足だけ / 2 分以上あいた後の足)")
    same = (v[1:, 0] == v[:-1, 1]) & (v[1:, 2] == v[:-1, 3]); adj = (t[1:] - t[:-1]) == 1
    yrs = np.array([(dt.date(1970, 1, 1) + dt.timedelta(minutes=int(m))).year for m in t[1::50000]])  # 目安だけ
    yr_of = lambda m: (dt.datetime(1970, 1, 1) + dt.timedelta(minutes=int(m))).year
    bounds = [np.searchsorted(t, (D(y, 1, 1).toordinal() - 719163) * 1440) for y in range(2012, 2028)]
    for y, b0, b1 in zip(range(2012, 2027), bounds[:-1], bounds[1:]):
        b0 = max(b0 - 1, 0); s_, a_ = same[b0:b1 - 1], adj[b0:b1 - 1]
        if len(s_) == 0: continue
        gapn = int((~a_).sum())
        P("   %d: となり %8d 組のうち同じ %8d(%.4f%%)/ あいた後 %5d 本のうち同じ %5d" % (y, int(a_.sum()), int((s_ & a_).sum()), 100.0 * (s_ & a_).sum() / max(1, a_.sum()), gapn, int((s_ & ~a_).sum())))
    P("   手順 0 の 1021 夜: 17:00 の足が 17:00 ちょうどの夜 %d、17:01〜04 の夜 %d。どちらも始値は 16:59 の終値と同じ(違う夜 %d)" % (
        sum(1 for x in S if t[x["q"]] == x["ny17"]), sum(1 for x in S if t[x["q"]] != x["ny17"]), nz))
    P("   ⇒ 登録の段差は、相場ではなく足の作りで 0 になる。「n に沿っていない」ことを示した結果ではない。")

    def alt(name, fq, fp=None, show=True, part=None, key=G):
        R = []
        for x in (part if part is not None else core):
            p = x["p"] if fp is None else fp(x)
            if p < 0: continue
            q = fq(x)
            if q < 0: continue
            pv, qv = v[p], v[q]
            th = x["g"] / 100 * (pv[1] + pv[3]) / 2 / 365 * 100
            R.append((key(x), (pv[1] - qv[1]) * 100 / th, (pv[3] - qv[3]) * 100 / th, x))
        m = {}; out = []
        for g in range(5):
            r = [(b + s) / 2 for gg, b, s, _ in R if gg == g]
            m[g] = (med(r), len(r), med([b for gg, b, s, _ in R if gg == g]), med([s for gg, b, s, _ in R if gg == g]), rng(r) if r else (float("nan"),) * 3)
        cc = m[1][0] - 1
        cb, cs = m[1][2] - 1, m[1][3] - 1
        A1 = all(m[0][i] < m[1][i] < m[3][i] for i in (0, 2, 3)) and m[3][0] < m[4][0]
        A2 = (m[0][4][0] <= cc <= m[0][4][1]) and m[0][4][1] < m[1][0]
        A3 = (2.0 <= m[3][0] - cc <= 4.0) and (m[4][0] - cc >= 3.0)
        if show:
            P("   %-34s 夜 %4d | 中値 r 中央値 n0 %+.3f(N%d) n1 %+.3f(N%d) n2 %+.3f(N%d) n3 %+.3f(N%d) n≥4 %+.3f(N%d) | n0 の範囲 %+.3f〜%+.3f | c %+.3f | n3−c %.3f n≥4−c %.3f | a1 %s a2 %s a3 %s" % (
                name, len(R), m[0][0], m[0][1], m[1][0], m[1][1], m[2][0], m[2][1], m[3][0], m[3][1], m[4][0], m[4][1], m[0][4][0], m[0][4][1], cc, m[3][0] - cc, m[4][0] - cc,
                "○" if A1 else "×", "○" if A2 else "×", "○" if A3 else "×"))
        return m, R
    P("")
    P("[攻め 2] 測り方を変えても (a) は通るか(16:59 の足の終値 → 別の足の「終値」。中値。○× は登録の (a1)(a2)(a3) の式をそのまま当てたもの)")
    for k in (0, 1, 2, 4, 9, 14, 29, 59):
        alt("17:%02d までの最後の足の終値" % k if k < 60 else "17:59 までの最後の足の終値", lambda x, k=k: lastbar(x["ny17"], x["ny17"] + k))
    alt("17:00 以降の最初の足の終値", lambda x: x["q"] if x["q"] >= 0 else -1)
    P("   (買値・売値を別々に見た例: 17:04 までの最後の足の終値)")
    m, R = alt("x", lambda x: lastbar(x["ny17"], x["ny17"] + 4), show=False)
    for g in range(5): P("     %s N=%3d 買値 %+.3f 売値 %+.3f 中値 %+.3f 中値の範囲 %+.3f〜%+.3f" % (GL[g], m[g][1], m[g][2], m[g][3], m[g][0], m[g][4][0], m[g][4][1]))
    P("")
    P("[攻め 3] 17:00 だけの動きか(にせの時刻で同じ測り方: X:59 の足の終値 → X+1:04 までの最後の足の終値。中値 r の中央値)")
    for h in (-180, -120, -60, 0, 60, 120, 180):
        alt("NY 17:00 %+4d 分" % h, lambda x, h=h: lastbar(x["ny17"] + h, x["ny17"] + h + 4), fp=lambda x, h=h: bar(x["ny17"] + h - 1))
    P("   同じことを 60 分の長さで(X:59 の足の終値 → 60 分後までの最後の足の終値):")
    for h in (-240, -180, -120, 0, 60, 120):
        alt("NY 17:00 %+4d 分から 60 分" % h, lambda x, h=h: lastbar(x["ny17"] + h, x["ny17"] + h + 59), fp=lambda x, h=h: bar(x["ny17"] + h - 1))
    P("")
    P("[攻め 4] 時期・年・夏冬で同じか(測り方 = 16:59 の終値 → 17:04 までの最後の足の終値。中値 r の中央値と夜の数)")
    parts = [("2018-06〜2019-10", lambda x: x["d"].year <= 2019), ("2022-07〜", lambda x: x["d"].year >= 2022), ("夏時間", lambda x: x["dst"]), ("冬時間", lambda x: not x["dst"]),
             ("水曜だけ", lambda x: x["wd"] == 2), ("月火木だけ", lambda x: x["wd"] != 2)] + [(str(y), lambda x, y=y: x["d"].year == y) for y in (2018, 2019, 2022, 2023, 2024, 2025, 2026)]
    for nm, f in parts:
        alt(nm, lambda x: lastbar(x["ny17"], x["ny17"] + 4), part=[x for x in core if f(x)])
    P("   決まり B の n で分けた場合:")
    alt("決まり B", lambda x: lastbar(x["ny17"], x["ny17"] + 4), key=lambda x: min(x["nb"], 4))
    P("")
    P("[攻め 5] 見送りの水曜(n≤1)と n=3 の水曜は段差で分けられるか(16:59 終値 → 17:04 までの最後の足の終値、中値 r。夜ごと)")
    m, R = alt("x", lambda x: lastbar(x["ny17"], x["ny17"] + 4), show=False, part=[x for x in core if x["wd"] == 2])
    sk = sorted([(x["d"], x["n"], (b + s) / 2) for g, b, s, x in R if x["n"] <= 1])
    P("   n≤1 の水曜 %d 夜: %s" % (len(sk), " ".join("%s(n%d,%+.2f)" % (dd.isoformat(), n_, r) for dd, n_, r in sk)))
    lo, hi, k = rng([r for _, _, r in sk]); m3 = med([(b + s) / 2 for g, b, s, x in R if x["n"] == 3])
    P("   n≤1 の範囲 %+.3f〜%+.3f(k=%d)、中央値 %+.3f / n=3 の水曜の中央値 %+.3f(N=%d)→ 上の端 < n=3 の中央値: %s" % (lo, hi, k, med([r for _, _, r in sk]), m3, sum(1 for g, b, s, x in R if x["n"] == 3), hi < m3))
    P("")
    P("[攻め 6] 売り買いの幅(pip、中央値)。手順 0 の夜")
    def sp(i, o): return (v[i, 2 + o] - v[i, 0 + o]) * 100
    for g in range(5):
        R_ = [x for x in S if G(x) == g]
        l4 = [lastbar(x["ny17"], x["ny17"] + 4) for x in R_]
        P("   %s: 16:59 終値 %.2f / 最初の足の終値 %.2f / 17:04 までの最後の足の終値 %.2f" % (GL[g], med([sp(x["p"], 1) for x in R_]), med([sp(x["q"], 1) for x in R_]), med([sp(i, 1) for i in l4])))
    P("   建ての足・判定の足の始値の幅(足のある 1085 夜。勝ち負けは見ていない):")
    for nm, f in (("夏", lambda x: x["dst"]), ("冬", lambda x: not x["dst"]), ("2018-19", lambda x: x["d"].year <= 2019), ("2022-", lambda x: x["d"].year >= 2022)):
        R_ = [x for x in hb if f(x)]
        P("     %-8s N=%4d 建て %.2f / 判定 %.2f(判定の幅が 5 pip 以上の夜 %d、買値 ≥ 売値の夜 %d)" % (nm, len(R_), med([sp(x["e"], 0) for x in R_]), med([sp(x["j"], 0) for x in R_]),
            sum(1 for x in R_ if sp(x["j"], 0) >= 5), sum(1 for x in R_ if sp(x["j"], 0) <= 0 or sp(x["e"], 0) <= 0)))
    P("")
    P("[攻め 7] 足の欠けは n にかたよっているか(暦 → 建て判定の足あり → 手順 0 の足あり)")
    for g in range(5):
        c0 = [x for x in core if G(x) == g]
        P("   %s: 暦 %3d → 足あり %3d(%.1f%%)→ 手順 0 %3d(%.1f%%)" % (GL[g], len(c0), sum(1 for x in c0 if x["e"] >= 0 and x["j"] >= 0), 100.0 * sum(1 for x in c0 if x["e"] >= 0 and x["j"] >= 0) / len(c0),
                                                         sum(1 for x in c0 if x["p"] >= 0 and x["q"] >= 0), 100.0 * sum(1 for x in c0 if x["p"] >= 0 and x["q"] >= 0) / len(c0)))
    miss = [x for x in hb if not (x["p"] >= 0 and x["q"] >= 0)]
    by = {}
    for x in miss: by[x["d"].year] = by.get(x["d"].year, 0) + 1
    P("   建て判定の足はあるのに手順 0 の足が無い夜 %d: 年ごと %s、うち 16:59 の足が無い %d、17:00〜17:04 の足が無い %d" % (len(miss), by, sum(1 for x in miss if x["p"] < 0), sum(1 for x in miss if x["q"] < 0)))
    by = {}
    for x in core:
        if not (x["e"] >= 0 and x["j"] >= 0): by[x["d"].year] = by.get(x["d"].year, 0) + 1
    P("   建て判定の足が無い 84 夜の年ごと: %s" % by)
    P("")
    P("[参考] 2026-12-30(水): n(A)= %d、n(B)= %d。年末(12/23〜1/3)なので登録の合否の外。" % (nroll(D(2026, 12, 30)), nroll(D(2026, 12, 30), VB)))

if __name__ == "__main__":
    main()

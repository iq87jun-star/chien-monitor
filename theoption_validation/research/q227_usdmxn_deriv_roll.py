#!/usr/bin/env python3
"""Q227: USDMXN の受け渡し日が 3 日以上進む夜の Rise 240 分(Deriv 自身の 1 分足、NY の日付 2025-12-29〜2026-12-24)の手順 0。

使い方(research フォルダから):
  python3 -I -B q227_usdmxn_deriv_roll.py <足のフォルダ> <research フォルダ> <出力フォルダ>
読むもの:
  <足のフォルダ>/frxUSDMXN/ と frxUSDJPY/(UTC の 1 日 = 1 ファイル、<日付>.json.gz。.none は足が返らなかった日の印。リポジトリには入れていない)
  <research>/data/q227_deriv_files_manifest_{frxUSDMXN,frxUSDJPY}.txt、q227_policy_rates_mxn.json、
  q227_usdmxn_roll_n_2025-12-29_2026-12-24.csv(照合だけに使う)、<research>/calendars/policy_rates.json
書くもの(出力フォルダ):
  q227_result.json(全部の数字・休みと金利の表・該当日の一覧)、q227_nights.csv(USDMXN の夜ごとの表)、
  q227_step0_nights.csv(手順 0 の夜ごとの値、2 つの組)、q227_step0_table.csv(手順 0 と、並べるだけの窓・にせの段差・季節・決まり B)
順番: 指紋 → 暦(文面の決まりから作り、表と照合)→ 夜の数の確認 → 手順 0 (a0)(a1)(a2)。
この行は (a2) を外して「中止」になった。登録の決まりで勝ち負けは数えないので、(b)〜(f) を数える部分はこの版に入れていない
(手順 0 を満たした時はそこで止まり、数えない)。建てと判定の足は、有無だけを見て値は読まない。
値は 10 進の文字のまま読み、USDMXN は 1 万倍・USDJPY は 1000 倍の整数にして比べる。r と D は分数(誤差なし)で計算する。
"""
import sys, os, gzip, json, csv, math, hashlib, collections, datetime as dt
from decimal import Decimal
from fractions import Fraction as F
from statistics import median

D = dt.date
ONE = dt.timedelta(days=1)
WD = "月火水木金土日"
P0, P1 = D(2025, 12, 29), D(2026, 12, 24)
SCALE = {"frxUSDMXN": 10000, "frxUSDJPY": 1000}
FP = {"frxUSDMXN": "2b9e474c5b782389", "frxUSDJPY": "376834de2f37dcd0"}
G_A, G_I, G_U, G_E, G_YE, G_FR = "ア", "イ", "ウ", "エ", "年末", "金"


# ---------------------------------------------------------------- 暦
def nth(y, m, wd, k):
    a = D(y, m, 1)
    return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (k - 1))


def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mo, da = divmod(h + l - 7 * m + 114, 31)
    return D(y, mo, da + 1)


def mx_hol(y):
    e = easter(y)
    return {D(y, 1, 1), nth(y, 2, 0, 1), nth(y, 3, 0, 3), e - 3 * ONE, e - 2 * ONE, D(y, 5, 1), D(y, 9, 16),
            D(y, 11, 2), nth(y, 11, 0, 3), D(y, 12, 12), D(y, 12, 25)}


def us_hol(y):
    last_may = max(D(y, 5, k) for k in range(25, 32) if D(y, 5, k).weekday() == 0)
    s = {nth(y, 1, 0, 3), nth(y, 2, 0, 3), last_may, nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)}
    for m, d in ((1, 1), (6, 19), (7, 4), (11, 11), (12, 25)):
        x = D(y, m, d)
        s.add(x + ONE if x.weekday() == 6 else x)      # 日曜は月曜へ、土曜は振替なし
    return s


def jp_hol(y):                                        # 2025〜2027 年だけに使う(Q220 の決まり)
    s = {D(y, 1, 1), nth(y, 1, 0, 2), D(y, 2, 11), D(y, 2, 23), D(y, 3, {2025: 20, 2026: 20, 2027: 21}[y]), D(y, 4, 29),
         D(y, 5, 3), D(y, 5, 4), D(y, 5, 5), nth(y, 7, 0, 3), D(y, 8, 11), nth(y, 9, 0, 3), D(y, 9, 23), nth(y, 10, 0, 2),
         D(y, 11, 3), D(y, 11, 23)}
    for h in sorted(s):
        if h.weekday() == 6:
            x = h + ONE
            while x in s:
                x += ONE
            s.add(x)
    if nth(y, 9, 0, 3) + 2 * ONE == D(y, 9, 23):
        s.add(D(y, 9, 22))
    return s | {D(y, 1, 2), D(y, 1, 3), D(y, 12, 31)}


YRS = (2025, 2026, 2027)
MXH, USH, JPH = (set().union(*(f(y) for y in YRS)) for f in (mx_hol, us_hol, jp_hol))
mx = lambda d: d.weekday() < 5 and d not in MXH
us = lambda d: d.weekday() < 5 and d not in USH
jp = lambda d: d.weekday() < 5 and d not in JPH


def after(d, ok):
    x = d + ONE
    while not ok(x):
        x += ONE
    return x


mxus = lambda d: mx(d) and us(d)
VA = lambda d: after(after(d, mxus), mxus)             # 決まり A
VB = lambda d: after(after(d, mx), mxus)               # 決まり B(並べるだけ)
VJ = lambda d: after(after(d, jp), lambda x: jp(x) and us(x))
nxt = lambda d: after(d, lambda x: x.weekday() < 5)
nroll = lambda d, V: (V(nxt(d)) - V(d)).days
summer = lambda d: nth(d.year, 3, 6, 2) <= d < nth(d.year, 11, 6, 1)
year_end = lambda d: (d.month, d.day) >= (12, 23) or (d.month, d.day) <= (1, 3)


def rate(tab, d):
    v = None
    for s, x in sorted(tab):
        if s <= d.isoformat():
            v = x
    return F(str(v))


def group(d, n):
    if d.weekday() == 4:
        return G_FR
    if year_end(d):
        return G_YE
    if n >= 3:
        return G_A
    if d.weekday() == 2:
        return G_U if n <= 1 else "水n2"
    return G_I if n == 1 else G_E


def ny17(d):
    return dt.datetime(d.year, d.month, d.day, 21 if summer(d) else 22, tzinfo=dt.timezone.utc)


def mkcal(rs):
    rmx = json.load(open(os.path.join(rs, "data/q227_policy_rates_mxn.json")))["MXN"]
    pr = json.load(open(os.path.join(rs, "calendars/policy_rates.json")))
    out, d = [], P0
    while d <= P1:
        if d.weekday() < 5:
            n, nb, nj = nroll(d, VA), nroll(d, VB), nroll(d, VJ)
            u, m, j = rate(pr["USD"], d), rate(rmx, d), rate(pr["JPY"], d)
            t = int(ny17(d).timestamp())
            jg = G_FR if d.weekday() == 4 else G_YE if year_end(d) else "J3" if nj >= 3 else "J1" if nj == 1 and d.weekday() != 2 else "Jほか"
            out.append(dict(d=d, wd=WD[d.weekday()], V=VA(d), n=n, VB=VB(d), nB=nb, mxn=m, usd=u, jpy=j, gap=m - u, gapJ=u - j,
                            VJ=VJ(d), nJ=nj, g=group(d, n), gB=group(d, nb), gJ=jg, dst=summer(d), t17=t, E=t - 70 * 60, X=t + 170 * 60))
        d += ONE
    return out


def fmt(t, f="%Y-%m-%d %H:%M"):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime(f)


def check_cal(cal, rs):
    tab = {r["ny_date"]: r for r in csv.DictReader(open(os.path.join(rs, "data/q227_usdmxn_roll_n_2025-12-29_2026-12-24.csv"), encoding="utf-8-sig"))}
    diffs = []
    for r in cal:
        t = tab.pop(r["d"].isoformat(), None)
        if t is None:
            diffs.append([r["d"].isoformat(), "表に無い"])
            continue
        mine = dict(wd=r["wd"], spot=str(r["V"]), n=str(r["n"]), spot_B=str(r["VB"]), n_B=str(r["nB"]), entry_utc=fmt(r["E"]), exit_utc=fmt(r["X"]),
                    ny1659_utc=fmt(r["t17"] - 60), year_end=str(year_end(r["d"])), dst=str(r["dst"]), gate=str(r["gap"] >= 2), jpy_spot=str(r["VJ"]), jpy_n=str(r["nJ"]),
                    jpy_gate=str(r["gapJ"] >= 2))
        for k, v in mine.items():
            if t[k] != v:
                diffs.append([r["d"].isoformat(), k, "自作 " + v, "表 " + t[k]])
        for k, v in (("mxn", r["mxn"]), ("usd", r["usd"]), ("jpy", r["jpy"]), ("gap", r["gap"]), ("jpy_gap", r["gapJ"])):
            if F(t[k]) != v:
                diffs.append([r["d"].isoformat(), k, "自作 %s" % v, "表 " + t[k]])
        r["tab_group"], r["tab_jgroup"] = t["group"], t["jpy_group"]
    diffs += [[k, "自作に無い"] for k in tab]
    pair = lambda a, b: sorted(collections.Counter((r[a], r.get(b)) for r in cal).items(), key=str)
    return diffs, {"USDMXN の組(自作 → 表)": [[*k, v] for k, v in pair("g", "tab_group")], "USDJPY の組(自作 → 表)": [[*k, v] for k, v in pair("gJ", "tab_jgroup")]}


# ---------------------------------------------------------------- 足
def load(root, rs, sym):
    folder = os.path.join(root, sym)
    names = sorted(os.listdir(folder))
    man = [l.split() for l in open(os.path.join(rs, "data/q227_deriv_files_manifest_%s.txt" % sym)) if l.strip()]
    man = {m[1]: (m[0], int(m[2])) for m in man}
    h, bad, bars, days, ndup, nout = hashlib.sha256(), [], {}, 0, 0, 0
    sc = SCALE[sym]
    for nm in names:
        b = open(os.path.join(folder, nm), "rb").read()
        s = hashlib.sha256(b).hexdigest()
        h.update(("%s %s\n" % (s, nm)).encode())
        if man.get(nm) != (s, len(b)):
            bad.append(nm)
        if nm.endswith(".none"):
            continue
        days += 1
        for c in json.loads(gzip.decompress(b), parse_float=Decimal, parse_int=Decimal):
            v = [Decimal(c[k]) * sc for k in ("open", "high", "low", "close")]
            if any(x != int(x) for x in v):
                raise SystemExit("桁が想定より細かい: %s %s" % (nm, c))
            e = int(c["epoch"])
            ndup += e in bars
            nout += fmt(e, "%Y-%m-%d") != nm[:10] or e % 60 != 0
            bars[e] = tuple(int(x) for x in v)
    info = dict(ファイル数=len(names), 足あり日=days, 足の本数=len(bars), 指紋=h.hexdigest()[:16], 登録の指紋=FP[sym], 指紋一致=h.hexdigest()[:16] == FP[sym],
                一覧と違うファイル=bad + sorted(set(man) - set(names)), 重なった足=ndup, 日付の外の足=nout)
    return bars, info


def last_close(bars, t, back):
    for k in range(back + 1):
        if t - 60 * k in bars:
            return bars[t - 60 * k][3], t - 60 * k
    return None, None


# ---------------------------------------------------------------- 手順 0
def step_r(bars, sym, r, off=0, c1min=4):
    """off = NY 17:00 からのずらし(分)、c1min = 17:00 から数えた c1 の足の分"""
    t = r["t17"] + off * 60
    c0, b0 = last_close(bars, t - 60, 4)
    c1, b1 = last_close(bars, t + c1min * 60, 4)
    if c0 is None or c1 is None:
        return None
    if sym == "frxUSDMXN":
        x = F(c1 - c0) / (r["gap"] / 100 * c0 / 360)
    else:
        x = F(c0 - c1) / (r["gapJ"] / 100 * c0 / 365)
    return dict(d=r["d"], c0=c0, c1=c1, b0=b0, b1=b1, r=x, moved=c1 != c0, fb=b0 != t - 60 or b1 != t + c1min * 60)


def ranksum(a3, a1):
    n3, n1 = len(a3), len(a1)
    pool = sorted(a3 + a1)
    pos = collections.defaultdict(list)
    for i, v in enumerate(pool, 1):
        pos[v].append(i)
    S = sum(F(sum(pos[v]), len(pos[v])) for v in a3)
    return float(S - F(n3 * (n3 + n1 + 1), 2)) / math.sqrt(n3 * n1 * (n3 + n1 + 1) / 12), S


def step_stats(R3, R1):
    a3, a1 = [x["r"] for x in R3], [x["r"] for x in R1]
    if not a3 or not a1:
        return dict(N3=len(a3), N1=len(a1))
    m3, m1 = median(a3), median(a1)
    z, S = ranksum(a3, a1)
    return dict(N3=len(a3), N1=len(a1), 中央値3=float(m3), 中央値1=float(m1), D=float(m3 - m1), _D=m3 - m1, z=z, 順位和S=float(S),
                動かない夜=sum(not x["moved"] for x in R3 + R1), K=sum(v > m1 for v in a3), 代わりの足を使った夜=sum(x["fb"] for x in R3 + R1), 最初=str(min(x["d"] for x in R3 + R1)), 最後=str(max(x["d"] for x in R3 + R1)))


# ---------------------------------------------------------------- 建てと判定の足の有無(値は読まない)
def has(bars, E, X):
    return any(E + 60 * k in bars for k in range(6)) and any(X - 60 * k in bars for k in range(6))


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    root, rs, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    res = {"行": "Q227"}

    def save():
        def cv(o):
            if isinstance(o, dict):
                return {str(k): cv(v) for k, v in o.items() if not str(k).startswith("_")}
            if isinstance(o, (list, tuple)):
                return [cv(v) for v in o]
            return float(o) if isinstance(o, F) else str(o) if isinstance(o, D) else o
        json.dump(cv(res), open(os.path.join(out, "q227_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    B, res["足"] = {}, {}
    for s in SCALE:
        B[s], res["足"][s] = load(root, rs, s)
    if any(not v["指紋一致"] or v["一覧と違うファイル"] for v in res["足"].values()):
        res["結果"] = "計算しない(指紋か sha256 が登録と違う)"
        save()
        raise SystemExit(res["結果"])
    M, J = B["frxUSDMXN"], B["frxUSDJPY"]
    res["足"]["2 つの組の足のある分が同じ"] = set(M) == set(J)

    # ---- 暦と数の確認
    cal = mkcal(rs)
    diffs, gmap = check_cal(cal, rs)
    by = lambda g, k="g": [r for r in cal if r[k] == g]
    cnt = lambda g, k="g": len(by(g, k))
    expect = {"月〜金": (len(cal), 259), "月〜木": (sum(r["d"].weekday() < 4 for r in cal), 208), "ア": (cnt(G_A), 51), "イ": (cnt(G_I), 141), "ウ": (cnt(G_U), 4), "エ": (cnt(G_E), 6),
              "金曜": (cnt(G_FR), 51), "年末": (cnt(G_YE), 6), "水曜 n=2": (cnt("水n2"), 0), "J3": (cnt("J3", "gJ"), 51), "J1": (cnt("J1", "gJ"), 131),
              "ア 夏": (sum(r["dst"] for r in by(G_A)), 34), "イ 夏": (sum(r["dst"] for r in by(G_I)), 95),
              "B のア": (cnt(G_A, "gB"), 51), "B のイ": (cnt(G_I, "gB"), 137), "B のウ": (cnt(G_U, "gB"), 3), "B のエ": (cnt(G_E, "gB"), 11),
              "足あり(ア〜エ)": (sum(has(M, r["E"], r["X"]) for r in cal if r["g"] in (G_A, G_I, G_U, G_E)), 202), "足あり(年末)": (sum(has(M, r["E"], r["X"]) for r in by(G_YE)), 3)}
    off = [("前", -(260 + 20 * k), k) for k in range(24)] + [("後", 70 + 20 * k, k) for k in range(12)]
    miss = []
    for side, o, k in off:
        for r in by(G_A) + by(G_I):
            t = r["t17"] + o * 60
            if not has(M, t, t + 14400):
                miss.append([side, k, r["g"], str(r["d"])])
    listing = {("%s %s" % (g, r["wd"] + "n%d" % r["n"])): [] for g in (G_A, G_I, G_U, G_E, G_YE) for r in by(g)}
    for r in cal:
        k = "%s %s" % (r["g"], r["wd"] + "n%d" % r["n"])
        if k in listing:
            listing[k].append(str(r["d"]))
    J3l = collections.defaultdict(list)
    for r in by("J3", "gJ"):
        J3l["%sn%d" % (r["wd"], r["nJ"])].append(str(r["d"]))
    ab = [[str(r["d"]), r["wd"], r["n"], r["nB"], r["g"], r["gB"]] for r in cal if r["n"] != r["nB"] and r["g"] not in (G_FR, G_YE)]
    rng = [r for r in cal if r["d"].weekday() < 5]
    res["暦"] = {"表との違い": diffs, "組の対応": gmap, "数(計算, 文面)": expect, "数の違い": {k: v for k, v in expect.items() if v[0] != v[1]},
                 "にせの時刻で足の無い夜(ア・イ)": miss, "該当日": listing, "J3 の該当日": J3l, "A と B で n が違う夜(日付, 曜日, A, B, A の組, B の組)": ab,
                 "メキシコの休み": sorted(str(x) for x in MXH if D(2025, 12, 25) <= x <= D(2027, 1, 31) and x.weekday() < 5),
                 "米国の休み": sorted(str(x) for x in USH if D(2025, 12, 25) <= x <= D(2027, 1, 31) and x.weekday() < 5),
                 "東京の休み": sorted(str(x) for x in JPH if D(2025, 12, 25) <= x <= D(2027, 1, 31) and x.weekday() < 5),
                 "金利差の切り替わり": [[str(r["d"]), float(r["gap"]), float(r["gapJ"])] for i, r in enumerate(rng) if i == 0 or (r["gap"], r["gapJ"]) != (rng[i - 1]["gap"], rng[i - 1]["gapJ"])],
                 "金利の表": {"MXN": json.load(open(os.path.join(rs, "data/q227_policy_rates_mxn.json")))["MXN"], **{k: json.load(open(os.path.join(rs, "calendars/policy_rates.json")))[k][-8:] for k in ("USD", "JPY")}},
                 "門の外の夜": [str(r["d"]) for r in cal if r["gap"] < 2 or r["gapJ"] < 2]}

    # ---- 手順 0
    SY = {"frxUSDMXN": (M, "g", G_A, G_I, "n", "gB"), "frxUSDJPY": (J, "gJ", "J3", "J1", "nJ", None)}
    st0, s0rows, S0 = {}, [], {}
    for s, (bars, gk, g3, g1, nk, _) in SY.items():
        for r in cal:
            r[s] = step_r(bars, s, r)
        pick = lambda f, **kw: [x for x in (step_r(bars, s, r, **kw) for r in cal if f(r)) if x]
        three, one = lambda r: r[gk] == g3, lambda r: r[gk] == g1
        z0 = st0[s] = step_stats(pick(three), pick(one))
        z0["落とした夜"] = [str(r["d"]) for r in cal if r[gk] in (g3, g1) and not r[s]]
        z0["動かない夜の線"] = (z0["N3"] + z0["N1"]) // 10
        z0["a0 満たす"] = 10 * z0["動かない夜"] <= z0["N3"] + z0["N1"]
        z0["z 満たす"], z0["D 満たす"] = z0["z"] >= 1.645, F(1, 2) <= z0["_D"] <= 4
        z0["段差 満たす"] = z0["z 満たす"] and z0["D 満たす"]
        z0["段差 判定"] = "満たさない" if not z0["段差 満たす"] else "ぎりぎり" if z0["z"] < 1.80 else "満たす"
        disp = {"n ごとの r(月〜木・年末を除く)": {}}
        for lab, f in (("0", lambda n: n == 0), ("1", lambda n: n == 1), ("2", lambda n: n == 2), ("3", lambda n: n == 3), ("4 以上", lambda n: n >= 4)):
            q = [r[s]["r"] for r in cal if r[gk] not in (G_FR, G_YE) and f(r[nk]) and r[s]]
            disp["n ごとの r(月〜木・年末を除く)"][lab] = dict(夜=len(q), 中央値=float(median(q)) if q else None)
        disp["別の窓(c1)"] = {"17:%02d" % m: step_stats(pick(three, c1min=m), pick(one, c1min=m)) for m in (9, 14, 29, 59)}
        disp["にせの段差(17:00 からのずらし・分)"] = {str(o): step_stats(pick(three, off=o), pick(one, off=o)) for o in (-180, -120, -60, 60, 120, 180)}
        disp["季節"] = {nm: step_stats(pick(lambda r: three(r) and r["dst"] == v), pick(lambda r: one(r) and r["dst"] == v)) for nm, v in (("夏", True), ("冬", False))}
        disp["年末の夜"] = [[str(r["d"]), r["wd"], r[nk], float(r[s]["r"]) if r[s] else None] for r in cal if r[gk] == G_YE]
        if s == "frxUSDMXN":
            disp["決まり B の組"] = step_stats(pick(lambda r: r["gB"] == G_A), pick(lambda r: r["gB"] == G_I))
            disp["A と B で n が違う夜の r(日付, 曜日, A, B, r)"] = [[str(r["d"]), r["wd"], r["n"], r["nB"], float(r[s]["r"]) if r[s] else None] for r in cal if r["n"] != r["nB"] and r["g"] not in (G_FR, G_YE)]
            disp["(ウ)(エ) の r"] = [[r["g"], str(r["d"]), r["wd"], r["n"], float(r[s]["r"]) if r[s] else None] for r in cal if r["g"] in (G_U, G_E)]
        S0[s] = disp
        for r in cal:
            if r[s]:
                s0rows.append([s, r["d"], r[gk], r[nk], fmt(r[s]["b0"]), fmt(r[s]["b1"]), *("%.*f" % (4 if s == "frxUSDMXN" else 3, Decimal(r[s][k]) / SCALE[s]) for k in ("c0", "c1")), "%.6f" % r[s]["r"]])
            else:
                s0rows.append([s, r["d"], r[gk], r[nk], "なし", "なし", "", "", ""])
    A0 = {s: st0[s]["a0 満たす"] for s in SY}
    a0, a1, a2 = all(A0.values()), st0["frxUSDJPY"]["段差 満たす"], st0["frxUSDMXN"]["段差 満たす"]
    a_edge = a1 and a2 and any(st0[s]["段差 判定"] == "ぎりぎり" for s in SY)
    res["手順0"] = {"測り": st0, "a0": a0, "a0(通貨ごと)": A0, "a1": a1, "a2": a2, "a": a0 and a1 and a2, "a のぎりぎり": a_edge, "並べるだけ": S0}
    with open(os.path.join(out, "q227_step0_nights.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow("pair ny_date group n c0_label c1_label c0 c1 r".split())
        w.writerows(s0rows)

    with open(os.path.join(out, "q227_nights.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow("ny_date wd n n_B group group_B gap half season entry_utc exit_utc counted reason_if_not_counted step0_c0 step0_c1 r".split())
        for r in cal:
            why = [r["g"]] if r["g"] in (G_FR, G_YE) else []
            if not has(M, r["E"], r["X"]):
                why.append("建てか判定の足が無い")
            q = r["frxUSDMXN"]
            w.writerow([r["d"], r["wd"], r["n"], r["nB"], r["g"], r["gB"], "%.2f" % r["gap"], "前半" if r["d"] <= D(2026, 7, 1) else "後半", "夏" if r["dst"] else "冬", fmt(r["E"]), fmt(r["X"]),
                        int(not why), "・".join(why)] + (["%.4f" % (Decimal(q[k]) / 10000) for k in ("c0", "c1")] + ["%.6f" % q["r"]] if q else [""] * 3))
    with open(os.path.join(out, "q227_step0_table.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow("pair row n3 n1 median3 median1 D z K unmoved first_date last_date".split())
        for s in SY:
            q = S0[s]
            T = [("手順0(c1=17:04)", st0[s])] + [("別の窓 c1=" + k, v) for k, v in q["別の窓(c1)"].items()] + [("にせの段差 %+d分" % int(k), v) for k, v in q["にせの段差(17:00 からのずらし・分)"].items()]
            T += [("季節 " + k, v) for k, v in q["季節"].items()] + ([("決まりBの組", q["決まり B の組"])] if "決まり B の組" in q else [])
            for nm, v in T:
                w.writerow([s, nm, v["N3"], v["N1"]] + ["%.4f" % v[k] for k in ("中央値3", "中央値1", "D", "z")] + [v["K"], v["動かない夜"], v["最初"], v["最後"]])
    if a0 and a1 and a2:
        res["結果"] = "手順 0 を満たした(勝ち負けはこの版では数えない)"
    else:
        bad = [s for s in SY if not A0[s]]
        what = (["(a0) %s" % ",".join(bad)] if bad else []) + ([] if a1 else ["(a1)"]) + ([] if a2 else ["(a2)"])
        res["結果"] = "中止"
        res["中止の理由"] = "%s を外した = %s" % ("・".join(what), "測り方" if bad or not a1 else "USDMXN の段差")
        res["勝ち負け"] = "数えていない(手順 0 で中止。建値・判定の値も計算していない)"
    save()
    print(json.dumps({k: res.get(k) for k in ("結果", "中止の理由")}, ensure_ascii=False))


if __name__ == "__main__":
    main()

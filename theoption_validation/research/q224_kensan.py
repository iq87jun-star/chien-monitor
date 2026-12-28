"""Q224 の検算。登録の文面(ideas.csv の Q224)だけから書いた 3 本目の数え直しで、本体(q224_london60_deriv.py)とは関数も読み込みも共有しない。
することは 3 つ。
 (1) FXCM の 1 分足と S&P500 の日足から、暦・合図・主の数字・不利・遅れ・比べる相手・にせの時刻・(a)〜(g)・(r)・ぎりぎり・12/31 を除いた数え直し・結果の名前を出し直す。
 (2) 本体の rows.csv・compare.csv・placebo.csv・result.json があれば、1 行ずつ突き合わせる。
 (3) 2 人目の実装の rows.csv などの場所を渡せば、2 つの行のファイルどうしも突き合わせる。
使い方: python3 -I -B q224_kensan.py <FXCM(2016〜)> <FXCM(2012〜2016)> <gspc_daily.json> [<本体の出力の場所。または q224_units.csv> [<2 人目の出力の場所>]]
(p)(全体に入れる比べ)と Deriv の足の比べはここでは数え直さない。金額は出さない。食い違いが 1 つでもあれば終了コード 1。
"""
import sys, os, csv, gzip, glob, json, bisect, datetime as dt, statistics as st
from collections import defaultdict
from fractions import Fraction as Fr
if len(sys.argv) < 4: print(__doc__); sys.exit(2)
NEW, OLD, GSPC = sys.argv[1:4]; MAIN = sys.argv[4] if len(sys.argv) > 4 else None; SECOND = sys.argv[5] if len(sys.argv) > 5 else None
SIDE = {"EURUSD": -1, "GBPUSD": -1, "AUDUSD": -1, "USDCHF": 1, "USDJPY": 1}
DAY = dt.timedelta(days=1); A, Z, CUT = dt.date(2012, 1, 1), dt.date(2026, 11, 30), dt.date(2021, 11, 30)
bad = 0
def eq(name, x, y):
    """2 つの値が同じかを出す。違えば数える。"""
    global bad
    ok = x == y; bad += not ok; print("  [%s] %s%s" % ("一致" if ok else "違い", name, "" if ok else ": %s / %s" % (str(x)[:300], str(y)[:300])))

# --- 暦と夏時間 ---
def lastsun(y, m):
    d = dt.date(y, m, 31)
    return d - DAY * ((d.weekday() + 1) % 7)
def F(d):
    """その日のロンドン 16:00 を UTC で返す。"""
    return dt.datetime(d.year, d.month, d.day, 15 if lastsun(d.year, 3) <= d < lastsun(d.year, 10) else 16)
wk = [A + DAY * i for i in range((Z - A).days + 1)]; wk = [d for d in wk if d.weekday() < 5]
last = {}
for d in wk: last[(d.year, d.month)] = d
ME = sorted(last.values()); MES = set(ME)

# --- 合図 ---
j = json.load(open(GSPC))["chart"]["result"][0]
sp = sorted((dt.datetime.fromtimestamp(t, dt.timezone.utc).date(), c) for t, c in zip(j["timestamp"], j["indicators"]["quote"][0]["close"]) if c is not None); SDAY = [x[0] for x in sp]
def mtd(d):
    """月間の騰落(%)。その日の足は使わない。読めなければ None。"""
    one = d.replace(day=1); r = bisect.bisect_left(SDAY, d) - 1; b = bisect.bisect_left(SDAY, one) - 1
    if SDAY[r] < one or (d - SDAY[r]).days > 5 or (one - SDAY[b]).days > 7: return None
    return (sp[r][1] / sp[b][1] - 1) * 100
sig = {d: mtd(d) for d in wk}

# --- 足(要る時刻だけ。同じ時刻が 2 回出てきたら 2016〜 の置き場の値)---
pre_t = [-479 + 20 * i for i in range(15)]; post_t = [71 + 10 * i for i in range(15)]          # 16:00 からの分。08:01〜12:41 と 17:11〜19:31
off = {0, 60, -60, 1, 61, 2, 62, 3, 63, -59, -58, -57} | {t + k for t in pre_t + post_t for k in (0, 60)}
hhmm = {"%02d:%02d" % divmod(h * 60 + o, 60) for h in (15, 16) for o in off}
bars = {}
for p in SIDE:
    m = bars[p] = {}; sc = 1000 if p == "USDJPY" else 100000
    for where in (OLD, NEW):                                                                  # 後から読む 2016〜 の置き場で上書き
        for fn in glob.glob(os.path.join(where, p + "_*.csv.gz")):
            with gzip.open(fn, "rt") as f:
                for ln in f:
                    if ln[11:16] in hhmm: c = ln.split(","); m[ln[:16]] = (round(float(c[1]) * sc), round(float(c[5]) * sc))
def S(p, t):
    v = bars[p].get(t.strftime("%m/%d/%Y %H:%M")); return None if v is None else v[0] + v[1]
def move(p, d, a, b):
    """d のロンドン 16:00 + a 分から + b 分までの S の動き(CALL の向きが正)。足が無ければ None。"""
    f = F(d); x, y = S(p, f + dt.timedelta(minutes=a)), S(p, f + dt.timedelta(minutes=b)); return None if x is None or y is None else y - x

def legs(g, days, a, b, need=0):
    """(日, 通貨, 勝ち) の一覧。need = 勝ちに要る動きの下限(S の単位。それを超えて勝ち)。"""
    out = []
    for d in days:
        s = sig[d]
        if s is None: continue
        if g == "post":
            if not round(s, 2) > 2.5: continue
            todo = SIDE.items()
        else: todo = [("USDCHF", -1 if s > 0 else 1)]
        for p, k in todo:
            v = move(p, d, a, b)
            if v is not None: out.append((d, p, k * v > need))
    return out
W = {"post": (1, 61), "pre": (-59, 1)}
def var(g, days=ME):
    a, b = W[g]; return {"main": legs(g, days, a, b), "adverse05": legs(g, days, a, b, 10), "delay1": legs(g, days, a + 1, b + 1), "delay2": legs(g, days, a + 2, b + 2)}
def flip(u, g, to=False):
    """ぎりぎりの置き換え。to = False なら勝ちを負けへ、True なら負けを勝ちへ。直後 = 2 日ぶん、それ以外 = 新しいほうから 2 本。"""
    if g == "post":
        c = defaultdict(int)
        for d, p, w in u: c[d] += w != to
        ds = {d for d, n in sorted(c.items(), key=lambda x: (-x[1], -x[0].toordinal()))[:2]}
        return [(d, p, to if d in ds else w) for d, p, w in u]
    ds = {x[:2] for x in sorted((x for x in u if x[2] != to), reverse=True)[:2]}
    return [(d, p, to if (d, p) in ds else w) for d, p, w in u]
wn = lambda u: (sum(x[2] for x in u), len(u)); rate = lambda u: Fr(*wn(u))
def zed(u, be):
    c = defaultdict(list)
    for d, p, w in u: c[d].append(w)
    r = [sum(x) / len(x) for x in c.values()]; return (st.mean(r) - be) / (st.stdev(r) / len(r) ** .5)
x31 = lambda u: [x for x in u if (x[0].month, x[0].day) != (12, 31)]
first = lambda u: [x for x in u if x[0] <= CUT]; second = lambda u: [x for x in u if x[0] > CUT]
def per(u): e = dt.date(2016, 11, 30); return [[x for x in u if x[0] <= e], [x for x in u if e < x[0] <= CUT], second(u)]

cmpd = [d for d in wk if d not in MES]; RES = {}; UN = {}
for g in ("post", "pre"):
    V = UN[g] = var(g); m = V["main"]; C = legs(g, cmpd, *W[g]); FK = [legs(g, ME, t, t + 60) for t in pre_t + post_t]
    RES[g] = {"V": {k: wn(v) for k, v in V.items()}, "C": C, "FK": [wn(x) for x in FK]}
    print("\n■ %s: " % g + " ".join("%s %d/%d" % (k, *wn(v)) for k, v in V.items()) + " 比べる相手 %d/%d(%d 日)" % (*wn(C), len({x[0] for x in C})))
    for ln, be, ps in (("低い水準", Fr(5618, 10000), Fr(5918, 10000)), ("高い水準", Fr(5510, 10000), Fr(5810, 10000))):
        ge = lambda u, l: rate(u) >= l
        def ftest(u, fk, nd):
            fl = (0.25 / nd) ** .5; r = [float(rate(x)) for x in fk]; bars_ = [st.mean(h) + 3 * max(st.stdev(h), fl) for h in (r[:15], r[15:])]; return all(float(rate(u)) >= b for b in bars_) and float(rate(u)) > max(r)
        nd = len({x[0] for x in m}); nx = len({x[0] for x in x31(m)}); FX = [x31(x) for x in FK]
        tests = {"a": [(f(m), lambda u: ge(u, ps)) for f in (list, first, second)],
                 "b": [(V[k], lambda u: ge(u, be)) for k in ("adverse05", "delay1")],
                 "c": [(m, lambda u: zed(u, float(be)) >= 2.5)],
                 "d": [(x, lambda u: ge(u, be)) for x in per(m)],
                 "e": [(m, lambda u: rate(u) - rate(C) >= Fr(5, 100)), (first(m), lambda u: rate(u) > rate(first(C))), (second(m), lambda u: rate(u) > rate(second(C)))],
                 "g": [([x for x in m if (x[1] == k if g == "post" else (sig[x[0]] > 0) == k)], lambda u: ge(u, be)) for k in (SIDE if g == "post" else (True, False))]}
        gg = lambda key: "leg" if key == "g" else g; stt = {}
        for k, ts in tests.items():
            nom = all(f(u) for u, f in ts); tight = all(f(flip(u, gg(k))) for u, f in ts) and all(f(x31(u)) for u, f in ts)
            stt[k] = "満たす" if nom and tight else "ぎりぎり" if nom else "外した" + ("・僅差" if all(f(u) or f(flip(u, gg(k), True)) for u, f in ts) else "")
        nom = ftest(m, FK, nd); stt["f"] = ("満たす" if ftest(flip(m, g), FK, nd) and ftest(x31(m), FX, nx) else "ぎりぎり") if nom else "外した"
        miss = [k for k in stt if stt[k].startswith("外した")]; edge = [k for k in stt if stt[k] == "ぎりぎり"]; z = zed(m, float(be))
        if not miss: lab = "惜しい" if edge else "門待ち"
        elif miss == ["c"] and 2.0 <= z < 2.5 and not edge or miss == ["g"] and not edge: lab = "惜しい"
        else: lab = "不合格"
        RES[g][ln] = (lab, {k: stt[k] for k in sorted(stt)}, z)
        print("  %s: %s z %.3f | %s" % (ln, lab, z, " ".join("(%s)%s" % x for x in sorted(stt.items()))))
        if g == "post":
            d1, d2 = V["delay1"], V["delay2"]; rt = [(d1, ps), (first(d1), be), (second(d1), be), (d2, be)]
            RES[g][ln + "r"] = "満たす" if all(ge(u, l) and ge(flip(u, g), l) for u, l in rt) else "ぎりぎり" if all(ge(u, l) for u, l in rt) else "外した"; print("     (r) " + RES[g][ln + "r"])

def rd(d, n): return list(csv.DictReader(open(os.path.join(d, n), encoding="utf-8")))
def pick(rows, v): return sorted((r["group"], r["ldn_date"], r["pair"], int(r["win"])) for r in rows if r["variant"] == v and r["counted"] == "1")
def against(d, tag):
    """本体(または 2 人目)の出力の 1 行ずつを、上の数え直しと突き合わせる。"""
    print("\n■ 突き合わせ: " + tag); R = rd(d, "rows.csv")
    for v in ("main", "adverse05", "delay1", "delay2"): eq("rows.csv %s の行" % v, sorted((g, str(x[0]), x[1], int(x[2])) for g in UN for x in UN[g][v]), pick(R, v))
    eq("compare.csv", sorted((str(x[0]), x[1], int(x[2])) for g in UN for x in RES[g]["C"]), sorted((r["date"], r["pair"], int(r["win"])) for r in rd(d, "compare.csv")))
    eq("placebo.csv", [x for g in ("post", "pre") for x in RES[g]["FK"]], [(int(r["wins"]), int(r["n"])) for r in rd(d, "placebo.csv")]); return R
if MAIN and MAIN.endswith(".csv"):                                                             # リポジトリの小さい表(q224_units.csv)だけを渡した時
    U = list(csv.DictReader(open(MAIN, encoding="utf-8"))); print("\n■ 突き合わせ: 1 本 1 行の表")
    for v in ("main", "adverse05", "delay1", "delay2"): eq(v, sorted((g, str(x[0]), x[1], int(x[2])) for g in UN for x in UN[g][v]), sorted((r["group"], r["ldn_date"], r["pair"], int(r[v])) for r in U if r[v] != ""))
elif MAIN:
    R1 = against(MAIN, "本体"); J = json.load(open(os.path.join(MAIN, "result.json"), encoding="utf-8")).get("criteria")
    if J:
        for g in UN:
            for ln in ("低い水準", "高い水準"):
                eq("結果の名前 %s・%s" % (g, ln), RES[g][ln][0], J[g][ln]["label"]); eq("条件の状態 %s・%s" % (g, ln), {k: v[:3] for k, v in RES[g][ln][1].items()}, {k: J[g][ln]["status"][k][:3] for k in "abcdefg"}); eq("z %s・%s" % (g, ln), round(RES[g][ln][2], 9), round(J[g][ln]["z"], 9))
    if SECOND:
        R2 = against(SECOND, "2 人目"); f = lambda R: {(r["group"], r["ldn_date"], r["pair"], r["variant"]): tuple(r[k] for k in ("side", "entry_utc", "exit_utc", "entry_value", "exit_value", "win", "counted")) for r in R}
        a, b = f(R1), f(R2); print("\n■ 2 つの rows.csv どうし"); eq("行の鍵(%d 行)" % len(a), sorted(a), sorted(b)); eq("数えた行の全部の欄", {k: v for k, v in a.items() if v[-1] == "1"}, {k: v for k, v in b.items() if v[-1] == "1"}); eq("数えない行", sorted(k for k, v in a.items() if v[-1] == "0"), sorted(k for k, v in b.items() if v[-1] == "0"))
print("\n食い違い %d 件" % bad); sys.exit(1 if bad else 0)

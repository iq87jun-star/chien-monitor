"""Q221(突き合わせとあら探し): 3 つめの独立した数え直し(USDJPY の (0-2)(a)(b)(c)(d))と、登録の条件の外の確かめ。
使い方: python3 -I -B q221_rec.py <FXCM(2016〜)> <FXCM(2012〜2016)> <自分のキャッシュ json(無ければ作る)>
(e) 全体に入れる計算は q221_b_fixed.py(担当 b の計算の、判定の買値を「始値」→「終値」に直した写し)と担当 a の計算で一致を確かめた。ここでは数え直さない。
金額は出さない。「登録の外」と書いた数字は合否に使わない。
"""
import sys, os, gzip, glob, json, math, datetime as dt, collections, statistics
sys.dont_write_bytecode = True
F1, F0, CACHE = sys.argv[1:4]
P = print
BE, LINE = 0.5128, 0.5428
SLOTS = ((15, 11, "00:00"), (17, 13, "02:00"), (20, 16, "05:00"))
DELAYS = (1, 2, 5, 15)
WANT = {"11:00", "13:00", "16:00", "21:00"} | {"%02d:%02d" % (h, m) for h in (15, 17, 20) for m in (0,) + DELAYS} | {"20:%02d" % m for m in range(40, 60)}
START, END = dt.date(2012, 1, 1), dt.date(2026, 12, 27)

def load():
    X = {}; bad = []
    for base in (F1, F0):                       # 重なりは 2016〜 の置き場を先に
        for fn in sorted(glob.glob(os.path.join(base, "USDJPY_*.csv.gz"))):
            got = {}
            try:
                with gzip.open(fn, "rt") as f:
                    h = f.readline()
                    if not h.startswith("DateTime"): raise ValueError("header")
                    for ln in f:
                        if ln[11:16] not in WANT: continue
                        r = ln.split(",")
                        got[ln[6:10] + "-" + ln[0:2] + "-" + ln[3:5] + " " + ln[11:16]] = [int(round(float(r[i]) * 1000)) for i in (1, 4, 5, 8)]
            except Exception as e:
                bad.append(os.path.basename(fn)); continue
            for k, v in got.items(): X.setdefault(k, v)
    return X, bad
if os.path.exists(CACHE): X, BAD = json.load(open(CACHE))
else:
    X, BAD = load(); json.dump([X, BAD], open(CACHE, "w"))
def bar(d, hm): return X.get("%s %s" % (d, hm))        # [買値の始値, 買値の終値, 売値の始値, 売値の終値] ×1000

def nth(y, m, wd, n): a = dt.date(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (n - 1))
def us_hol(d):
    y = d.year; s = {nth(y, 1, 0, 3), nth(y, 2, 0, 3), nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)}
    m = dt.date(y, 5, 31); s.add(m - dt.timedelta(days=m.weekday()))
    for mm, dd in ((1, 1), (7, 4), (11, 11), (12, 25)) + (((6, 19),) if y >= 2021 else ()):
        x = dt.date(y, mm, dd); s.add(x + dt.timedelta(days=1) if x.weekday() == 6 else x)
    return d in s
def easter(y):
    a = y % 19; b, c = divmod(y, 100); d_, e = divmod(b, 4); f = (b + 8) // 25; g = (b - f + 1) // 3; h = (19 * a + b - d_ - g + 15) % 30
    i, k = divmod(c, 4); l = (32 + 2 * e + 2 * i - h - k) % 7; m = (a + 11 * h + 22 * l) // 451
    mo, da = divmod(h + l - 7 * m + 114, 31); return dt.date(y, mo, da + 1)
def excl(d):
    return us_hol(d) or d == easter(d.year) - dt.timedelta(days=2) or d == nth(d.year, 11, 3, 4) + dt.timedelta(days=1) or (d.month, d.day) in ((7, 3), (12, 24), (12, 31))
def summer(d): return nth(d.year, 3, 6, 2) <= d < nth(d.year, 11, 6, 1)
ALL = [START + dt.timedelta(days=i) for i in range((END - START).days + 1)]
FRI = [d for d in ALL if d.weekday() == 4 and not excl(d)]; MT = [d for d in ALL if d.weekday() < 4 and not excl(d)]
def settle(d):
    for m in (59, 58, 57, 56, 55):
        b = bar(d, "20:%02d" % m)
        if b: return m, b
    return None, None

# 1 本 = dict
def trades(days):
    out = []
    for d in days:
        m, s = settle(d)
        if not s: continue
        for h, h0, nm in SLOTS:
            e, q = bar(d, "%02d:00" % h), bar(d, "%02d:00" % h0)
            if not e or not q: continue
            t = dict(d=d, slot=nm, h=h, gate=(e[0] + e[2]) < (q[0] + q[2]), e=e, s=s, sm=m,
                     strict=s[1] > e[2], bid=s[1] > e[0], ask=s[3] > e[2], mid=s[1] + s[3] > e[0] + e[2],
                     askmid=s[1] + s[3] > 2 * e[2], tie=s[1] == e[2], mg=s[1] - e[2], sp=s[3] - s[1])
            out.append(t)
    return out
TF, TM = trades(FRI), trades(MT)
GF = [t for t in TF if t["gate"]]; GM = [t for t in TM if t["gate"]]
def dv(rows, key="strict", f=None):
    g = collections.defaultdict(list)
    for t in rows:
        v = f(t) if f else t[key]
        if v is not None: g[t["d"]].append(v)
    return {d: sum(v) / len(v) for d, v in g.items()}
def st(vals):
    v = list(vals.values()) if isinstance(vals, dict) else list(vals); n = len(v)
    if n < 2: return (v[0] if v else float("nan")), float("nan"), n
    m = sum(v) / n; sd = statistics.stdev(v); return m, ((m - BE) / (sd / math.sqrt(n)) if sd else float("nan")), n
def L(lab, rows, key="strict", f=None):
    x = dv(rows, key, f); m, z, n = st(x); w = [(f(t) if f else t[key]) for t in rows]; w = [a for a in w if a is not None]
    return "%-40s 日単位 %6.2f%%(%4d 日、z %+5.2f)| 本数 %d/%d = %5.2f%%" % (lab, 100 * m, n, z, sum(w), len(w), 100 * sum(w) / max(1, len(w)))
H1 = lambda t: t["d"].year <= 2019
H2 = lambda t: t["d"].year >= 2020
SU = lambda t: summer(t["d"])
WI = lambda t: not summer(t["d"])
F = lambda rows, f: [t for t in rows if f(t)]

P("【0. 読み込み】USDJPY の足 %d 本、読めないファイル %s" % (len(X), BAD or "なし"))
P("\n【1. 3 つめの数え直し(登録の条件。USDJPY・金曜・門の内)】")
d0 = dv(GF)
P("(0-2) 数える金曜 %d(2012〜2019 %d・2020〜2026 %d、夏 %d・冬 %d)、本数 %d" % (len(d0), sum(d.year <= 2019 for d in d0), sum(d.year >= 2020 for d in d0), sum(summer(d) for d in d0), sum(not summer(d) for d in d0), len(GF)))
for lab, f in (("(a) 全体", lambda t: True), ("(a) 2012〜2019", H1), ("(a) 2020〜2026", H2), ("    夏", SU), ("    冬", WI)): P(L(lab + " 厳しい側", F(GF, f)))
for k, kn in (("bid", "買値どうし"), ("ask", "売値どうし"), ("mid", "中値どうし")):
    for lab, f in (("夏", SU), ("冬", WI), ("全体", lambda t: True)): P(L("(c) %s・%s" % (kn, lab), F(GF, f), k))
P(L("月〜木 厳しい側", GM)); P(L("月〜木 厳しい側・夏", F(GM, SU))); P(L("月〜木 厳しい側・冬", F(GM, WI))); P(L("月〜木 中値どうし・夏", F(GM, SU), "mid")); P(L("月〜木 中値どうし・冬", F(GM, WI), "mid"))
P("厳しい側の同値(判定の買値の終値 = 建ての売値の始値): %d 本 / 判定の足の買値の「始値」= 建ての売値 の本数: %d 本" % (sum(t["tie"] for t in GF), sum(t["s"][0] == t["e"][2] for t in GF)))
P("担当 b の元の計算の読み違い(判定に買値の始値を使う)を再現: " + L("", GF, f=lambda t: t["s"][0] > t["e"][2]).strip())
P("  判定の足の中で買値が下がる幅(買値の始値 − 買値の終値)の中央値、pip: 金曜の夏 %.1f / 金曜の冬 %.1f / 月〜木の夏 %.1f" % tuple(statistics.median([(settle(d)[1][0] - settle(d)[1][1]) / 10 for d in days if settle(d)[1] and summer(d) == sf]) for days, sf in ((FRI, True), (FRI, False), (MT, True))))

def dstat(target, others, rowsall, flip=None):
    ds = {}
    for y in range(2012, 2027):
        a = dv([t for t in rowsall if t["d"].year == y and t["d"].weekday() == target]); b = dv([t for t in rowsall if t["d"].year == y and t["d"].weekday() in others])
        if len(a) >= 8: ds[y] = (sum(a.values()) / len(a), sum(b.values()) / len(b), len(a), len(b))
    return ds
def dsum(ds, adj=None):
    v = [ds[y][0] - ds[y][1] + ((adj or {}).get(y, 0)) for y in ds]; K = len(v); m = sum(v) / K; sd = statistics.stdev(v); return K, m, sd, -2 * sd / math.sqrt(K)
ALLG = GF + GM
DS = dstat(4, (0, 1, 2, 3), ALLG); K, m, sd, ln = dsum(DS)
P("(d) K %d、d_y の平均 %+.4fpt、標準偏差 %.2fpt、線 %+.4fpt、余裕 %+.4fpt → %s。t = 平均 ÷(標準偏差 ÷ √K)= %+.2f" % (K, 100 * m, 100 * sd, 100 * ln, 100 * (m - ln), "満たす" if m >= ln else "満たさない", m / (sd / math.sqrt(K))))
for w, nm in enumerate("月火水木"):
    k2, m2, s2, l2 = dsum(dstat(w, [x for x in range(4) if x != w], GM)); P("    にせ: %s曜 − 残り 3 曜日: 平均 %+.2fpt(標準偏差 %.2f、K %d)" % (nm, 100 * m2, 100 * s2, k2))

P("\n【2. あら探し(ここから下は登録の条件の外。合否に使わない)】")
P("-- 2-1 (d) は何日ぶんで変わるか: 金曜の 1 日の値を 1 → 0 にする(その年の金曜の勝率が 1/n 下がる)")
fl = []
for y in DS:
    if any(v == 1 for dd, v in dv(F(GF, lambda t: t["d"].year == y)).items()):
        k2, m2, s2, l2 = dsum(DS, {y: -1.0 / DS[y][2]}); fl.append((y, m2 - l2))
P("   1 日ぶんで合否が変わる年: %s / 変わらない年: %s" % (" ".join("%d(%+.3fpt)" % (y, 100 * x) for y, x in fl if x < 0) or "なし", " ".join("%d(%+.3fpt)" % (y, 100 * x) for y, x in fl if x >= 0) or "なし"))
P("-- 2-2 (d) で 1 年を抜く(その年を抜いた K = 14 で同じ式)")
for y in DS:
    sub = {k: v for k, v in DS.items() if k != y}; k2, m2, s2, l2 = dsum(sub); P("   %d を抜く: 平均 %+.2fpt、線 %+.2fpt → %s" % (y, 100 * m2, 100 * l2, "満たす" if m2 >= l2 else "満たさない"))
a, b = dv(GF), dv(GM); va, vb = list(a.values()), list(b.values()); se = math.sqrt(statistics.variance(va) / len(va) + statistics.variance(vb) / len(vb))
P("-- 2-3 金曜と月〜木のまとめた差(年を分けない、日単位): %+.2fpt、差の z %+.2f(金曜 %d 日・月〜木 %d 日)" % (100 * (sum(va) / len(va) - sum(vb) / len(vb)), (sum(va) / len(va) - sum(vb) / len(vb)) / se, len(va), len(vb)))
for lab, f in (("夏", SU), ("冬", WI)):
    a, b = dv(F(GF, f)), dv(F(GM, f)); va, vb = list(a.values()), list(b.values()); se = math.sqrt(statistics.variance(va) / len(va) + statistics.variance(vb) / len(vb))
    P("      %s だけ: 金曜 %.2f%% − 月〜木 %.2f%% = %+.2fpt、差の z %+.2f" % (lab, 100 * sum(va) / len(va), 100 * sum(vb) / len(vb), 100 * (sum(va) / len(va) - sum(vb) / len(vb)), (sum(va) / len(va) - sum(vb) / len(vb)) / se))

P("-- 2-4 年 × 夏冬(金曜・厳しい側、日単位。かっこは日数)")
for y in range(2012, 2027):
    r = F(GF, lambda t: t["d"].year == y); s_, w_ = dv(F(r, SU)), dv(F(r, WI)); mm = dv(r, "mid"); mt = dv(F(GM, lambda t: t["d"].year == y))
    P("   %d 全体 %5.1f%%(%2d)夏 %5.1f%%(%2d)冬 %5.1f%%(%2d)| 中値 %5.1f%% | 月〜木 %5.1f%%(%3d)" % (y, 100 * st(dv(r))[0], len(dv(r)), 100 * st(s_)[0] if s_ else float("nan"), len(s_), 100 * st(w_)[0] if w_ else float("nan"), len(w_), 100 * st(mm)[0], 100 * st(mt)[0], len(mt)))
yv = {y: st(dv(F(GF, lambda t: t["d"].year == y)))[0] for y in range(2012, 2027)}
P("   分岐 51.28%% を上回る年 %d / 15、合格線 54.28%% を上回る年 %d / 15。冬だけで分岐を上回る年 %d / 15" % (sum(v > BE for v in yv.values()), sum(v >= LINE for v in yv.values()), sum(st(dv(F(GF, lambda t: t["d"].year == y and not summer(t["d"]))))[0] > BE for y in range(2012, 2027))))
P("-- 2-5 月ごと(金曜・厳しい側、全部の年をまとめる)")
P("   " + " ".join("%d月 %.0f%%(%d)" % (mo, 100 * st(dv(F(GF, lambda t: t["d"].month == mo)))[0], len(dv(F(GF, lambda t: t["d"].month == mo)))) for mo in range(1, 13)))
P("-- 2-6 冬の金曜(厳しい側 62.39%)は何で出来ているか")
P("   " + L("冬 2012〜2019", F(GF, lambda t: WI(t) and H1(t)))); P("   " + L("冬 2020〜2026", F(GF, lambda t: WI(t) and H2(t))))
P("   " + L("冬 月〜木 2012〜2019", F(GM, lambda t: WI(t) and H1(t)))); P("   " + L("冬 月〜木 2020〜2026", F(GM, lambda t: WI(t) and H2(t))))
for nm in ("00:00", "02:00", "05:00"): P("   " + L("冬 %s 建て" % nm, F(GF, lambda t: WI(t) and t["slot"] == nm)) + " || 月〜木の冬 %.2f%%" % (100 * st(dv(F(GM, lambda t: WI(t) and t["slot"] == nm)))[0]))
wy = sorted(((st(dv(F(GF, lambda t: WI(t) and t["d"].year == y)))[0], y, len(dv(F(GF, lambda t: WI(t) and t["d"].year == y)))) for y in range(2012, 2027)), reverse=True)
P("   冬の年ごと(高い順): " + " ".join("%d %.0f%%(%d)" % (y, 100 * v, n) for v, y, n in wy))
top = {wy[0][1], wy[1][1]}; P("   " + L("冬、上の 2 年(%s)を抜く" % "・".join(map(str, sorted(top))), F(GF, lambda t: WI(t) and t["d"].year not in top)))
P("   冬の金曜だけを後から選ぶのは登録で禁じている(夏冬を後から選ばない)。夏冬 2 つに分ければ、片方が z 2.5 を超える見込みは偶然でも約 2 倍になる")

P("-- 2-7 夏の金曜: 判定の足の分・幅と勝率(厳しい側 / 中値どうし / 建て 売値 → 判定 中値)")
for lab, f in (("夏 判定の足 20:59", lambda t: SU(t) and t["sm"] == 59), ("夏 判定の足 20:58 以前", lambda t: SU(t) and t["sm"] < 59), ("夏 判定の幅 3 pip 未満", lambda t: SU(t) and t["sp"] < 30), ("夏 判定の幅 3〜6 pip", lambda t: SU(t) and 30 <= t["sp"] < 60), ("夏 判定の幅 6 pip 以上", lambda t: SU(t) and t["sp"] >= 60), ("夏 2012〜2019", lambda t: SU(t) and H1(t)), ("夏 2020〜2026", lambda t: SU(t) and H2(t))):
    r = F(GF, f); P("   " + L(lab, r) + " | 中値 %.2f%% | 売値→中値 %.2f%%" % (100 * st(dv(r, "mid"))[0], 100 * st(dv(r, "askmid"))[0]))
P("   " + L("全体 建て 売値 → 判定 中値(終値)", GF, "askmid")); P("   " + L("冬 建て 売値 → 判定 中値(終値)", F(GF, WI), "askmid"))
P("   夏の金曜の判定の幅(pip)年ごとの中央値: " + " ".join("%d %.1f" % (y, statistics.median([settle(d)[1][3] / 10 - settle(d)[1][1] / 10 for d in FRI if d.year == y and summer(d) and settle(d)[1]])) for y in range(2012, 2027)))
P("-- 2-8 夏の金曜: 判定を前の分にずらす(その分の足の買値の終値。足が無い日は落とす。建ては売値の始値のまま)")
for mm in (40, 45, 50, 54, 55, 56, 57, 58):
    def fj(t, mm=mm):
        b = bar(t["d"], "20:%02d" % mm); return (b[1] > t["e"][2]) if b else None
    r = F(GF, SU); x = dv(r, f=fj); sp = [bar(d, "20:%02d" % mm)[3] - bar(d, "20:%02d" % mm)[1] for d in x]
    P("   20:%02d の足: 日単位 %6.2f%%(%d 日、z %+.2f)| その足の幅の中央値 %.1f pip || 冬の同じ足 %.2f%% / 月〜木の夏 %.2f%%" % (mm, 100 * st(x)[0], len(x), st(x)[1], statistics.median(sp) / 10, 100 * st(dv(F(GF, WI), f=fj))[0], 100 * st(dv(F(GM, SU), f=fj))[0]))
P("   勝ち負けの余裕(判定の買値 − 建ての売値)の分布、pip: " + " / ".join("%s: 中央値 %+.1f、±1 pip 以内 %d 本、−5〜0 pip の負け %d 本(%d 本中)" % (lab, statistics.median([t["mg"] for t in r]) / 10, sum(abs(t["mg"]) <= 10 for t in r), sum(-50 <= t["mg"] <= 0 for t in r), len(r)) for lab, r in (("夏", F(GF, SU)), ("冬", F(GF, WI)))))

P("-- 2-9 建てるのが遅れた場合(門は元の足のまま。建て = その分だけ後の足の売値の始値。その足が無い時刻は落とす)")
for dl in DELAYS:
    def fd(t, dl=dl):
        b = bar(t["d"], "%02d:%02d" % (t["h"], dl)); return (t["s"][1] > b[2]) if b else None
    x = dv(GF, f=fd); xs = dv(F(GF, SU), f=fd); xw = dv(F(GF, WI), f=fd); xm = dv(GM, f=fd)
    P("   +%2d 分: 全体 %6.2f%%(%d 日、z %+.2f)夏 %.2f%% 冬 %.2f%% | 月〜木 %.2f%%" % (dl, 100 * st(x)[0], len(x), st(x)[1], 100 * st(xs)[0], 100 * st(xw)[0], 100 * st(xm)[0]))

P("-- 2-10 足が無い日のかたより(除いた後の金曜 %d 日のうち判定の足が無い %d 日)" % (len(FRI), sum(1 for d in FRI if not settle(d)[1])))
P("   年ごとの(暦の金曜 / 判定の足がある金曜 / 数える金曜): " + " ".join("%d %d/%d/%d" % (y, sum(d.year == y for d in FRI), sum(d.year == y and settle(d)[1] is not None for d in FRI), sum(d.year == y for d in d0)) for y in range(2012, 2027)))
mis = [d for d in FRI if not settle(d)[1]]; P("   無い日の夏冬: 夏 %d・冬 %d。月ごと: %s" % (sum(summer(d) for d in mis), sum(not summer(d) for d in mis), " ".join("%d月 %d" % kv for kv in sorted(collections.Counter(d.month for d in mis).items()))))
P("   2024〜2026 の金曜(穴の多い年、数える日 %d)を抜いた全体: %s" % (sum(d.year >= 2024 for d in d0), L("", F(GF, lambda t: t["d"].year <= 2023)).strip()))
P("-- 2-11 建てる足の値のあやしさ: 門の内の金曜 %d 本のうち、建てる足で 売値 < 買値 が %d 本、建てる足の幅が 2 pip 以上が %d 本。それらを抜いた全体: %s" % (len(GF), sum(t["e"][2] < t["e"][0] for t in GF), sum(t["e"][2] - t["e"][0] >= 20 for t in GF), L("", F(GF, lambda t: 0 <= t["e"][2] - t["e"][0] < 20)).strip()))
P("-- 2-12 条件なし(門を付けない)金曜の HIGH。追補29 で既に見た「金曜 53.1%(中値・7 通貨)」と同じ向きの数字かの確かめ")
P("   " + L("金曜 3 時刻・門なし 中値", TF, "mid")); P("   " + L("金曜 3 時刻・門なし 厳しい側", TF)); P("   " + L("月〜木 3 時刻・門なし 中値", TM, "mid"))
P("-- 2-13 同じ日の中の重なり: 数える金曜 %d 日のうち 2 本以上の日 %d。同じ日の本が全部勝ちか全部負けの日 %d(2 本以上の日のうち)" % (len(d0), sum(1 for d in d0 if sum(t["d"] == d for t in GF) >= 2), sum(1 for d, v in d0.items() if v in (0, 1) and sum(t["d"] == d for t in GF) >= 2)))
P("-- 2-14 本番の月〜木の脚への示唆(夏の判定の幅): 月〜木・夏 厳しい側 %.2f%% / 買値どうし %.2f%% / 中値 %.2f%% / 売値→中値 %.2f%%、冬 厳しい側 %.2f%% / 中値 %.2f%%" % (100 * st(dv(F(GM, SU)))[0], 100 * st(dv(F(GM, SU), "bid"))[0], 100 * st(dv(F(GM, SU), "mid"))[0], 100 * st(dv(F(GM, SU), "askmid"))[0], 100 * st(dv(F(GM, WI)))[0], 100 * st(dv(F(GM, WI), "mid"))[0]))
P("   月〜木の夏の判定の幅(pip)年ごとの中央値: " + " ".join("%d %.1f" % (y, statistics.median([settle(d)[1][3] / 10 - settle(d)[1][1] / 10 for d in MT if d.year == y and summer(d) and settle(d)[1]])) for y in range(2012, 2027)))

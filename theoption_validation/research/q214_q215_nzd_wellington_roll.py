"""Q214・Q215: NZD の日替わり(ウェリントンの朝 7 時)をまたぐ NZDJPY の LOW。15 分の形(Q214)と 23 時間の形(Q215)。
ザオプションの商品に合わせた数え方: 15 分 = 1.85 倍(分岐 54.05%)、23 時間 = 1.95 倍(分岐 51.28%)。型と合格条件は ideas.csv に先に登録済み。
使い方: python3 -I q214_q215_nzd_wellington_roll.py <FXCM(2016〜)> <FXCM(2012〜2016)> <policy_rates.json> <policy_rates_chf_nzd_cad.json> <キャッシュ json(無ければ作る)>
FXCM の 1 分足: 列 0 = 足の始まりの時刻(UTC)、1 = 買値の始値、4 = 買値の終値、5 = 売値の始値、8 = 売値の終値。
"""
import sys, os, csv, gzip, glob, json, math, datetime as dt, collections, statistics as st
from zoneinfo import ZoneInfo
F1, F0, RT, RT2, CACHE = sys.argv[1:6]
RATES = json.load(open(RT)); RATES["NZD"] = json.load(open(RT2))["NZD"]
OLD = {"USD": [["2008-12-17", 0.25]], "JPY": [["2010-10-06", 0.1]]}   # Q207・Q208 と同じ(表より前の時期)
for c, v in OLD.items(): RATES[c] = sorted(v + [x for x in RATES[c] if x[0] > v[-1][0]])
PAIRS = ("NZDJPY", "NZDUSD")
def keep(hh, mm):
    return (hh in (17, 18, 19, 20) and mm <= 12) or (hh in (16, 17, 18, 19) and mm >= 55) or (hh in (16, 17) and 50 <= mm <= 52) or (hh == 20 and mm >= 55) or (hh == 21 and mm <= 2)
if os.path.exists(CACHE): X = json.load(open(CACHE))
else:
    X = {p: {} for p in PAIRS}; bad = 0
    for p in PAIRS:
        for fn in sorted(glob.glob(f"{F1}/{p}_*.csv.gz") + glob.glob(f"{F0}/{p}_*.csv.gz")):
            try:
                for r in csv.reader(gzip.open(fn, "rt")):
                    t = r[0]
                    if len(t) >= 16 and t[11:13].isdigit() and keep(int(t[11:13]), int(t[14:16])): X[p][t[:16]] = (float(r[1]), float(r[5]), float(r[4]), float(r[8]))
            except Exception: bad += 1
    X["_bad_files"] = bad; json.dump(X, open(CACHE, "w"))
print("読めなかったファイル:", X.get("_bad_files"), "/ NZDJPY の行数", len(X["NZDJPY"]), "/ NZDUSD の行数", len(X["NZDUSD"]))
AKL = ZoneInfo("Pacific/Auckland"); U = dt.timezone.utc
def bar(p, t): return X[p].get(t.strftime("%m/%d/%Y %H:%M"))
def first(p, t, n=3):
    for i in range(n):
        v = bar(p, t + dt.timedelta(minutes=i))
        if v: return v
def rate(c, d):   # 発表日の翌日から
    v = None
    for ds, x in RATES[c]:
        if ds < d.isoformat(): v = x
    return v
def roll_utc(d):
    """UTC の日付 d のうちに来るウェリントン 07:00(現地の翌日の朝)を UTC で返す。NZ 夏時間は 18:00、冬時間は 19:00。"""
    L = d + dt.timedelta(days=1); return dt.datetime(L.year, L.month, L.day, 7, 0, tzinfo=AKL).astimezone(U).replace(tzinfo=None)
mid = lambda v: (v[0] + v[1]) / 2
f = lambda v: "%.1f%%(n%d)" % (100 * sum(v) / len(v), len(v)) if v else "—"
def z(v, be): n = len(v); return (sum(v) / n - be) / math.sqrt(be * (1 - be) / n) if n else 0.0
med = lambda v: ("%+.2f" % st.median(v)) if v else "—"
WD = "月火水木金"

# ---------- 1 行ずつの記録を作る ----------
def rows(p, pip, qc):
    T = []; d = dt.date(2012, 1, 2)
    while d < dt.date(2026, 12, 19):
        if d.weekday() < 5:
            rb, rq = rate("NZD", d), rate(qc, d)
            if rb is not None and rq is not None:
                R = roll_utc(d); m1 = dt.timedelta(minutes=1); g = round(rb - rq, 3); days = 3 if d.weekday() == 2 else 1
                rec = dict(d=d, wd=d.weekday(), gap=g, days=days, hour=R.hour); dj = d + dt.timedelta(days=1); rec["gap_jst"] = round(rate("NZD", dj) - rate(qc, dj), 3)   # gap_jst = 金利差を JST の日付(UTC の翌日)で読んだ場合。Q215 の読み方の比較だけで使う
                e1, e2, r0, r1, r2 = bar(p, R - m1), bar(p, R - 2 * m1), bar(p, R), bar(p, R + m1), bar(p, R + 2 * m1); x5 = first(p, R + 5 * m1)
                if e1: rec["width"] = g / 100 * mid(e1) * days / 365 * pip
                if e1 and x5:   # Q214 の形: 1 分前の足の始値 → 5 分後の足の始値
                    rec["move15"] = (mid(x5) - mid(e1)) * pip; rec["strict15"] = x5[1] < e1[0]; rec["spr15"] = ((e1[1] - e1[0]) + (x5[1] - x5[0])) / 2 * pip
                if e2 and x5: rec["move15_e2"] = (mid(x5) - mid(e2)) * pip
                if r0 and r1: rec["bar0"] = (mid(r1) - mid(r0)) * pip      # 07:00 の 1 分の動き
                if e2 and r2: rec["around"] = (mid(r2) - mid(e2)) * pip     # 2 分前 → 2 分後
                for nm, off in (("pm", -60), ("pp", 60)):                    # にせの時刻(1 時間前・1 時間後)
                    a, b = bar(p, R + dt.timedelta(minutes=off - 1)), first(p, R + dt.timedelta(minutes=off + 5))
                    if a and b: rec["move15_" + nm] = (mid(b) - mid(a)) * pip
                a, b = bar(p, R - 4 * m1), first(p, R + 10 * m1)             # 記録のみ: 4 分前 → 10 分後(別の担当の案の枠)
                if a and b: rec["move_alt"] = (mid(b) - mid(a)) * pip
                # Q215 の形: 70 分前の足の始値 → 21:00 UTC の足の始値(登録どおり)。その足が無い日は直前の足(20:59〜20:57)の終値で代える
                e = first(p, R - dt.timedelta(minutes=70)); j = None; o = bar(p, dt.datetime(d.year, d.month, d.day, 21, 0))
                for k in (59, 58, 57):
                    v = bar(p, dt.datetime(d.year, d.month, d.day, 20, k))
                    if v: j = v; break
                if e and (o or j):
                    jb, ja = (o[0], o[1]) if o else (j[2], j[3])
                    rec["move23"] = ((jb + ja) / 2 - mid(e)) * pip; rec["strict23"] = ja < e[0]; rec["spr23j"] = (ja - jb) * pip; rec["j_open"] = bool(o)
                if e and j: rec["move23_c"] = ((j[2] + j[3]) / 2 - mid(e)) * pip   # 並べる用: 20:59 の足の終値で判定
                T.append(rec)
        d += dt.timedelta(days=1)
    return T
T = rows("NZDJPY", 100, "JPY"); TU = rows("NZDUSD", 10000, "USD")
win = lambda r, a=0.0, k="move15": r[k] < -a - 1e-9   # LOW: 判定が建てより a pip を超えて下なら勝ち(同値は負け)
has = lambda k: [r for r in T if k in r]
BE15, PASS15, BE23, PASS23 = 1 / 1.85, 1 / 1.85 + 0.03, 1 / 1.95, 1 / 1.95 + 0.03

print("\n================ 仕組みの確かめ: ウェリントン 07:00 の 1 分の動き(中値、pip。中央値)================")
ERAS = (("2012〜2016", dt.date(2012, 1, 1), dt.date(2016, 12, 31)), ("2017〜2021", dt.date(2017, 1, 1), dt.date(2021, 12, 31)), ("2022〜2025", dt.date(2022, 1, 1), dt.date(2025, 12, 31)), ("2026", dt.date(2026, 1, 1), dt.date(2026, 12, 31)))
for nm, TT, pipn in (("NZDJPY", T, "JPY"), ("NZDUSD", TU, "USD")):
    print(" ", nm, "(金利差 = NZ −", pipn + ")")
    for en, a, b in ERAS:
        g = [r for r in TT if a <= r["d"] <= b and "bar0" in r]
        if not g: continue
        gp = [r["gap"] for r in g]; w3 = [r["gap"] / 100 * 3 / 365 * 1e4 for r in g]
        print("    %s 金利差 %.2f〜%.2f: " % (en, min(gp), max(gp)) + " / ".join("%s %s(n%d)" % (WD[w], med([r["bar0"] for r in g if r["wd"] == w]), sum(r["wd"] == w for r in g)) for w in range(5))
              + " | 水曜の理屈の幅(3 日分)の中央値 %.2f pip" % st.median([r["width"] for r in g if r["wd"] == 2 and "width" in r]))
print("  NZDJPY の水曜・金利差の帯ごと(07:00 の 1 分 / 2 分前→2 分後 / 理屈の幅。中央値 pip):")
BANDMED = []
for lo, hi in ((-9, 1.0), (1.0, 2.0), (2.0, 3.0), (3.0, 4.5), (4.5, 99)):
    g = [r for r in T if r["wd"] == 2 and lo <= r["gap"] < hi and "bar0" in r]   # 1 分の動きは、その足と次の足があれば数える(検算で直した。以前は「前後」の値もある日だけ)
    if g:
        BANDMED.append(st.median([r["bar0"] for r in g]))
        print("    金利差 %s〜%s: 1 分 %s(n%d、%s〜%s)/ 前後 %s / 理屈 %.2f | 同じ帯の月火木の 1 分 %s" % (lo if lo > -9 else "", hi if hi < 99 else "", med([r["bar0"] for r in g]), len(g), g[0]["d"], g[-1]["d"], med([r["around"] for r in g if "around" in r]), st.median([r["width"] for r in g if "width" in r]), med([r["bar0"] for r in T if r["wd"] in (0, 1, 3) and lo <= r["gap"] < hi and "bar0" in r])))
print("  どちらの金利差で動くか(NZDJPY の水曜、NZ − 米国 がマイナスで NZ − 日本 がプラスの時期): ", end="")
g = [r for r in T if r["wd"] == 2 and "bar0" in r and r["gap"] > 0.5 and (rate("NZD", r["d"]) - rate("USD", r["d"])) < -0.25]
print("1 分 %s(n%d、NZ − 日本 の中央値 %.2f、NZ − 米国 の中央値 %.2f)" % (med([r["bar0"] for r in g]), len(g), st.median([r["gap"] for r in g]) if g else 0, st.median([rate("NZD", r["d"]) - rate("USD", r["d"]) for r in g]) if g else 0))

print("\n================ Q214: 15 分の形(1 分前 → 5 分後、LOW)。分岐 54.05%・合格線 57.05% ================")
G = sorted([r for r in has("move15") if r["wd"] == 2 and r["gap"] >= 2.0], key=lambda r: r["d"]); C = [r for r in has("move15") if r["wd"] in (0, 1, 3) and r["gap"] >= 2.0]
def line(g, lab):
    print("  %s: 不利 0 %s / 0.5 pip(主)%s / 1.0 pip %s / 厳しい側 %s | 買値売値の差 %.1f pip" % (lab, f([win(r) for r in g]), f([win(r, 0.5) for r in g]), f([win(r, 1.0) for r in g]), f([r["strict15"] for r in g]), (sum(r["spr15"] for r in g) / len(g)) if g else 0))
line(G, "門の中の水曜(金利差 2.0 以上)"); line(C, "同じ門の月・火・木      ")
w = [win(r, 0.5) for r in G]; cw = [win(r, 0.5) for r in C]; h = len(G) // 2
print("  (1) 回数 %d(150 以上か: %s)" % (len(G), len(G) >= 150))
print("  (2) 主の数え方: 全体 %s / 前半 %s(〜%s)/ 後半 %s → 3 つとも 57.05%% 以上か: %s" % (f(w), f(w[:h]), G[h - 1]["d"], f(w[h:]), all(sum(v) / len(v) >= PASS15 for v in (w, w[:h], w[h:]))))
g2 = [r for r in has("move15_e2") if r["wd"] == 2 and r["gap"] >= 2.0]
hc = dt.date(2019, 6, 30); c1 = [win(r, 0.5) for r in G if r["d"] <= hc]; c2 = [win(r, 0.5) for r in G if r["d"] > hc]
print("      暦で二等分(〜2019-06 / 2019-07〜)にした場合: 前半 %s / 後半 %s → 57.05%% 以上か: %s" % (f(c1), f(c2), all(v and sum(v) / len(v) >= PASS15 for v in (c1, c2))))
print("  (3) 厳しい側 %s(54.05%% 以上か: %s)/ 建てを 2 分前にずらした主の数え方 %s(54.05%% 以上か: %s)" % (f([r["strict15"] for r in G]), sum(r["strict15"] for r in G) / len(G) >= BE15, f([win(r, 0.5, "move15_e2") for r in g2]), sum(win(r, 0.5, "move15_e2") for r in g2) / len(g2) >= BE15))
print("  (4) 水曜 − 月火木 = %+.1fpt(8pt 以上か: %s)/ 分岐との差の z %+.2f(2.5 以上か: %s)" % (100 * (sum(w) / len(w) - sum(cw) / len(cw)), sum(w) / len(w) - sum(cw) / len(cw) >= 0.08, z(w, BE15), z(w, BE15) >= 2.5))
wk = {tuple(r["d"].isocalendar())[:2] for r in G}; Cw = [r for r in has("move15") if r["wd"] in (0, 1, 3) and tuple(r["d"].isocalendar())[:2] in wk]; cww = [win(r, 0.5) for r in Cw]
print("      比べる相手を「門の中の水曜と同じ週の月・火・木」に限った場合: %s → 差 %+.2fpt(8pt 以上か: %s)| 上の行の差は %+.2fpt" % (f(cww), 100 * (sum(w) / len(w) - sum(cww) / len(cww)), sum(w) / len(w) - sum(cww) / len(cww) >= 0.08, 100 * (sum(w) / len(w) - sum(cw) / len(cw))))
print("      曜日ごと(同じ週の月・火・木。読み方の比較用。合否は上のまとめた差で決める): " + " / ".join("%s %s(水曜との差 %+.2fpt)" % (WD[k], f([win(r, 0.5) for r in Cw if r["wd"] == k]), 100 * (sum(w) / len(w) - sum(win(r, 0.5) for r in Cw if r["wd"] == k) / sum(r["wd"] == k for r in Cw))) for k in (0, 1, 3)))
w0 = [win(r) for r in G]; c0 = [win(r) for r in C]; cw0 = [win(r) for r in Cw]; rt = lambda v: sum(v) / len(v)
print("      不利 0 で数えた場合(読み方の比較用。合否は主の数え方で決める): 水曜 %s − 同じ門の月・火・木 %s = %+.2fpt(8pt 以上か: %s)/ − 同じ週の月・火・木 %s = %+.2fpt(8pt 以上か: %s)" % (f(w0), f(c0), 100 * (rt(w0) - rt(c0)), rt(w0) - rt(c0) >= 0.08, f(cw0), 100 * (rt(w0) - rt(cw0)), rt(w0) - rt(cw0) >= 0.08))
pool = []; pool5 = []
for nm, lab in (("pm", "1 時間前"), ("pp", "1 時間後")):
    g = [r for r in has("move15_" + nm) if r["wd"] == 2 and r["gap"] >= 2.0]; v0 = [win(r, 0.0, "move15_" + nm) for r in g]; pool += v0; pool5 += [win(r, 0.5, "move15_" + nm) for r in g]
    print("  (5) にせの時刻(%s): 不利 0 %s / 0.5 pip %s → 不利 0 で 46〜54%% の中か: %s" % (lab, f(v0), f([win(r, 0.5, "move15_" + nm) for r in g]), 0.46 <= sum(v0) / len(v0) <= 0.54))
print("      2 つのにせの時刻を合わせて数えた場合(読み方の比較用。合否は 2 つそれぞれで決める): 不利 0 %s(%d 勝)→ 46〜54%% の中か: %s / 0.5 pip(主の数え方)%s(%d 勝)→ 46〜54%% の中か: %s" % (f(pool), sum(pool), 0.46 <= rt(pool) <= 0.54, f(pool5), sum(pool5), 0.46 <= rt(pool5) <= 0.54))
yrs = collections.defaultdict(list)
for r in G: yrs[r["d"].year].append(win(r, 0.5))
print("  (6) 年ごと(主の数え方): " + " ".join("%d:%s" % (y, f(v)) for y, v in sorted(yrs.items())) + " → 分岐を下回る年 %d(3 以下か: %s)" % (sum(sum(v) / len(v) < BE15 for v in yrs.values()), sum(sum(v) / len(v) < BE15 for v in yrs.values()) <= 3))
wed_big = all(st.median([r["bar0"] for r in T if a <= r["d"] <= b and "bar0" in r and r["wd"] == 2]) < min(st.median([r["bar0"] for r in T if a <= r["d"] <= b and "bar0" in r and r["wd"] == w]) for w in (0, 1, 3, 4)) for en, a, b in ERAS)
mono5 = all(BANDMED[i + 1] < BANDMED[i] for i in range(len(BANDMED) - 1)); mono3 = all(BANDMED[i + 1] < BANDMED[i] for i in range(2, len(BANDMED) - 1))
print("  (7) 仕組み: 水曜の 1 分の下げがどの時期でも他の曜日より大きいか: %s / 金利差の帯が上がるほど大きいか(5 つの帯): %s(門の中の 3 つの帯だけなら %s)→ 満たすか: %s" % (wed_big, mono5, mono3, wed_big and mono5))
print("  金利差の帯 × 時期(水曜、主の数え方 / 不利 0 / 厳しい側):")
for lo, hi in ((2.0, 3.0), (3.0, 4.5), (4.5, 99)):
    for en, a, b in ERAS:
        g = [r for r in G if lo <= r["gap"] < hi and a <= r["d"] <= b]
        if g: print("    金利差 %s〜%s・%s: %s / %s / %s(%s〜%s)" % (lo, hi if hi < 99 else "", en, f([win(r, 0.5) for r in g]), f([win(r) for r in g]), f([r["strict15"] for r in g]), g[0]["d"], g[-1]["d"]))
print("  付け替え幅の帯ごと(全部の金利差。主の数え方 / 不利 0 / 厳しい側):")
for lab, sel in (("水曜", lambda r: r["wd"] == 2), ("月火木", lambda r: r["wd"] in (0, 1, 3)), ("金曜", lambda r: r["wd"] == 4)):
    for lo, hi in ((-99, 0.5), (0.5, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 3.0), (3.0, 99)):
        g = [r for r in has("move15") if sel(r) and "width" in r and lo <= r["width"] < hi]
        if g: print("    %s・幅 %s〜%s pip: %s / %s / %s(%s〜%s)" % (lab, lo if lo > -99 else "", hi if hi < 99 else "", f([win(r, 0.5) for r in g]), f([win(r) for r in g]), f([r["strict15"] for r in g]), min(r["d"] for r in g), max(r["d"] for r in g)))
g = sorted([r for r in has("move15") if r["wd"] == 2 and "width" in r and 1.0 <= r["width"] < 1.5], key=lambda r: r["d"])
if g:
    w_ = [win(r, 0.5) for r in g]; h_ = len(g) // 2
    print("  今の水準(幅 1.0〜1.5 pip の水曜。合否には使わない): 主 %s(z %+.2f)前半 %s 後半 %s / 不利 0 %s / 1.0 pip %s / 厳しい側 %s / 金利差 %.2f〜%.2f" % (f(w_), z(w_, BE15), f(w_[:h_]), f(w_[h_:]), f([win(r) for r in g]), f([win(r, 1.0) for r in g]), f([r["strict15"] for r in g]), min(r["gap"] for r in g), max(r["gap"] for r in g)))
    print("    同じ時期の月火木(幅は 3 日分に直して同じ帯): 主 %s / 不利 0 %s" % (f([win(r, 0.5) for r in has("move15") if r["wd"] in (0, 1, 3) and "width" in r and 1.0 <= r["width"] * 3 < 1.5]), f([win(r) for r in has("move15") if r["wd"] in (0, 1, 3) and "width" in r and 1.0 <= r["width"] * 3 < 1.5])))
ga = [r for r in has("move_alt") if r["wd"] == 2 and r["gap"] >= 2.0]
print("  記録のみ: 4 分前 → 10 分後の枠(門の中の水曜): 不利 0 %s / 0.5 pip %s" % (f([win(r, 0.0, "move_alt") for r in ga]), f([win(r, 0.5, "move_alt") for r in ga])))
print("  記録のみ: NZDUSD の同じ形(NZ − 米国 2.0 以上の水曜): 不利 0 %s / 0.5 pip %s / 月火木 0.5 pip %s" % (f([win(r) for r in TU if "move15" in r and r["wd"] == 2 and r["gap"] >= 2.0]), f([win(r, 0.5) for r in TU if "move15" in r and r["wd"] == 2 and r["gap"] >= 2.0]), f([win(r, 0.5) for r in TU if "move15" in r and r["wd"] in (0, 1, 3) and r["gap"] >= 2.0])))

print("\n================ Q215: 23 時間の形(70 分前 → 21:00 UTC、LOW)。分岐 51.28%・合格線 54.28% ================")
w23 = lambda r: r["move23"] < -1e-9
G = sorted([r for r in has("move23") if r["wd"] == 2 and r["gap"] >= 2.0], key=lambda r: r["d"]); C = [r for r in has("move23") if r["wd"] in (0, 1, 3) and r["gap"] >= 2.0]; LG = [r for r in has("move23") if r["wd"] == 2 and r["gap"] < 2.0]
w = [w23(r) for r in G]; a1 = [w23(r) for r in G if r["d"] <= dt.date(2021, 11, 30)]; a2 = [w23(r) for r in G if r["d"] > dt.date(2021, 11, 30)]
print("  門の中の木曜(JST): 中値 %s / 厳しい側 %s | 火・水・金(JST)%s | 金利差 2.0 未満の木曜 %s" % (f(w), f([r["strict23"] for r in G]), f([w23(r) for r in C]), f([w23(r) for r in LG])))
print("  (a) 回数 %d / 全体 %s・前半 %s・後半 %s → 3 つとも 54.28%% 以上か: %s" % (len(G), f(w), f(a1), f(a2), len(G) >= 100 and all(v and sum(v) / len(v) >= PASS23 for v in (w, a1, a2))))
print("  (b) 分岐との差の z %+.2f" % z(w, BE23))
yrs = collections.defaultdict(list)
for r in G: yrs[r["d"].year].append(w23(r))
print("  (c) 年ごと: " + " ".join("%d:%s" % (y, f(v)) for y, v in sorted(yrs.items())) + " → 分岐超の年 %d / %d" % (sum(sum(v) / len(v) > BE23 for v in yrs.values()), len(yrs)))
last = G[-1]["d"]; l12 = [w23(r) for r in G if r["d"] > last - dt.timedelta(days=365)]
print("  (d) 門の開いていた最後の 12 か月(〜%s): %s" % (last, f(l12)))
print("  (e) 木曜 − 火水金 = %+.1fpt / 木曜 − 金利差 2.0 未満の木曜 = %+.1fpt" % (100 * (sum(w) / len(w) - sum(w23(r) for r in C) / len(C)), 100 * (sum(w) / len(w) - sum(w23(r) for r in LG) / len(LG))))
print("  (f) 金利差の帯 × 時期:")
ERAS23 = (("2012〜2015", dt.date(2012, 1, 1), dt.date(2015, 12, 31)), ("2016〜2021", dt.date(2016, 1, 1), dt.date(2021, 12, 31)), ("2022〜2025", dt.date(2022, 1, 1), dt.date(2025, 12, 31)))
for lo, hi in ((2.0, 3.0), (3.0, 4.5), (4.5, 99)):
    for en, a, b in ERAS23:
        g = [r for r in G if lo <= r["gap"] < hi and a <= r["d"] <= b]
        if g: print("    金利差 %s〜%s・%s: 中値 %s / 厳しい側 %s" % (lo, hi if hi < 99 else "", en, f([w23(r) for r in g]), f([r["strict23"] for r in g])))
def ftab(rows, gk="gap"):   # (f) の判定: 時期ごとに、帯を上げた順に勝率を並べ、一度も下がらなければ満たす(値の無いマスは飛ばす)
    out = []; ok = True
    for en, a, b in ERAS23:
        seq = [g for g in ([w23(r) for r in rows if lo <= r[gk] < hi and a <= r["d"] <= b] for lo, hi in ((2.0, 3.0), (3.0, 4.5), (4.5, 99))) if g]
        ok = ok and all(sum(seq[i]) / len(seq[i]) <= sum(seq[i + 1]) / len(seq[i + 1]) + 1e-12 for i in range(len(seq) - 1)); out.append("%s %s" % (en, " → ".join(f(g) for g in seq)))
    return " / ".join(out), ok
print("      (f) の判定(時期ごとに、帯を上げた順): %s → 帯が上がっても下がらないか: %s" % ftab(G))
print("  (g) 厳しい側 %s" % f([r["strict23"] for r in G]))
print("      帯ごと(全期間): " + " / ".join("金利差 %s〜%s %s" % (lo, hi if hi < 99 else "", f([w23(r) for r in G if lo <= r["gap"] < hi])) for lo, hi in ((2.0, 3.0), (3.0, 4.5), (4.5, 99))))
gc = [r for r in G if "move23_c" in r]
print("  判定の取り方: 21:00 の足の始値があった日 %d / %d。20:59 の足の終値で判定した場合 %s(同じ日で 21:00 の始値なら %s)" % (sum(r["j_open"] for r in G), len(G), f([r["move23_c"] < -1e-9 for r in gc]), f([w23(r) for r in gc])))
go = [r for r in G if r["j_open"]]   # 登録の文面どおり、21:00 の足がある日だけ(無い日を直前の足で代えない)。検算の別の読み方
print("  21:00 の足がある日だけで数えた場合: 中値 %s(z %+.2f)/ 厳しい側 %s / 前半 %s・後半 %s / (d) 最後の 12 か月 %s" % (f([w23(r) for r in go]), z([w23(r) for r in go], BE23), f([r["strict23"] for r in go]), f([w23(r) for r in go if r["d"] <= dt.date(2021, 11, 30)]), f([w23(r) for r in go if r["d"] > dt.date(2021, 11, 30)]), f([w23(r) for r in go if r["d"] > last - dt.timedelta(days=365)])))
print("      その場合の (f): %s → 下がらないか: %s" % ftab(go))
gj = sorted([r for r in has("move23") if r["wd"] == 2 and r["gap_jst"] >= 2.0 and r["j_open"]], key=lambda r: r["d"]); lj = gj[-1]["d"]   # 門を JST の日付で読み、21:00 の足がある日だけ(検算の計算し直しの読み方)
print("  門を JST の日付で読み、21:00 の足がある日だけで数えた場合: 中値 %s(z %+.2f)/ (d) 最後の 12 か月(〜%s)%s / (f) %s → 下がらないか: %s" % ((f([w23(r) for r in gj]), z([w23(r) for r in gj], BE23), lj, f([w23(r) for r in gj if r["d"] > lj - dt.timedelta(days=365)])) + ftab(gj, "gap_jst")))
gjf = sorted([r for r in has("move23") if r["wd"] == 2 and r["gap_jst"] >= 2.0], key=lambda r: r["d"]); ljf = gjf[-1]["d"]   # 門を JST の日付で読み、足が無い日は直前の足で代える(4 つ目の組み合わせ)
print("  門を JST の日付で読み、21:00 の足が無い日は直前の足で代えた場合: 中値 %s(z %+.2f)/ (d) 最後の 12 か月(〜%s)%s / (f) %s → 下がらないか: %s" % ((f([w23(r) for r in gjf]), z([w23(r) for r in gjf], BE23), ljf, f([w23(r) for r in gjf if r["d"] > ljf - dt.timedelta(days=365)])) + ftab(gjf, "gap_jst")))
bnd = lambda x: sum(x >= t for t in (2.0, 3.0, 4.5)); fd = lambda r: "%s(金利差 %.2f → %.2f、21:00 の足%s)" % (r["d"], r["gap"], r["gap_jst"], "あり" if r.get("j_open") else "なし")
dm = [r for r in T if r["wd"] == 2 and (r["gap"] >= 2.0) != (r["gap_jst"] >= 2.0)]; db = [r for r in T if r["wd"] == 2 and r["gap"] >= 2.0 and r["gap_jst"] >= 2.0 and bnd(r["gap"]) != bnd(r["gap_jst"])]
print("  門を読む日付(UTC の水曜か、その翌日 = JST の木曜か)で変わる日(UTC の日付): 門の内外が変わる %d 日 = %s / 金利差の帯だけ変わる %d 日 = %s" % (len(dm), " ".join(fd(r) for r in dm), len(db), " ".join(fd(r) for r in db)))
wk = {tuple(r["d"].isocalendar())[:2] for r in G}; Cw = [r for r in has("move23") if r["wd"] in (0, 1, 3) and tuple(r["d"].isocalendar())[:2] in wk]
print("  比べる相手を「門の中の木曜と同じ週の火・水・金(JST)」に限った場合: %s" % f([w23(r) for r in Cw]))
print("  NZ の夏時間(建て 16:50 UTC)%s / 冬時間(17:50 UTC)%s | 判定の買値売値の差の中央値 %.1f pip" % (f([w23(r) for r in G if r["hour"] == 18]), f([w23(r) for r in G if r["hour"] == 19]), st.median([r["spr23j"] for r in G])))

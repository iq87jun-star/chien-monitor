"""Q214〜Q219 の検算で出た指摘を、同じデータから確かめ直すための補足(合否には使わない。合否は各 Q の計算プログラムの出力で決まる)。
A = NZDJPY のウェリントン 07:00(Q214・Q215)、B = スポ末の仲値(Q216〜Q219)、C = データの穴と、週ごとのファイルの点検(25 通貨)。
買値(Bid)・売値(Ask)を分けた行、金曜との比べ、帯 × 時期の表(A12)、月末まわりの欠け(C の最後の行)は、記録の点検(2 回目)の指摘を自分の側で出し直すために足した。
使い方: python3 -I -B q214_q219_kensan_hosoku.py <FXCM(2016〜)> <FXCM(2012〜2016)> <policy_rates.json> <policy_rates_chf_nzd_cad.json> <fomc_dates.json> <to_live.py のある場所> <キャッシュ json(無ければ作る)>
FXCM の 1 分足: 列 0 = 足の始まりの時刻(UTC)、1 = 買値(Bid)の始値、5 = 売値(Ask)の始値、4・8 = それぞれの終値(A9 だけで使う)。中値 = 買値と売値の平均。同値は負け。
"""
import sys, os, gzip, glob, json, math, calendar, datetime as dt, collections, statistics as st
from zoneinfo import ZoneInfo
F1, F0, RT, RT2, FOMC, OPS, CACHE = sys.argv[1:8]
sys.dont_write_bytecode = True   # to_live.py のある場所に __pycache__ を作らない(-B を付け忘れても)
sys.path.insert(0, OPS); import to_live as L
SPOT = ("USDJPY", "EURJPY", "GBPJPY", "USDCHF", "USDCAD", "EURUSD"); CUR = ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")
VER = 3   # キャッシュに入れる足の選び方を変えたら上げる(古いキャッシュは作り直す)
X = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
if X.get("_v") != VER:
    X = {"_v": VER, "_bad": [], "NZDJPY": {}}; X.update({p: {} for p in SPOT})
    for p in ("NZDJPY",) + SPOT:
        nz = p == "NZDJPY"
        for fn in sorted(glob.glob(f"{F1}/{p}_*.csv.gz") + glob.glob(f"{F0}/{p}_*.csv.gz")):
            try:
                for ln in gzip.open(fn, "rt"):
                    t = ln[:16]
                    if not t[11:13].isdigit(): continue
                    hh, mm = int(t[11:13]), int(t[14:16])
                    if nz:   # にせの時刻(10 分刻み)、07:00 とその 1 時間前後の分、Q215 の建て(20 分刻み)と判定(20:50〜22:10)
                        if (13 <= hh <= 21 and (mm % 10 in (5, 6, 7, 9) or (16 <= hh <= 20 and (mm >= 49 or mm <= 16)))) or (15 <= hh <= 19 and mm % 20 in (10, 11, 12)) or (hh == 20 and mm >= 50) or hh == 21 or (hh == 22 and mm <= 10):
                            r = ln.split(","); X[p][t] = (float(r[1]), float(r[5]), float(r[4]), float(r[8]))   # 買値の始値・売値の始値・買値の終値・売値の終値
                    elif (hh == 0 and mm >= 30) or (hh == 1 and mm <= 10):
                        r = ln.split(","); X[p][t] = (float(r[1]) + float(r[5])) / 2
            except Exception: X["_bad"].append(os.path.basename(fn))
    json.dump(X, open(CACHE, "w"))
print("読めなかったファイル(7 通貨): %d %s" % (len(X["_bad"]), " ".join(X["_bad"])))
f = lambda v: "%.1f%%(%d/%d)" % (100 * sum(v) / len(v), sum(v), len(v)) if v else "—"
ms = lambda v: "%+.2f(%.2f)" % (st.mean(v), st.stdev(v) / math.sqrt(len(v))) if len(v) > 1 else "—"
D = dt.date; M1 = dt.timedelta(minutes=1); WD = "月火水木金"

# ======================================================================================================
print("================ A. NZDJPY のウェリントン 07:00(Q214 の補足)================")
RATES = json.load(open(RT)); RATES["NZD"] = json.load(open(RT2))["NZD"]
RATES["JPY"] = sorted([["2010-10-06", 0.1]] + [x for x in RATES["JPY"] if x[0] > "2010-10-06"])
def rate(c, d):   # 発表日の翌日から(Q214 と同じ)
    v = None
    for ds, x in RATES[c]:
        if ds < d.isoformat(): v = x
    return v
AKL = ZoneInfo("Pacific/Auckland"); U = dt.timezone.utc
def roll_utc(d): n = d + dt.timedelta(days=1); return dt.datetime(n.year, n.month, n.day, 7, 0, tzinfo=AKL).astimezone(U).replace(tzinfo=None)
N = X["NZDJPY"]
def bar(t): return N.get(t.strftime("%m/%d/%Y %H:%M"))
def first(t, n=3):
    for i in range(n):
        v = bar(t + i * M1)
        if v: return v
mid = lambda v: (v[0] + v[1]) / 2
FOMCD = {D.fromisoformat(x) for x in json.load(open(FOMC))}
T = []; d = D(2012, 1, 2)
while d < D(2026, 12, 19):
    if d.weekday() < 5:
        g = round(rate("NZD", d) - rate("JPY", d), 3); R = roll_utc(d); days = 3 if d.weekday() == 2 else 1
        rec = dict(d=d, wd=d.weekday(), gap=g, R=R); e, x5 = bar(R - M1), first(R + 5 * M1)
        if e and x5:
            rec["mv"] = (mid(x5) - mid(e)) * 100; rec["strict"] = x5[1] < e[0]; rec["worst"] = max(x5[:2]) < min(e[:2])
            rec["xj"] = x5[1] < x5[0]; rec["xe"] = e[1] < e[0]; rec["width"] = g / 100 * mid(e) * days / 365 * 100
        P = {k: bar(R + k * M1) for k in (-10, -5, -1, 0, 1, 5, 10, 15)}
        for a, b in ((-5, -1), (-1, 1), (0, 1), (1, 5), (-1, 5), (5, 10), (-1, 10), (-5, 10)):
            if P[a] and P[b]: rec["s%d_%d" % (a, b)] = (mid(P[b]) - mid(P[a])) * 100; rec["b%d_%d" % (a, b)] = (P[b][0] - P[a][0]) * 100; rec["a%d_%d" % (a, b)] = (P[b][1] - P[a][1]) * 100   # s = 中値、b = 買値(Bid)、a = 売値(Ask)
        for k in (-1, 1, 5):
            if P[k]: rec["w%d" % k] = (P[k][1] - P[k][0]) * 100   # 売り買いの幅(pip)
        for k in (-60, 60):   # 1 時間ずれた同じ 1 分
            a, b = bar(R + k * M1), bar(R + (k + 1) * M1)
            if a and b: rec["h%d" % k] = (mid(b) - mid(a)) * 100
        if P[-1]: rec["th"] = g / 100 * mid(P[-1]) * days / 365 * 100   # 理屈の幅(pip)
        T.append(rec)
    d += dt.timedelta(days=1)
win = lambda r, a=0.5: r["mv"] < -a - 1e-9
GATE = [r for r in T if r["wd"] == 2 and r["gap"] >= 2.0]; G = [r for r in GATE if "mv" in r]
print("A1 門の中(金利差 2.0 以上)の水曜 %d 日のうち、記録のある日 %d、無い日 %d: %s" % (len(GATE), len(G), len(GATE) - len(G), " ".join(str(r["d"]) for r in GATE if "mv" not in r)))
B45 = [r for r in G if r["gap"] >= 4.5]; LO = [r for r in G if r["gap"] < 4.5]
z = lambda v, be=1 / 1.85: (sum(v) / len(v) - be) / math.sqrt(be * (1 - be) / len(v))
print("A2 金利差 4.5 以上の水曜: %s〜%s、主 %s / 厳しい側 %s" % (B45[0]["d"], B45[-1]["d"], f([win(r) for r in B45]), f([r["strict"] for r in B45])))
for a, b in ((D(2023, 3, 1), D(2023, 6, 30)), (D(2023, 7, 1), D(2023, 12, 31)), (D(2024, 1, 1), D(2024, 6, 30)), (D(2024, 7, 1), D(2024, 11, 30)), (D(2023, 3, 1), D(2024, 7, 31)), (D(2024, 8, 1), D(2024, 11, 30))):
    g = [r for r in B45 if a <= r["d"] <= b]; print("     %s〜%s: 主 %s / 厳しい側 %s" % (a, b, f([win(r) for r in g]), f([r["strict"] for r in g])))
print("   金利差 2.0〜4.5 の水曜(門の中の残り): 主 %s(z %+.2f)/ 厳しい側 %s" % (f([win(r) for r in LO]), z([win(r) for r in LO]), f([r["strict"] for r in LO])))
g = [r for r in G if D(2022, 11, 30) <= r["d"] <= D(2023, 2, 22)]; print("   金利差 4.35 の水曜(%s〜%s): 主 %s / 厳しい側 %s" % (g[0]["d"], g[-1]["d"], f([win(r) for r in g]), f([r["strict"] for r in g])))
print("A3 時期ごと(水曜の全部。門の外も含む。主 / 厳しい側):")
PER = (("2022-06〜2023-02", D(2022, 6, 1), D(2023, 2, 28)), ("2023-03〜2024-11", D(2023, 3, 1), D(2024, 11, 30)), ("2024-12〜2025-11", D(2024, 12, 1), D(2025, 11, 30)), ("2025-12〜2026-12", D(2025, 12, 1), D(2026, 12, 31)))
for nm, a, b in PER:
    g = [r for r in T if r["wd"] == 2 and "mv" in r and a <= r["d"] <= b]; print("     %s: %s / %s(金利差 %.2f〜%.2f)" % (nm, f([win(r) for r in g]), f([r["strict"] for r in g]), min(r["gap"] for r in g), max(r["gap"] for r in g)))
print("A4 分ごとの形(中値、平均(標準誤差)pip)。列: 5 分前→1 分前 | 1 分前→1 分後 | 1 分後→5 分後 | 1 分前→5 分後(登録の形)| 5 分後→10 分後 | 1 分前→10 分後 | 理屈の幅の平均")
def shape(lab, g):
    g = [r for r in g if all(k in r for k in ("s-5_-1", "s-1_1", "s1_5", "s-1_5", "s5_10", "s-1_10", "width"))]
    print("     %s(n%d): %s | %s | %s | %s | %s | %s | %.2f" % (lab, len(g), ms([r["s-5_-1"] for r in g]), ms([r["s-1_1"] for r in g]), ms([r["s1_5"] for r in g]), ms([r["s-1_5"] for r in g]), ms([r["s5_10"] for r in g]), ms([r["s-1_10"] for r in g]), st.mean([r["width"] for r in g])))
    return g
tstat = lambda v: st.mean(v) / (st.stdev(v) / math.sqrt(len(v))); up = lambda v: sum(x > 1e-9 for x in v)
def sides(g):   # 同じ日を、買値(Bid)と売値(Ask)に分けて見る
    b, a = [r["b1_5"] for r in g], [r["a1_5"] for r in g]
    print("       → 買値と売値に分けると: 1 分前→1 分後 買値 %+.2f・売値 %+.2f | 売り買いの幅の平均 1 分前 %.2f → 1 分後 %.2f → 5 分後 %.2f pip(中央値 %.2f → %.2f → %.2f)| 1 分後→5 分後 買値 %+.2f(t %+.1f、上げた日 %d / %d)・売値 %+.2f(t %+.1f、上げた日 %d / %d)| 1 分前→5 分後 買値 %+.2f・売値 %+.2f | 1 分前→10 分後 買値 %+.2f・売値 %+.2f" % (
        st.mean([r["b-1_1"] for r in g]), st.mean([r["a-1_1"] for r in g]), st.mean([r["w-1"] for r in g]), st.mean([r["w1"] for r in g]), st.mean([r["w5"] for r in g]), st.median([r["w-1"] for r in g]), st.median([r["w1"] for r in g]), st.median([r["w5"] for r in g]),
        st.mean(b), tstat(b), up(b), len(b), st.mean(a), tstat(a), up(a), len(a), st.mean([r["b-1_5"] for r in g]), st.mean([r["a-1_5"] for r in g]), st.mean([r["b-1_10"] for r in g]), st.mean([r["a-1_10"] for r in g])))
SH = {}
W = [r for r in T if r["wd"] == 2]; O = [r for r in T if r["wd"] in (0, 1, 3)]
for nm, a, b in (("水曜 2023-03〜2024-07", D(2023, 3, 1), D(2024, 7, 31)), ("水曜 2024-08〜2024-11", D(2024, 8, 1), D(2024, 11, 30)), ("水曜 2024-12〜2025-11", D(2024, 12, 1), D(2025, 11, 30)), ("水曜 2025-12〜2026-12", D(2025, 12, 1), D(2026, 12, 31)), ("水曜 2024-08 以降の全部", D(2024, 8, 1), D(2026, 12, 31)), ("水曜 2012-01〜2024-07", D(2012, 1, 1), D(2024, 7, 31))):
    g = SH[nm] = shape(nm, [r for r in W if a <= r["d"] <= b])
    if nm.endswith("全部"):
        v = [r["s1_5"] for r in g]; print("       → 1 分後→5 分後の戻りの t %+.1f、上げた日 %d / %d" % (st.mean(v) / (st.stdev(v) / math.sqrt(len(v))), sum(x > 1e-9 for x in v), len(v)))
    if nm in ("水曜 2023-03〜2024-07", "水曜 2024-08 以降の全部"): sides(g)
sides(shape("月火木 2024-08 以降", [r for r in O if r["d"] >= D(2024, 8, 1)]))
print("A5 2024-08 以降の登録の形(門に関係なく): 水曜 %s / 月火木 %s | うち門の開いていた 2025-11 まで: 水曜 主 %s・厳しい側 %s / 月火木 %s" % (
    f([win(r) for r in W if "mv" in r and r["d"] >= D(2024, 8, 1)]), f([win(r) for r in O if "mv" in r and r["d"] >= D(2024, 8, 1)]),
    f([win(r) for r in W if "mv" in r and r["d"] >= D(2024, 8, 1) and r["gap"] >= 2.0]), f([r["strict"] for r in W if "mv" in r and r["d"] >= D(2024, 8, 1) and r["gap"] >= 2.0]), f([win(r) for r in O if "mv" in r and r["d"] >= D(2024, 8, 1) and r["gap"] >= 2.0])))
e1 = lambda g: [r for r in g if "mv" in r and r["d"] < D(2024, 8, 1) and 2.0 <= r["gap"] < 4.5]; e2 = lambda g: [r for r in g if "mv" in r and r["d"] >= D(2024, 8, 1) and r["gap"] >= 2.0]; rt = lambda v: sum(v) / len(v)
print("     比べる相手との差(登録の形、主の数え方): 2024-07 までの金利差 2.0〜4.5 の週 = 水曜 %s・厳しい側 %s / 月火木 %s → %+.1fpt | 門の開いていた 2024-08〜2025-11 = %+.1fpt" % (
    f([win(r) for r in e1(W)]), f([r["strict"] for r in e1(W)]), f([win(r) for r in e1(O)]), 100 * (rt([win(r) for r in e1(W)]) - rt([win(r) for r in e1(O)])), 100 * (rt([win(r) for r in e2(W)]) - rt([win(r) for r in e2(O)]))))
left = lambda g: -sum(r["s-1_5"] for r in g) / sum(r["width"] for r in g)
print("     登録の判定の時刻(5 分後)に残っている下げ ÷ 理屈の幅(水曜、平均どうし。A4 と同じ日): 2012-01〜2024-07 %.2f / 2023-03〜2024-07 %.2f / 2024-08 以降 %.2f(うち門の開いていた 2025-11 まで %.2f)" % (
    left(SH["水曜 2012-01〜2024-07"]), left(SH["水曜 2023-03〜2024-07"]), left(SH["水曜 2024-08 以降の全部"]), left([r for r in SH["水曜 2024-08 以降の全部"] if r["gap"] >= 2.0])))
print("A6 売値が買値より下の気配(交差): 門の中の水曜で、判定の足が交差 %d 日(2012〜2016 に %d 日)、建ての足が交差 %d 日。厳しい側 %s → いちばん不利な側どうしに直すと %s(2012〜2016 だけ: %s → %s)" % (
    sum(r["xj"] for r in G), sum(r["xj"] for r in G if r["d"].year <= 2016), sum(r["xe"] for r in G), f([r["strict"] for r in G]), f([r["worst"] for r in G]), f([r["strict"] for r in G if r["d"].year <= 2016]), f([r["worst"] for r in G if r["d"].year <= 2016])))
def fake_mv(off, days):
    v = []
    for r in days:
        e, j = bar(r["R"] + (off - 1) * M1), first(r["R"] + (off + 5) * M1)
        if e and j: v.append((mid(j) - mid(e)) * 100)
    return v
fake = lambda off, days, a=0.0: [m < -a - 1e-9 for m in fake_mv(off, days)]
OFFS = [o for o in range(-240, 121, 10) if o != 0]; pl = [(o, fake(o, GATE)) for o in OFFS]; pr = [100 * sum(v) / len(v) for o, v in pl]
print("A7 にせの時刻を %d 通り(−240〜+120 分、10 分刻み。門の中の水曜、不利 0、同値は負け): 平均 %.1f%%、ばらつき(標準偏差)%.1fpt、46〜54%% の外 %d / %d。−60 分 = %.1f%%(%d 通りの中で上から %d 番目)、+60 分 = %.1f%%" % (
    len(OFFS), st.mean(pr), st.stdev(pr), sum(not 46 <= x <= 54 for x in pr), len(pr), pr[OFFS.index(-60)], len(pr), sorted(pr, reverse=True).index(pr[OFFS.index(-60)]) + 1, pr[OFFS.index(60)]))
mvs = [(o, fake_mv(o, GATE)) for o in OFFS]; allm = [m for o, v in mvs for m in v]; nd, nt, nu = sum(m < -1e-9 for m in allm), sum(abs(m) <= 1e-9 for m in allm), sum(m > 1e-9 for m in allm)
bef = [x for o, x in zip(OFFS, pr) if o < 0]; aft = [x for o, x in zip(OFFS, pr) if o > 0]
print("     %d 通りの合計 %d 回: 下げ %d(%.1f%%)/ 同値 %d(%.2f%%)/ 上げ %d(%.1f%%)。同値を除いた下げの割合 %.1f%% = 中心が 50%% より低いのは同値のせいではない" % (len(OFFS), len(allm), nd, 100 * nd / len(allm), nt, 100 * nt / len(allm), nu, 100 * nu / len(allm), 100 * nd / (nd + nu)))
print("     07:00 より前の %d 通りの平均 %.1f%%(外 %d)/ 後の %d 通りの平均 %.1f%%(外 %d、50%% 未満 %d)" % (len(bef), st.mean(bef), sum(not 46 <= x <= 54 for x in bef), len(aft), st.mean(aft), sum(not 46 <= x <= 54 for x in aft), sum(x < 50 for x in aft)))
ns = sorted((len(v), o) for o, v in pl); a11 = [x for o, x in zip(OFFS, pr) if 0 < o < 120]
ej = lambda r, o: (bool(bar(r["R"] + (o - 1) * M1)), bool(first(r["R"] + (o + 5) * M1)))
lost = [r for r in GATE if all(ej(r, -60)) and not all(ej(r, 120))]; lw = [ej(r, 120) for r in lost if r["R"].hour == 19]
print("     回数: %d 通りが %d〜%d、%+d 分だけ %d。−60 分にあって %+d 分に無い %d 日のうち %d 日は NZ の冬時間の日(その時刻 = 21:00 UTC = NY 17:00。建ての 20:59 の足だけ無い %d 日・判定の 21:05〜07 の足だけ無い %d 日・両方無い %d 日)。%+d 分を除く後の %d 通り: 平均 %.1f%%(外 %d、50%% 未満 %d)" % (
    len(ns) - 1, ns[1][0], ns[-1][0], ns[0][1], ns[0][0], ns[0][1], len(lost), len(lw), sum(not e and j for e, j in lw), sum(e and not j for e, j in lw), sum(not e and not j for e, j in lw), ns[0][1], len(a11), st.mean(a11), sum(not 46 <= x <= 54 for x in a11), sum(x < 50 for x in a11)))
Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2))); sdn = 100 * math.sqrt(0.25 / len(G)); pout = lambda c: 1 - (Phi((54 - c) / sdn) - Phi((46 - c) / sdn))
p_out = sum(not 46 <= x <= 54 for x in pr) / len(pr); rest = [x for o, x in zip(OFFS, pr) if abs(o) != 60]; k_rest = sum(not 46 <= x <= 54 for x in rest)
print("     2 つのにせの時刻のどちらかが帯(46〜54%%)の外に出る見込み: 偶然だけ(中心 50%%、ぶれ %.2fpt)なら %.0f%% / 前と後の実測の中心(%.1f%%・%.1f%%)を入れると %.0f%% / %d 通りの実測の割合(%d / %d)から %.0f%%(この %d つには登録した 2 つ自身が入っている。2 つを除く %d 通りでは %d / %d から %.0f%%)" % (
    sdn, 100 * (1 - (1 - pout(50)) ** 2), st.mean(bef), st.mean(aft), 100 * (1 - (1 - pout(st.mean(bef))) * (1 - pout(st.mean(aft)))), len(pr), sum(not 46 <= x <= 54 for x in pr), len(pr), 100 * (1 - (1 - p_out) ** 2),
    sum(not 46 <= x <= 54 for x in pr), len(rest), k_rest, len(rest), 100 * (1 - (1 - k_rest / len(rest)) ** 2)))
AFT = [o for o in OFFS if o > 0]
def after(days):   # 07:00 より後の 12 通り: 通りごとの割合の平均、日ごとの割合(その日の 12 通りのうち下げた割合)、+60 分だけ
    dayv = []
    for r in days:
        v = [m < -1e-9 for o in AFT for m in fake_mv(o, [r])]
        if v: dayv.append(100 * sum(v) / len(v))
    return st.mean([100 * rt(fake(o, days)) for o in AFT]), dayv, fake(60, days)
GRP = (("門の中の水曜", GATE), ("門の中の水曜(FOMC の日を除く)", [r for r in GATE if r["d"] not in FOMCD]), ("門の中の金曜(付け替えの無い日)", [r for r in T if r["wd"] == 4 and r["gap"] >= 2.0]), ("門の中の月火木", [r for r in T if r["wd"] in (0, 1, 3) and r["gap"] >= 2.0]), ("門の外の水曜", [r for r in T if r["wd"] == 2 and r["gap"] < 2.0]))
AF = {nm: after(days) for nm, days in GRP}
print("     07:00 より後の %d 通りを、付け替えの無い日と比べる(不利 0、同値は負け。通りごとの平均 / 日ごとの平均と 50%% との差の t / +60 分だけ): " % len(AFT) + " | ".join("%s %.1f%% / %.1f%%(%d 日、t %+.1f)/ %s" % (nm, AF[nm][0], st.mean(AF[nm][1]), len(AF[nm][1]), (st.mean(AF[nm][1]) - 50) / (st.stdev(AF[nm][1]) / math.sqrt(len(AF[nm][1]))), f(AF[nm][2])) for nm, _ in GRP))
def welch(a, b): return st.mean(a) - st.mean(b), (st.mean(a) - st.mean(b)) / math.sqrt(st.variance(a) / len(a) + st.variance(b) / len(b))
print("     日ごとの平均の差: " + " / ".join("%s − %s = %+.1fpt(t %+.1f)" % ((x, y) + welch(AF[x][1], AF[y][1])) for x, y in (("門の中の水曜", "門の中の金曜(付け替えの無い日)"), ("門の中の水曜(FOMC の日を除く)", "門の中の金曜(付け替えの無い日)"), ("門の中の水曜", "門の中の月火木"), ("門の中の水曜", "門の外の水曜"))))
NF = [r for r in GATE if r["d"] not in FOMCD]; NFg = [r for r in NF if "mv" in r]
print("A8 FOMC の日の水曜(暦で %d 日、うち記録のある %d 日)を除く: 主 %s / 不利 0 %s / 厳しい側 %s | にせの時刻 −60 分 %s・+60 分 %s" % (len(GATE) - len(NF), len(G) - len(NFg), f([win(r) for r in NFg]), f([win(r, 0.0) for r in NFg]), f([r["strict"] for r in NFg]), f(fake(-60, NF)), f(fake(60, NF))))
print("A9 Q215(23 時間の形)の判定と建ての時刻を替えた場合(門の中の木曜 JST。中値 / 厳しい側):")
NY = ZoneInfo("America/New_York")
def q215(e_off=-70, judge="lead"):
    w, sx = [], []
    for r in GATE:
        d = r["d"]; e = first(r["R"] + e_off * M1); j = None; day = dt.datetime(d.year, d.month, d.day)
        if judge in ("lead", "exact", "close"):
            o = bar(day.replace(hour=21)) if judge != "close" else None; c = next((v for v in (bar(day.replace(hour=20, minute=k)) for k in (59, 58, 57)) if v), None)
            j = (o[0], o[1]) if o else ((c[2], c[3]) if c and judge != "exact" else None)
        else:
            t0 = {"2055": day.replace(hour=20, minute=55), "2130": day.replace(hour=21, minute=30), "2200": day.replace(hour=22), "ny17": dt.datetime(d.year, d.month, d.day, 17, 0, tzinfo=NY).astimezone(U).replace(tzinfo=None)}[judge]
            v = first(t0, 1 if judge == "2055" else 11); j = (v[0], v[1]) if v else None
        if e and j: w.append((j[0] + j[1]) / 2 < mid(e) - 1e-9); sx.append(j[1] < e[0])
    return w, sx
for lab, jd in (("登録の形(21:00 の足の始値。無い日は 20:59〜57 の終値)", "lead"), ("21:00 の足がある日だけ", "exact"), ("20:59〜57 の足の終値", "close"), ("20:55 の足の始値", "2055"), ("21:30〜21:40 の最初の足", "2130"), ("22:00〜22:10 の最初の足", "2200"), ("毎日 NY 17:00 の最初の足", "ny17")):
    w, sx = q215(judge=jd); print("     判定 = %s: %s / %s" % (lab, f(w), f(sx)))
ev = [(o, q215(e_off=o)[0]) for o in range(-130, 31, 20)]; print("     建てをウェリントン 07:00 の " + " / ".join("%+d 分 %.1f%%" % (o, 100 * sum(w) / len(w)) for o, w in ev))
print("A10 07:00 をはさむ 2 分(1 分前の足の始値 → 1 分後の足の始値)の動きと、理屈の幅(金利差 × 値 × 日数 / 365)に対する割合。中値、FOMC の日を除く、金利差 0.5 以上の日だけ。相場の動きは引いていないので粗い。かっこの中の「買値だけ・売値だけ」は同じ 2 分を片側の値で数えた割合、「売り買いの幅」は 1 分前 → 1 分後の足の始値での平均:")
for nm, a, b in (("2012〜13", 2012, 2013), ("2014〜16", 2014, 2016), ("2017〜19", 2017, 2019), ("2020〜21", 2020, 2021), ("2022", 2022, 2022), ("2023", 2023, 2023), ("2024", 2024, 2024), ("2025", 2025, 2025), ("2026", 2026, 2026)):
    cell = {}
    for lab, wds in (("水", (2,)), ("月火木", (0, 1, 3))):
        g = [r for r in T if r["wd"] in wds and a <= r["d"].year <= b and r["d"] not in FOMCD and r["gap"] >= 0.5 and all(k in r for k in ("s-1_1", "s-1_10", "th"))]
        cell[lab] = (len(g), st.mean([r["s-1_1"] for r in g]), st.stdev([r["s-1_1"] for r in g]) / math.sqrt(len(g)), st.median([r["s-1_1"] for r in g]), st.mean([r["th"] for r in g]), -sum(r["s-1_1"] for r in g) / sum(r["th"] for r in g), -sum(r["s-1_10"] for r in g) / sum(r["th"] for r in g), -st.median([r["s-1_1"] for r in g]) / st.median([r["th"] for r in g]), -sum(r["b-1_1"] for r in g) / sum(r["th"] for r in g), -sum(r["a-1_1"] for r in g) / sum(r["th"] for r in g), st.mean([r["w-1"] for r in g]), st.mean([r["w1"] for r in g])) if len(g) > 1 else None
    w, o = cell["水"], cell["月火木"]
    if w and o: print("     %s: 水曜(n%d)平均 %+.2f(%.2f)・中央値 %+.2f pip、理屈 %.2f → 2 分で %.2f(中央値どうし %.2f。買値だけ %.2f・売値だけ %.2f、売り買いの幅 %.2f → %.2f pip)・10 分後まで %.2f | 月火木(n%d)平均 %+.2f(%.2f)・中央値 %+.2f、理屈 %.2f → 2 分で %.2f・10 分後まで %.2f | 水曜 ÷ 月火木(平均)%.2f・(中央値)%.2f" % (
        nm, w[0], w[1], w[2], w[3], w[4], w[5], w[7], w[8], w[9], w[10], w[11], w[6], o[0], o[1], o[2], o[3], o[4], o[5], o[6], w[1] / o[1], w[3] / o[3]))
g = [r for r in G if "h-60" in r and "h60" in r and "s0_1" in r]
print("     門の中の水曜(n%d)の 1 分の動きの中央値: 07:00 の足 %+.2f pip / 1 時間前の同じ 1 分 %+.2f / 1 時間後 %+.2f" % (len(g), st.median([r["s0_1"] for r in g]), st.median([r["h-60"] for r in g]), st.median([r["h60"] for r in g])))
same = [r["d"] for r in T if r["wd"] == 2 and r["d"] in FOMCD and r["R"].hour == 18 and dt.datetime(r["d"].year, r["d"].month, r["d"].day, 14, 0, tzinfo=NY).astimezone(U).hour == 18 and r["d"].year >= 2013]
print("     FOMC の声明(14:00 NY)がウェリントン 07:00 と同じ 1 分に重なる水曜(2013 年以降): %d 日、うち門の中 %d 日(%s)" % (len(same), sum(d in {r["d"] for r in GATE} for d in same), " ".join(map(str, same))))
print("A11 後から見た時刻(合否にも提案にも使わない。見たことの記録。主 = 0.5 pip 不利 / 厳しい側):")
def form(days, eo, jo):
    w, sx = [], []
    for r in days:
        e, j = bar(r["R"] + eo * M1), first(r["R"] + jo * M1)
        if e and j: w.append((mid(j) - mid(e)) * 100 < -0.5 - 1e-9); sx.append(j[1] < e[0])
    return "%s / %s" % (f(w), f(sx))
g61 = [r for r in GATE if r["d"] >= D(2024, 8, 1)]; new = [r for r in W if r["d"] >= D(2025, 12, 1)]
print("     門の開いていた 2024-08〜2025-11 の水曜: 登録の形(1 分前 → 5 分後)%s | 10 分前 → 10 分後 %s | 1 分前 → 10 分後 %s" % (form(g61, -1, 5), form(g61, -10, 10), form(g61, -1, 10)))
print("     直近(2025-12〜2026-12、門の外)の水曜、建て 1 分前で判定を動かす: " + " / ".join("%d 分後 %s" % (k, form(new, -1, k)) for k in (3, 4, 5, 6, 7, 8, 9, 10)) + " | 10 分前 → 10 分後 %s" % form(new, -10, 10))
print("     10 分前 → 10 分後の形を、門の中の水曜でほかの時期にも当てる: 全部 %s(登録の形は %s)| 2012〜2016 %s | 2022-06〜2023-02 %s | 2023-03〜2024-07 %s | 2024-08〜2025-11 %s" % (
    form(GATE, -10, 10), form(GATE, -1, 5), form([r for r in GATE if r["d"].year <= 2016], -10, 10), form([r for r in GATE if D(2022, 6, 1) <= r["d"] <= D(2023, 2, 28)], -10, 10), form([r for r in GATE if D(2023, 3, 1) <= r["d"] <= D(2024, 7, 31)], -10, 10), form(g61, -10, 10)))
print("A12 07:00 の 1 分の動き(水曜、中値の中央値 pip)を、金利差の帯 × 時期で(Q214 の (7) で帯 1.0〜2.0 と 2.0〜3.0 が逆転している中身):")
ER = (("2012〜16", 2012, 2016), ("2017〜21", 2017, 2021), ("2022〜25", 2022, 2025), ("2026", 2026, 2026))
for lo_, hi_ in ((-9, 1.0), (1.0, 2.0), (2.0, 3.0), (3.0, 4.5), (4.5, 99)):
    g = [r for r in W if lo_ <= r["gap"] < hi_ and "s0_1" in r]
    print("     金利差 %s〜%s: 全部 %+.2f(n%d)| " % (lo_ if lo_ > -9 else "", hi_ if hi_ < 99 else "", st.median([r["s0_1"] for r in g]), len(g)) + " / ".join("%s %+.2f(n%d)" % (en, st.median(v), len(v)) for en, v in ((en, [r["s0_1"] for r in g if a <= r["d"].year <= b]) for en, a, b in ER) if v))
g = [r for r in W if 2.0 <= r["gap"] < 3.0 and "s0_1" in r and r["d"].year > 2016]; h = [r for r in W if 1.0 <= r["gap"] < 2.0 and "s0_1" in r and r["d"].year > 2016]
print("     2012〜2016 年を除くと: 帯 1.0〜2.0 %+.2f(n%d)/ 帯 2.0〜3.0 %+.2f(n%d)" % (st.median([r["s0_1"] for r in h]), len(h), st.median([r["s0_1"] for r in g]), len(g)))
print("     曜日ごと(1 分の動きの中央値): " + " | ".join("%s: " % en + " / ".join("%s %+.2f" % (WD[k], st.median([r["s0_1"] for r in T if r["wd"] == k and a <= r["d"].year <= b and "s0_1" in r])) for k in range(5)) for en, a, b in (("2012〜13", 2012, 2013), ("2014〜16", 2014, 2016))))

# ======================================================================================================
print("\n================ B. スポ末の仲値(Q216〜Q219 の補足)================")
BE, H = 1 / 1.85, D(2021, 11, 30)
def px(p, d, hm):
    k = d.strftime("%m/%d/%Y") + " " + hm
    if p in ("CHFJPY", "CADJPY"):
        u = X["USDJPY"].get(k); c = X["USD" + p[:3]].get(k); return u / c if u and c else None
    return X[p].get(k)
def nth(y, m, wd, n): a = D(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (n - 1))
def us_hol(d):   # Q216 と同じ
    y = d.year; s = {nth(y, 1, 0, 3), nth(y, 2, 0, 3), nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)}; m = D(y, 5, 31); s.add(m - dt.timedelta(days=m.weekday()))
    for mm, dd in ((1, 1), (7, 4), (11, 11), (12, 25)) + (((6, 19),) if y >= 2021 else ()):
        x = D(y, mm, dd); s.add(x + dt.timedelta(days=1) if x.weekday() == 6 else x)
    return d in s
both = lambda d: L.is_bizday(d) and not us_hol(d)
def nxt(d, ok):
    d += dt.timedelta(days=1)
    while not ok(d): d += dt.timedelta(days=1)
    return d
def month_last(y, m):
    d = D(y, m, calendar.monthrange(y, m)[1])
    while not both(d): d -= dt.timedelta(days=1)
    return d
spot_reg = lambda d: nxt(nxt(d, both), both)            # 登録の数え方: 2 日とも「日本・米国の両方が営業」
spot_mkt = lambda d: nxt(nxt(d, L.is_bizday), both)     # USDJPY の直物の数え方: 翌営業日は東京だけ、受け渡し日は東京・NY とも営業(クロス円は欧州などの休みでも動くので、5 通貨に当てるのは近似)
def targets(spot):
    s = set()
    for y in range(2012, 2027):
        for m in range(1, 13):
            ml = month_last(y, m)
            for d in (ml - dt.timedelta(days=k) for k in range(1, 12)):
                if L.is_bizday(d) and spot(d) == ml: s.add(d)
    return s
ALLD = []; d = D(2012, 1, 4)
while d <= D(2026, 12, 18):
    if L.is_bizday(d): ALLD.append(d)
    d += dt.timedelta(days=1)
def trades(days, a="00:55", b="01:05", curs=CUR):
    out = []
    for d in days:
        for p in curs:
            e, j = px(p, d, a), px(p, d, b)
            if e and j: out.append((d, p, (j - e) * (10000 if p == "EURUSD" else 100)))
    return out
hi = lambda r, a=0.0: r[2] > a + 1e-9
lo = lambda r, a=0.0: r[2] < -a - 1e-9
def dayrate(tr, w):
    g = collections.defaultdict(list)
    for r in tr: g[r[0]].append(w(r))
    return {d: sum(v) / len(v) for d, v in g.items()}
def dz(v):
    m = st.mean(v); return m, (m - BE) / (st.stdev(v) / math.sqrt(len(v)))
def dline(tr, w=hi):
    v = list(dayrate(tr, w).values()); m, zz = dz(v); return "%s、日単位 %.1f%%(%d 日)z %+.2f" % (f([w(r) for r in tr]), 100 * m, len(v), zz)
def diffz(t1, t2, w=hi):
    a, b = list(dayrate(t1, w).values()), list(dayrate(t2, w).values()); return 100 * (st.mean(a) - st.mean(b)), (st.mean(a) - st.mean(b)) / math.sqrt(st.variance(a) / len(a) + st.variance(b) / len(b))
TR = targets(spot_reg); TG = {d for d in TR if L.is_gotobi(d)}; TGT = sorted(TR - TG)
TT = trades(TGT); got = {r[0] for r in TT}; lost = [d for d in TGT if d not in got]; past = [d for d in lost if d <= D(2026, 12, 18)]
print("B1 該当日 %d 日のうち値のある日 %d、無い日 %d: %s" % (len(TGT), len(got), len(lost), " ".join(map(str, lost))))
dec = [r for r in TT if r[0].month == 12]
print("   データの期間の中で値の無い %d 日のうち、12 月 26 日が %d 日。値のある 12 月の該当日(%d 日: %s)の HIGH %s" % (len(past), sum(d.month == 12 and d.day == 26 for d in past), len({r[0] for r in dec}), " ".join(str(d) for d in sorted({r[0] for r in dec})), f([hi(r) for r in dec])))
OTH = [d for d in ALLD if not L.is_gotobi(d) and d not in TR]   # ゴトー日でもスポ末でもない営業日(3・1 営業日前も含む)
ld = [d for d in OTH if d.month == 12 and 21 <= d.day <= 30]; print("   12 月 21〜30 日の、ゴトー日でもスポ末でもない日の HIGH: %s(%d 日)" % (f([hi(r) for r in trades(ld)]), len({r[0] for r in trades(ld)})))
v0 = list(dayrate(TT, hi).values()); w0 = sum(hi(r) for r in TT); n0 = len(TT)
for lab, k in (("全部 5 勝", 5), ("全部 0 勝", 0)):
    m, zz = dz(v0 + [k / 5] * len(past)); print("B2 値の無い %d 日が%sだった場合: HIGH %.1f%%(%d/%d)、日単位の z %+.2f" % (len(past), lab, 100 * (w0 + k * len(past)) / (n0 + 5 * len(past)), w0 + k * len(past), n0 + 5 * len(past), zz))
n26 = sum(d.month == 12 and d.day == 26 for d in past); rdec = sum(hi(r) for r in dec) / len(dec)   # 値のある 12 月の該当日の HIGH の割合を、欠けた 12 月 26 日(1 日 5 本)に当てる
m, zz = dz(v0 + [rdec] * n26); print("   12 月 26 日の %d 日が、値のある 12 月の該当日と同じ割合だった場合: HIGH %.1f%%(%.0f/%d)、z %+.2f" % (n26, 100 * (w0 + rdec * 5 * n26) / (n0 + 5 * n26), w0 + rdec * 5 * n26, n0 + 5 * n26, zz))
TM = targets(spot_mkt); TMT = sorted(d for d in TM if not L.is_gotobi(d)); MT = trades(TMT)
print("B3 USDJPY の直物の数え方(翌営業日は東京だけ・受け渡し日は東京と NY の両方が営業)を 5 通貨に当てた場合: 該当日 %d(値あり %d)。増える日 %s / 減る日 %s" % (len(TMT), len({r[0] for r in MT}), " ".join(map(str, sorted(set(TMT) - set(TGT)))), " ".join(map(str, sorted(set(TGT) - set(TMT))))))
print("     Q216(LOW)%s | Q217(HIGH)%s、前半 %s・後半 %s、0.5 pip 不利 %s" % (dline(MT, lo), dline(MT, hi), f([hi(r) for r in MT if r[0] <= H]), f([hi(r) for r in MT if r[0] > H]), f([hi(r, 0.5) for r in MT])))
ov_reg = sorted(TG); ov_mkt = sorted(d for d in TM if L.is_gotobi(d))
print("     ゴトー日と重なる日の LOW: 登録の数え方 %d 日 %s / USDJPY の数え方 %d 日 %s | ほかの 25 日型のゴトー日 %s" % (len(ov_reg), f([lo(r) for r in trades(ov_reg)]), len(ov_mkt), f([lo(r) for r in trades(ov_mkt)]), f([lo(r) for r in trades([d for d in ALLD if L.is_gotobi(d) and L.gotobi_kind(d) == "25" and d not in TR])])))
OT = trades(OTH)
for a in ("00:54", "00:56", "00:57"):
    t = trades(TGT, a); print("B4 建てを %s UTC(%s JST)にした場合の HIGH: %s、後半 %s、0.5 pip 不利 %s" % (a, "09" + a[2:], dline(t), f([hi(r) for r in t if r[0] > H]), f([hi(r, 0.5) for r in t])))
print("     重なる日(%d 日)の LOW: 09:55 建て %s / 09:56 建て %s" % (len(ov_reg), f([lo(r) for r in trades(ov_reg)]), f([lo(r) for r in trades(ov_reg, "00:56")])))
for a, b in (("00:55", "00:56"), ("00:56", "01:00"), ("01:00", "01:05")):
    t1, t2 = trades(TGT, a, b), trades(OTH, a, b); dfp, dfz = diffz(t1, t2); print("B5 %s→%s UTC の上げ(日単位): スポ末 %.1f%% / ゴトー日・スポ末以外の営業日 %.1f%%、差 %+.1fpt(z %+.2f)" % (a, b, 100 * st.mean(dayrate(t1, hi).values()), 100 * st.mean(dayrate(t2, hi).values()), dfp, dfz))
print("B6 通貨ごとの HIGH(スポ末 / ゴトー日・スポ末以外の営業日 / 差と z。比べる相手は 3・1 営業日前も含むので、計算プログラムの「ほかの平日」より広い):")
for p in CUR + ("EURUSD",):
    t1, t2 = trades(TGT, curs=(p,)), trades(OTH, curs=(p,)); dfp, dfz = diffz(t1, t2); print("     %s: %s / %s / %+.1fpt(z %+.2f)%s" % (p, f([hi(r) for r in t1]), f([hi(r) for r in t2]), dfp, dfz, "(実データ。上の 5 通貨には入れていない)" if p == "EURUSD" else ""))
print("B7 月ごとの HIGH(スポ末): " + " / ".join("%d 月 %s(%d 日)" % (m, f([hi(r) for r in TT if r[0].month == m]), len({r[0] for r in TT if r[0].month == m})) for m in range(1, 13)))
print("     12 月を除く: %s" % dline([r for r in TT if r[0].month != 12]))
def kb(k):   # その日から「日米とも営業の日」を k 日進むと、その月の最終営業日になる日(k = 2 がスポ末)
    out = []
    for d in ALLD:
        x = d
        for _ in range(k): x = nxt(x, both)
        if x == month_last(x.year, x.month) and not L.is_gotobi(d): out.append(d)
    return out
print("B8 月末の何営業日前か(その日 + k 営業日 = 月の最終営業日。ゴトー日を除く)ごとの HIGH(日単位): " + " / ".join("%d 営業日前 %.1f%%(%d 日)" % (k, 100 * st.mean(v.values()), len(v)) for k, v in ((k, dayrate(trades(kb(k)), hi)) for k in (1, 2, 3, 4))))
yr = collections.defaultdict(list)
for r in OT: yr[r[0].year].append(hi(r))
print("B9 ゴトー日・スポ末以外の営業日の HIGH(年ごと): " + " ".join("%d:%.1f%%" % (y, 100 * sum(v) / len(v)) for y, v in sorted(yr.items())))
h2 = [r for r in TT if r[0] > H]; print("B10 後半だけ(2021-12〜): %s | 2026 年を除く後半: %s" % (dline(h2), dline([r for r in h2 if r[0].year != 2026])))
NG = [d for d in ALLD if not L.is_gotobi(d)]; print("B11 Q216 の比べる相手を文面どおり「ゴトー日以外の全部の営業日」にした場合の LOW: %s(計算プログラムの「ほかの平日」は該当日と 3・1 営業日前を除いた残り)" % f([lo(r) for r in trades(NG)]))
bad = [D(2013, 8, 12), D(2014, 8, 11), D(2015, 8, 11), D(2021, 8, 10)]
print("B12 本番の暦が休業日と数えている日(実際は営業日): " + " ".join("%s(営業日の判定 %s)" % (d, L.is_bizday(d)) for d in bad) + " | 2021-08-06 をゴトー日と数えているか: %s(正しくは 2021-08-10)" % L.is_gotobi(D(2021, 8, 6)))

# ======================================================================================================
print("\n================ C. データの穴(平日なのに足が 1 本も無い期間)================")
def holes(keys):
    have = {D(int(k[6:10]), int(k[:2]), int(k[3:5])) for k in keys}; out = []; d = D(2012, 1, 3); run = []
    while d <= D(2026, 12, 18):
        if d.weekday() < 5:
            if d not in have: run.append(d)
            else:
                if run: out.append(run)
                run = []
        d += dt.timedelta(days=1)
    if run: out.append(run)
    return out
fmt = lambda h: str(h[0]) if len(h) == 1 else "%s〜%s" % (h[0], str(h[-1])[5:])
for nm, keys in (("NZDJPY(13〜21 時 UTC)", [k for k in N if 13 <= int(k[11:13]) <= 21]), ("USDJPY(00:30〜01:10 UTC)", X["USDJPY"])):
    hs = holes(keys); sh = [h for h in hs if len(h) < 3]; BIG = [(h[0], h[-1]) for h in hs if len(h) >= 3]   # 最後に回る USDJPY の穴を、下の「月末まわりの欠け」で使う
    print("  %s: 3 営業日以上つづく穴 = %s | 1〜2 日の欠け %d 件・%d 日(%s)" % (nm, " / ".join("%s〜%s(%d 日)" % (h[0], h[-1], len(h)) for h in hs if len(h) >= 3), len(sh), sum(len(h) for h in sh), " ".join(fmt(h) for h in sh)))
inhole = lambda d: any(a <= d <= b for a, b in BIG)
d26 = [y for y in range(2012, 2026) if D(y, 12, 26).weekday() < 5 and D(y, 12, 26).strftime("%m/%d/%Y") + " 00:55" in X["USDJPY"]]
print("  12 月 26 日(平日の年)に 00:55 UTC の USDJPY の足がある年: %s" % (" ".join(map(str, d26)) or "なし"))

missd = lambda d: not (px("USDJPY", d, "00:55") and px("USDJPY", d, "01:05")); bym = collections.defaultdict(list)
for d in ALLD: bym[(d.year, d.month)].append(d)
l3 = {d for v in bym.values() for d in v[-3:]}; fm = lambda v: "%.1f%%(%d/%d)" % (100 * sum(map(missd, v)) / len(v), sum(map(missd, v)), len(v))
print("  日本の営業日(%s〜%s)のうち、USDJPY の 09:55 か 10:05 JST の足が無い日: 全部 %s(うち上の 6 つの穴の中 %d 日・外 %d 日)| 1〜11 月: 月の最後の 3 営業日 %s / ほかの日 %s(うち上の 6 つの穴の外は %d 日 / %d 日)| 12 月: 24〜30 日 %s / ほかの日 %s(うち穴の外は %d 日 / %d 日)" % (
    ALLD[0], ALLD[-1], fm(ALLD), sum(missd(d) and inhole(d) for d in ALLD), sum(missd(d) and not inhole(d) for d in ALLD), fm([d for d in ALLD if d.month != 12 and d in l3]), fm([d for d in ALLD if d.month != 12 and d not in l3]),
    sum(missd(d) and not inhole(d) for d in ALLD if d.month != 12 and d in l3), sum(missd(d) and not inhole(d) for d in ALLD if d.month != 12 and d not in l3),
    fm([d for d in ALLD if d.month == 12 and 24 <= d.day <= 30]), fm([d for d in ALLD if d.month == 12 and not 24 <= d.day <= 30]),
    sum(missd(d) and not inhole(d) for d in ALLD if d.month == 12 and 24 <= d.day <= 30), sum(missd(d) and not inhole(d) for d in ALLD if d.month == 12 and not 24 <= d.day <= 30)))

print("C2 週ごとのファイルの点検(全部の通貨。無 = ファイルが無い / 空 = 行が無い・開けない / 途中 = 途中で切れている / 少 = 1,000 行未満か、その週のほかの通貨の半分未満)。全部の通貨で正常な週は出さない:")
FILES = {}
for fo, ok in ((F0, lambda y: y < 2016), (F1, lambda y: y >= 2016)):   # 2016 年は 2 つの場所に同じものがあるので新しいほうだけ見る
    for fn in glob.glob(f"{fo}/*_*_*.csv.gz"):
        pp, y, w = os.path.basename(fn)[:-7].split("_")
        if ok(int(y)): FILES[(pp, int(y), int(w))] = fn
PAIRS = sorted({k[0] for k in FILES}); WK = {(y, w) for _, y, w in FILES}
EXP = set()
for y in sorted({y for y, w in WK}):
    ws = [w for yy, w in WK if yy == y]; EXP |= {(y, w) for w in range(min(ws), max(ws) + 1)}   # どの通貨にも無い週も数に入れる
def nrows(fn):   # (行数, 状態)
    n = 0
    try:
        with gzip.open(fn, "rt") as fh:
            for ln in fh:
                if ln[:2].isdigit(): n += 1
    except EOFError: return n, "途中"
    except Exception: return n, "空"
    return n, "空" if n == 0 else "少" if n < 1000 else "有"
def head_ok(fn):
    try:
        with gzip.open(fn, "rt") as fh: fh.readline(); return True
    except Exception: return False
sus = {yw for yw in EXP if any((pp,) + yw not in FILES or os.path.getsize(FILES[(pp,) + yw]) < 30000 or not head_ok(FILES[(pp,) + yw]) for pp in PAIRS)}
rows = []
for yw in sorted(sus):
    stt = collections.defaultdict(list); cnt = {pp: nrows(FILES[(pp,) + yw]) if (pp,) + yw in FILES else None for pp in PAIRS}
    medn = st.median([c[0] for c in cnt.values() if c and c[1] == "有"] or [0])
    for pp in PAIRS:
        c = cnt[pp]; stt["無" if c is None else "少" if c[1] == "有" and c[0] < medn / 2 else c[1]].append(pp)
    note = "(年明けの足を別のファイルにしている通貨だけにある番号。「無」の通貨の年明けの足は、あれば前の年の最後の番号のファイルに入っている。穴かどうかは、前の年の最後の番号の行で見る)" if yw[1] == 1 and len(stt["無"]) > len(PAIRS) / 2 else ""
    if set(k for k, v in stt.items() if v) != {"有"}: rows.append((yw, " / ".join("%s %d%s" % (k, len(v), "" if len(v) > 13 else "(" + " ".join(v) + ")") for k, v in sorted(stt.items(), key=lambda kv: -len(kv[1])) if v) + note))
i = 0
while i < len(rows):   # 同じ中身がつづく週はまとめる
    j = i
    while j + 1 < len(rows) and rows[j + 1][1] == rows[i][1] and rows[j + 1][0] == (rows[j][0][0], rows[j][0][1] + 1): j += 1
    print("  %d_%d%s: %s" % (rows[i][0][0], rows[i][0][1], "〜%d" % rows[j][0][1] if j > i else "", rows[i][1])); i = j + 1
last = collections.defaultdict(list)
for pp in PAIRS:
    y, w = max((y, w) for q, y, w in FILES if q == pp); t = None
    try:
        with gzip.open(FILES[(pp, y, w)], "rt") as fh:
            for ln in fh:
                if ln[:2].isdigit(): t = ln[:10]
    except Exception: pass
    last["%s-%s-%s" % (t[6:10], t[:2], t[3:5]) if t else "読めない"].append(pp)
print("  通貨 %d。手元のデータの終わり: %s" % (len(PAIRS), " / ".join("%s = %d 通貨(%s)" % (k, len(v), " ".join(v)) for k, v in sorted(last.items()))))

#!/usr/bin/env python3
"""追補454: Q231 の形「b + u」(ザオプションを b 倍 + Deriv を 1 本 u ドル)を、別の数え方でもう一度並べる。診断だけで、発注・設定には触らない。金額は出さない(比と割合だけ)。
経路・くじ・2 つの決まり(半分・止める線)は、登録したプログラム q231_two_broker_patterns.py の前半をそのまま使う(種も同じ。だから同じ形なら、追補418 と同じ割合になる)。
足した数え方:
 (1) 予算を超えて減る年を、「その年にいちばん増えた所」からと「年の始めの額」からの 2 通りで数える。
 (2) 勝率 −8pt の世界を足す(追補418 と同じ。実際の口座の 61 本目までの勝率が、そのまま続いた時の目安)。
 (3) Deriv が 1 年のうちに止める線に当たる割合。
 (4) --thin 仲値:0.667 --seed 1 = 仲値の賭けを無作為にその割合だけ残す(業者に断られる分)。--thin 全部:0.55 なら、ザオプションの全部の脚。--holiday = 業者の年末の休み(12/23〜1/1)のザオプションの賭けを外す。
 (5) --deriv all = Deriv の 7 本を、幅の広い夜も入れて数え直す(いまのプログラムと同じ)。--deriv summer = 米国の夏は EJ02・EJ04・UJ05 を休む。どちらも、まず幅の広い夜を除いて数え、元の一覧と何本同じかを出す。
 (6) 形の後ろに「 線0.85」と書くと、ザオプションにも止める線(自分の最高値から、予算のその倍だけ減ったら、翌日からその年の終わりまで止める)を足す。例「1.664 + 28 線0.85」。今の発注プログラムに、この線は無い。
使い方: python3 -I -B q231_more_views.py <賭けの一覧の CSV(非公開)> "1.00 + 0,1.00 + 10,…" [--thin 仲値:割合 | --thin 全部:割合] [--seed 種] [--holiday] [--deriv all|summer <q292_old_years.py の 5 つの引数>]
 形の中に「1.00 + 0」を必ず入れる(利益の比は、同じ世界のこの形を 1 とする)。約 1 分。"""
import sys, os, re, csv, random, tempfile, collections, datetime as dt
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); A = sys.argv[1:]
opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d
if len(A) < 2 or "1.00 + 0" not in A[1].split(","): sys.exit(__doc__)
ROWS = list(csv.DictReader(open(A[0], encoding="utf-8-sig"))); FORMS = A[1].split(",")
total = lambda: sum(float(r["stake_yen"]) * (float(r["payout_minus_1"]) if r["win"] == "1" else -1) for r in ROWS if r["layer"] == "1"); before = total()
# ---------- 賭けの一覧を替える
if "--holiday" in A:
    n = len(ROWS); ROWS = [r for r in ROWS if not (r["layer"] == "1" and (r["date"][5:] >= "12-23" or r["date"][5:] == "01-01"))]; print("年末の休みで外した賭け", n - len(ROWS))
if "--thin" in A:
    who, keep = opt("--thin").split(":"); assert who in ("仲値", "全部"); g, keep = random.Random(int(opt("--seed", "1"))), float(keep); hit = lambda r: r["layer"] == "1" and (who == "全部" or r["group"] == "仲値")
    n = sum(map(hit, ROWS)); ROWS = [r for r in ROWS if not hit(r) or g.random() < keep]; print("間引いた脚 = %s: %d 本 → %d 本" % (who, n, sum(map(hit, ROWS))))
if "--holiday" in A or "--thin" in A: print("ザオプションの利益の合計(1.00、半分の決まりなし)は、元の一覧の %.2f 倍" % (total() / before))
if "--deriv" in A:
    i = A.index("--deriv"); how = A[i + 1]; assert how in ("all", "summer"); p = os.path.join(HERE, "q292_old_years.py"); src = open(p, encoding="utf-8").read(); keepargv, sys.argv = sys.argv, ["x"] + A[i + 2:i + 7]
    N = {"__file__": p, "__name__": "q292"}; exec(compile(src[:src.index("def rate(S, b, tie)")], p, "exec"), N); sys.argv = keepargv
    P, d0, d1 = N["Prices"](True), dt.date(2012, 1, 2), dt.date(2026, 8, 28); old = [r for r in ROWS if r["layer"] == "2"]; pay = {r["group"]: r["payout_minus_1"] for r in old}
    count = lambda: [(g[6:], d, s > 0) for g, d, p, s, w, x in N["legs"](P, d0, d1, "元") if g.startswith("Deriv ")]
    a = collections.Counter((g, str(d), str(int(w))) for g, d, w in count()); b = collections.Counter((r["group"], r["date"], r["win"]) for r in old); print("幅の広い夜を除いた数え直し %d 本、元の一覧 %d 本、同じ %d 本" % (sum(a.values()), len(old), sum((a & b).values())))
    for p in P.w: P.w[p][:] = True
    new = [x for x in count() if not (how == "summer" and N["nydst"](x[1]) and x[0] in ("EJ02", "EJ04", "UJ05"))]; print("幅の広い夜も入れた Deriv %d 本(1 年に %.0f 本)、勝率 %.1f%%" % (len(new), len(new) / (((d1 - d0).days + 1) / 365.25), 100 * sum(w for _, _, w in new) / len(new)))
    ROWS = [r for r in ROWS if r["layer"] != "2"] + [{**old[0], "group": g, "date": str(d), "win": str(int(w)), "payout_minus_1": pay[g]} for g, d, w in new]
# ---------- 登録したプログラムの前半(一覧の読み取り・世界・経路・決まり)を使う
p = os.path.join(HERE, "q231_two_broker_patterns.py"); src = open(p, encoding="utf-8").read()
with tempfile.TemporaryDirectory() as t:
    f = os.path.join(t, "b.csv")
    with open(f, "w", encoding="utf-8", newline="") as h: w = csv.DictWriter(h, fieldnames=list(ROWS[0]), extrasaction="ignore"); w.writeheader(); w.writerows(ROWS)
    keepargv, sys.argv = sys.argv, ["x", f]; M = {"__file__": p, "__name__": "q231"}; exec(compile(src[:src.index("# ---------- 過去の経路")], p, "exec"), M); sys.argv = keepargv
low, L, WIN, B, STOP = M["low"], M["L"], M["WIN"], M["BUDGET"], M["STOP"]; BU = [tuple(float(x or 0) for x in re.fullmatch(r"([\d.]+) \+ ([\d.]+)(?: 線([\d.]+))?", f).groups()) for f in FORMS]; BASE = FORMS.index("1.00 + 0")
def cut(z, k):   # 線を超えた翌日から 0。k = 0 なら線は無い
    hit = low(z) > (k * B or np.inf); off = np.maximum.accumulate(hit); return np.where(np.vstack([np.zeros((1, z.shape[1]), bool), off[:-1]]), 0.0, z), off[-1]
q8 = np.zeros(len(L))
for m in (L == 1, L == 2): q8[m] = .08 / WIN[m].mean()
Q = M["Q"][:4] + [q8]; WORLDS = M["WORLDS"][:4] + ["−8pt"]; OUT = [[] for _ in Q]; HIT = [[] for _ in Q]
for s in range(M["NSEED"]):
    n = M["PATHS"]; bet, pos, u1, u2 = M["draw"](np.random.default_rng(M["SEED"] + s), n)
    for k, q in enumerate(Q):
        Y = M["daily"](bet, pos, WIN[bet] & ((u2 if k == 3 else u1) >= q[bet]), 364, n); E = M["stopped"](Y[2]); HIT[k].append((low(Y[2]).max(0) > STOP).mean()); r = []
        for b, u, c in BU: y, h = cut(M["halved"](Y[0] + b * Y[1], b), c); z = y + u * M["YEN"] * E; r.append((z.sum(0), low(z).max(0), np.maximum(0, -np.cumsum(z, 0).min(0)), h))
        OUT[k].append(np.array(r))
Z = [np.concatenate(o, 2) for o in OUT]; j = lambda f, w=1: " / ".join("%.*f" % (w, f(z)) for z in Z)
print("列の中の「/」の順 = " + " / ".join(WORLDS)); print("| 形 | 1 年の利益の中央(「1.00 + 0」を 1) | いちばん増えた所から予算を超えて減る年 % | 年の始めの額から予算を超えて減る年 % | 負けの年 % |\n|---|---|---|---|---|")
for i, nm in enumerate(FORMS): print("| %s | %s | %s | %s | %s |" % (nm, j(lambda z: np.median(z[i, 0]) / np.median(z[BASE, 0]), 2), j(lambda z: 100 * (z[i, 1] > B).mean()), j(lambda z: 100 * (z[i, 2] > B).mean()), j(lambda z: 100 * (z[i, 0] < 0).mean())))
for i, nm in enumerate(FORMS):
    if BU[i][2]: print("%s: ザオプションが 1 年のうちに止まる割合 %%: %s" % (nm, j(lambda z: 100 * z[i, 3].mean())))
print("Deriv が 1 年のうちに止める線(賭け金 %.1f 本ぶん)に当たる割合 %%: %s" % (STOP, " / ".join("%.1f" % (100 * np.mean(h)) for h in HIT)))

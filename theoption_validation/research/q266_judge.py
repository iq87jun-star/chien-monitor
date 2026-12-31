"""台帳 Q266 の (L)・(F) と、Q276 の (ア) = A・(イ) = B を数える。業者の短い商品の、この時刻の値を 1 つも見ないうちに書いた(2026-12-31)。
計算は 1 回だけ: L・F・A は 2027-02-26 の記録が届いた後、B は 2027-06-30 の後(それより前と 2 回目は、動かしても止まる。結果は once/ に残る)。

使い方:
  python3 -B q266_judge.py windows L|F|A|B > w.txt       Deriv の公開のティックを取る窓の一覧 → deriv/tick_fetch2.py w.txt <ティックの置き場> 6 (L と A は同じ窓。B は期間が長いだけなので、L の置き場に続けて取れる)
  python3 -B q266_judge.py L|F|A <記録の standby> <ティックの置き場> [--fxcm 表.npz] [--spx gspc_daily.json] [--trades 履歴.csv,…] [--go] [--final] [--try]
  python3 -B q266_judge.py B - <ティックの置き場> --fxcm 表.npz [--go] …
  --go が無い時は、本数と「数える材料がそろっているか」だけを出す(値・勝ち負けは出さない)。--go は、材料がそろっていなければ数えずに止まる(1 回だけの分は使わない)。
  --final は、材料がもうこれ以上そろわないと確かめた時だけ --go と一緒に付ける(ある分で数える)。--try は、作り物の記録での試し(「作り物.txt」を置いたフォルダーだけ)
  --fxcm = q239_build_table.py の表(A・B の向きに使う。無い分は Deriv のティックの同じ時刻の値。L では並べるだけの「大きい半分」に使う)。--spx = F の並べるだけの条件に使う S&P500。--trades = A の並べるだけの「反対向きになる回を外す」に使う本番・お試しの履歴

時刻 s の値: 業者 = 値に付いている時刻が s 以前で一番新しいもの(5 秒より古ければ数えない。同じ通貨の契約の値は 1 つにまとめる)。公開 = Deriv のティックの、s 以前の一番新しいもの(20 秒より古ければ数えない)。
1 回ごとの、買った向きの動き(pip)の「業者 − 公開」= G。勝ち = 0.1 pip 以上、買った向きへ動いた時だけ。G・勝率・一致は、買う時刻について平均して 1 通貨 × 1 日の値にしてから、全部を平均する(両方の値がある回だけ)。
(L) 買う時刻 = ロンドン 16:02:00・+3・+5・+10 秒。向き = 公開の値の 15:45:00 → 16:02:00 の逆(0.1 pip 以上)。30 秒・1 分・5 分。 (F) 買う時刻 = ゴトー日の 9:54:40〜9:54:52 の 1 秒ごと。下。30 秒・1 分・3 分(15 秒は並べるだけ)。
(A)(B) 買う時刻 = ロンドン 15:57:20・25・30。向き = 15:42 → 15:57 と同じ(0.1 pip 以上)。15 秒。NZDJPY は Deriv に無いので、数えるのは 6 通貨。
合格の線: L・F = (a) G −0.1 pip 以上 (b) 勝率の差 L −3pt・F −5pt 以上 (c) 一致 30 秒 80%・1 分 85%・3 分と 5 分 90% 以上 (d) 倍率の真ん中 30 秒 1.90・ほか 1.85 以上。長さの 1 つだけが落ちた時は、その長さだけを使わない。
           A = (a) −0.05 pip (b) −2pt (c) 85% (d) どの通貨も 1.95 以上 (e) 1 秒ごとの動きの相関が、業者の遅れ 0〜1 秒で一番高い。 B = 1 日の値(勝ち − 分岐 の平均)の平均が + 2pt 以上・100 日以上。
"""
import bisect, collections, csv, datetime as dt, glob, json, os, statistics as st, sys
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import short_files as F
from short_files import UTC, num, when
from q257_judge import deriv, quotes
D = dt.date; LDN, JST = ZoneInfo("Europe/London"), ZoneInfo("Asia/Tokyo"); DAY = dt.timedelta(days=1)
SIX = ("USDJPY", "EURJPY", "GBPJPY", "EURUSD", "AUDUSD", "AUDJPY"); SEVEN = SIX + ("NZDJPY",); YEN = SIX[:3]
FIX = [D(2027, m, d) for m, d in ((1, 5), (1, 8), (1, 15), (1, 20), (1, 25), (1, 29), (2, 5), (2, 10), (2, 15), (2, 19), (2, 25), (2, 26))]   # ゴトー日(記録の窓が開く日)
END = [D(2027, 1, 29), D(2027, 2, 26), D(2027, 3, 31), D(2027, 4, 30), D(2027, 5, 31), D(2027, 6, 30)]   # ロンドンの月末の営業日
DUR = {15: ("15S",), 30: ("30S",), 60: ("1M", "60S"), 180: ("3M", "180S"), 300: ("5M", "300S")}; NAME = {15: "15 秒", 30: "30 秒", 60: "1 分", 180: "3 分", 300: "5 分"}
SPEC = {"L": dict(pairs=SIX, off=(0, 3, 5, 10), lens=(30, 60, 300), more=(), g=-.1, w=-3., pay={30: 1.90, 60: 1.85, 300: 1.85}, need=150, win="ldn", last=D(2027, 2, 26), first=D(2027, 2, 27), name="q266_L"),
        "F": dict(pairs=YEN, off=tuple(range(-20, -7)), lens=(30, 60, 180), more=(15,), g=-.1, w=-5., pay={30: 1.90, 60: 1.85, 180: 1.85}, need=24, win="fix", last=D(2027, 2, 26), first=D(2027, 2, 27), name="q266_F"),
        "A": dict(pairs=SIX, off=(20, 25, 30), lens=(15,), more=(), g=-.05, w=-2., pay={15: 1.95}, need=150, win="ldn", last=D(2027, 2, 26), first=D(2027, 2, 27), name="q276_A"),
        "B": dict(pairs=SIX, off=(20, 25, 30), lens=(15,), more=(), need=100, win="ldn", last=D(2027, 6, 30), first=D(2027, 7, 1), name="q276_B")}
AGREE = {15: .85, 30: .80, 60: .85, 180: .90, 300: .90}
def days(k):
    if k == "F": return FIX
    d = D(2027, 1, 4) if k == "B" else D(2027, 1, 5); r = []
    while d <= SPEC[k]["last"]: d.weekday() < 5 and r.append(d); d += DAY
    return r
def base(k, d):
    """その日の基準の時刻(UTC の秒)。L = ロンドン 16:02:00、F = 日本 9:55:00、A・B = ロンドン 15:57:00"""
    h, m, z = {"L": (16, 2, LDN), "F": (9, 55, JST)}.get(k, (15, 57, LDN)); return int(dt.datetime(d.year, d.month, d.day, h, m, tzinfo=z).timestamp())
def windows(k):
    for d in days(k):
        b = base("F" if k == "F" else "A", d); lo, hi = (b - 50, b + 245) if k == "F" else (b - 930, b + 720)
        for p in SPEC[k]["pairs"]: print(f"frx{p} {lo} {hi}")
def unit(p): return .01 if p.endswith("JPY") else .0001
def val(q, p, s, old):
    """時刻 s 以前で一番新しい値。old 秒より古ければ None"""
    ts, vs = q.get(p, ((), ())); i = bisect.bisect_right(ts, s) - 1; return vs[i] if i >= 0 and s - ts[i] <= old else None
def broker(root, k, d):
    """{通貨: ([値に付いている時刻(秒)], [値])}"""
    if k == "F": return {p: ([t.timestamp() for t in a], b) for p, (a, b) in quotes(root, d.isoformat(), "fix").items()}
    j = dt.datetime.fromtimestamp(base("L", d), JST).date(); q = collections.defaultdict(dict)   # ファイルの日付は日本の日付
    for r in F.both(root, f"short_ticks_demo_{j:%Y%m%d}_ldn"):
        t, v = when(r["rate_at"]), num(r["rate"])
        if t and v: q[r["asset"]][t.timestamp()] = v
    return {p: (sorted(z), [z[t] for t in sorted(z)]) for p, z in q.items()}
def move(q, p, s, n, side, old):
    a, b = val(q, p, s, old), val(q, p, s + n, old); return None if a is None or b is None else round(side * (b - a) / unit(p), 6)
win = lambda x: x >= .1 - 1e-6
class Table:
    """q239_build_table.py の表。1 分ごとの始値(足が無い分は、10 分以内の前の足の終値)。値は 買値 + 売値 の整数(20 = 1 pip)"""
    def __init__(s, path):
        import numpy as np
        s.np = np; z = np.load(path); s.t0 = int(z["t0"]); s.v = {}
        for p in SEVEN:
            if p + "_o" not in z: continue
            o, c = z[p + "_o"], z[p + "_c"]; has = o >= 0; i = np.arange(len(o)); last = np.maximum.accumulate(np.where(has, i, -10**9)); prev = np.r_[-10**9, last[:-1]]; v = np.where(has, o, -1).astype(np.int64); m = ~has & (i - prev <= 10); v[m] = c[prev[m]]; s.v[p] = v
    def at(s, p, sec): i = sec // 60 - s.t0; v = s.v.get(p); return int(v[i]) if v is not None and 0 <= i < len(v) and v[i] >= 0 else None
def side(k, d, p, K, T):
    """買う向き(1 = 上、−1 = 下、0 = 動いていないので数えない、None = 値が無い)と、向きの出どころ"""
    if k == "F": return -1, "決まり"
    b = base(k, d); lo, hi = (b - 1020, b) if k == "L" else (b - 900, b)
    if k != "L" and T:
        x, y = T.at(p, lo), T.at(p, hi)
        if None not in (x, y): return (0 if abs(y - x) < 2 else 1 if y > x else -1), "FXCM"
    x, y = val(K, p, lo, 20), val(K, p, hi, 20)
    if None in (x, y): return None, "無い"
    m = round((y - x) / unit(p), 6); return (0 if not win(abs(m)) else (1 if m > 0 else -1) * (-1 if k == "L" else 1)), "Deriv"
def rows(k, Q, K, T, lens, offs, pairs):
    """{長さ: {(通貨, 日): [(業者の動き, 公開の動き, 買う時刻, 向き)]}}。片方だけの回も残す"""
    o = {n: collections.defaultdict(list) for n in lens}; src = collections.Counter()
    for d in days(k):
        for p in pairs:
            g, w = side(k, d, p, K, T); src[w if g else "動いていない" if g == 0 else "向きの値が無い"] += 1
            if not g: continue
            for n in lens:
                for x in offs: s = base(k, d) + x; o[n][(p, d)].append((move(Q.get(d, {}), p, s, n, g, 5), move(K, p, s, n, g, 20), x, g))
    return o, src
def pairs_of(R):
    """両方の値がある回だけで、1 通貨 × 1 日の (G, 業者の勝率, 公開の勝率, 一致, 回数)"""
    o = {}
    for k, z in R.items():
        z = [(a, b) for a, b, *_ in z if None not in (a, b)]
        if z: o[k] = (st.mean(a - b for a, b in z), st.mean(win(a) for a, _ in z), st.mean(win(b) for _, b in z), st.mean(win(a) == win(b) for a, b in z), len(z))
    return o
def payouts(root, wnd, last, prs):
    """{(長さ, 通貨): [素の上下の倍率]}。その形の通貨だけ(一覧には暗号資産も入っている)"""
    P = collections.defaultdict(list)
    for f in sorted({os.path.basename(f)[:-4].removesuffix("_b") for f in glob.glob(os.path.join(root, f"short_payouts_demo_*_{wnd}*.csv"))}):
        for r in F.both(root, f):
            if r["type"] == "HIGHLOW" and r["asset"] in prs and when(r["day"]) and when(r["day"]).date() <= last + DAY: P[(r["dur"], r["asset"])] += [v for v in (num(r["payout_high"]), num(r["payout_low"])) if v]
    return P
def pay_of(P, n, p=None): z = [v for (d, a), x in P.items() if d in DUR[n] and (p is None or a == p) for v in x]; return st.median(z) if z else None
def lag(Q, K, prs):
    """1 秒ごとの動き(ロンドン 15:57:01〜15:58:30)の相関。{業者の遅れ(秒): 相関}"""
    X = collections.defaultdict(lambda: ([], []))
    for d in days("A"):
        for p in prs:
            b = base("A", d); u = [val(K, p, b + i, 20) for i in range(0, 92)]; v = [val(Q.get(d, {}), p, b + i, 5) for i in range(0, 98)]
            for L in range(-3, 6):
                for i in range(4, 91):
                    z = (u[i - 1], u[i], v[i + L - 1], v[i + L])
                    if None not in z: X[L][0].append((z[1] - z[0]) / unit(p)); X[L][1].append((z[3] - z[2]) / unit(p))
    def corr(a, b):
        if len(a) < 3: return float("nan")
        m, n = st.fmean(a), st.fmean(b); s = sum((x - m) * (y - n) for x, y in zip(a, b)); t = (sum((x - m) ** 2 for x in a) * sum((y - n) ** 2 for y in b)) ** .5; return s / t if t else float("nan")
    return {L: corr(*X[L]) for L in sorted(X)}
def be(p, n): return 1 / {15: 2.05 if p == "USDJPY" else 2., 30: 2. if p == "USDJPY" else 1.95, 60: 1.95 if p == "USDJPY" else 1.9}.get(n, 1.9)
def rate(z): z = [x for x in z if x is not None]; return f"{sum(map(win, z))}/{len(z)}" + (f" = {100 * sum(map(win, z)) / len(z):.1f}%" if z else "")
def main(k, root, ticks, go=False, final=False, fxcm=None, spx=None, trades=None, start=lambda: None):
    S = SPEC[k]; K = deriv(ticks); T = Table(fxcm) if fxcm else None; Q = {} if k == "B" else {d: broker(root, k, d) for d in days(k)}; R, src = rows(k, Q, K, T, S["lens"] + S["more"], S["off"], S["pairs"]); lack = []
    print(f"{S['name']}: 対象の日 {len(days(k))}・通貨 {len(S['pairs'])} / 向き: " + "・".join(f"{a} {n}" for a, n in sorted(src.items())))
    if k == "B":
        H = collections.defaultdict(list); [H[d].extend((win(b) - be(p, 15)) for _, b, *_ in z if b is not None) for (p, d), z in R[15].items()]; H = {d: v for d, v in H.items() if v}; miss = [str(d) for d in days(k) if not any(val(K, p, base(k, d) + 30, 20) is not None for p in S["pairs"])]
        if not T: lack.append("--fxcm の表が無い")
        elif src["Deriv"]: print(f"  FXCM に無くて Deriv で向きを決めた 通貨 × 日 {src['Deriv']}")
        if miss: lack.append(f"Deriv のティックが 1 つも無い日 {len(miss)}(" + "・".join(miss[:12]) + ")")
        if len(H) < S["need"]: lack.append(f"値のある日が {len(H)}(要る数 {S['need']})")
    else:
        C = {n: pairs_of(R[n]) for n in R}; P = payouts(root, S["win"], S["last"], S["pairs"]); print("  数えられる 通貨 × 日: " + "・".join(f"{NAME[n]} {len(C[n])}" for n in S["lens"]) + f"(要る数 {S['need']})")
        none = [d for d in days(k) if not Q[d]]; hole = sorted({(d, p) for d in days(k) if Q[d] for p in S["pairs"] if p not in Q[d]}); dry = sorted({(d, p) for d in days(k) if Q[d] for p in S["pairs"] if side(k, d, p, K, T)[0] is None or val(K, p, base(k, d) + S["off"][0], 20) is None})
        if none: print(f"  業者の値の記録が無い日 {len(none)}: " + "・".join(f"{d:%m/%d}" for d in none))
        if hole: print("  業者の値が無い 通貨 × 日: " + "・".join(f"{d:%m/%d} {p}" for d, p in hole[:20]))
        if S["last"] in none: lack.append("最後の日の記録が無い(フォルダーが違うか、まだ届いていない)")
        if dry: lack.append("Deriv のティックが無い所 " + "・".join(f"{d:%m/%d} {p}" for d, p in dry[:12]) + (f" ほか {len(dry) - 12}" if len(dry) > 12 else ""))
        lack += [f"倍率の記録が無い長さ {NAME[n]}" for n in S["lens"] if pay_of(P, n) is None] + [f"{NAME[n]} の 通貨 × 日が {len(C[n])}(要る数 {S['need']})" for n in S["lens"] if len(C[n]) < S["need"]]
        if k == "A" and not T: lack.append("--fxcm の表が無い(向きは FXCM の表から。無い分だけ Deriv)")
    if F.skipped(): print("  ★ 使えない行:", F.skipped())
    if lack: print("  ★ 材料がそろっていない: " + " / ".join(lack))
    if not go: return print(("" if lack else "そろっている。") + "値は出していない(--go を付けると数える。計算は 1 回だけ)")
    if lack and not final: sys.exit("数えない(1 回だけの分は使っていない)。材料をそろえてから。もうこれ以上そろわないと確かめた時だけ --final を付ける")
    start()
    if k == "B":
        v = [100 * st.fmean(x) for x in H.values()]; m = st.fmean(v) if v else float("nan"); se = st.stdev(v) / len(v) ** .5 if len(v) > 2 else float("nan"); ok = len(v) >= S["need"]
        print(f"1 日の値の平均 {m:+.2f}pt({len(v)} 日、誤差 {se:.2f}、z {m / se:.2f}) 勝率 {rate([b for z in R[15].values() for _, b, *_ in z])} → " + ("確かめられず(日数が足りない)" if not ok else "合格" if m >= 2 - 1e-9 else "不合格")); show(k, R, Q, K, T, spx, trades); return
    mark = {}
    for n in S["lens"]:
        c = list(C[n].values()); few = len(c) < S["need"]
        if not c: mark[n] = "確かめられず"; print(f"{NAME[n]}: 数えられる値が無い → 確かめられず"); continue
        G, wb, wp, ag = (st.fmean(x[i] for x in c) for i in range(4)); y = pay_of(P, n); each = {p: pay_of(P, n, p) for p in S["pairs"]}; pay_ok = (all(v is not None and v >= S["pay"][n] for v in each.values()) if k == "A" else y is not None and y >= S["pay"][n]); sd = st.stdev(x[0] for x in c) / len(c) ** .5 if len(c) > 2 else float("nan")
        t = [G >= S["g"] - 1e-9, 100 * (wb - wp) >= S["w"] - 1e-9, ag >= AGREE[n] - 1e-9, pay_ok]; txt = f"{NAME[n]}: {len(c)} 通貨 × 日・{sum(x[4] for x in c)} 回 | (a) G {G:+.3f} pip(誤差 {sd:.3f}) {'○' if t[0] else '×'} (b) 勝率 業者 {100 * wb:.1f}%・公開 {100 * wp:.1f}%、差 {100 * (wb - wp):+.1f}pt {'○' if t[1] else '×'} (c) 一致 {100 * ag:.1f}% {'○' if t[2] else '×'} (d) 倍率の真ん中 {y} {'○' if t[3] else '×'}"
        if k == "A": J = lag(Q, K, S["pairs"]); top = max((L for L in J if J[L] == J[L]), key=lambda L: J[L], default=None); t.append(top in (0, 1)); txt += f" (e) 相関が一番高い遅れ {top} 秒 {'○' if t[4] else '×'}(" + " ".join(f"{L:+d}秒 {J[L]:.2f}" for L in J) + ")\n   通貨ごとの倍率 " + "・".join(f"{p} {v}" for p, v in each.items())
        mark[n] = "確かめられず" if few else "○" if all(t) else "×"; print(txt + f" → {mark[n]}")
    bad = [n for n in mark if mark[n] != "○"]; w = set(mark.values())
    print("まとめ: " + ("合格" if not bad else "確かめられず" if w == {"確かめられず"} else f"合格({NAME[bad[0]]}だけは使わない)" if len(bad) == 1 and len(mark) > 1 else "不合格")); show(k, R, Q, K, T, spx, trades)
def show(k, R, Q, K, T, spx, trades):
    """並べるだけ(合否には使わない)"""
    print("並べるだけ:"); S = SPEC[k]; one = lambda z, i: [x[i] for x in z]
    for n in R:
        A = [x for z in R[n].values() for x in z]; print(f"  {NAME[n]} 全部: 業者 {rate(one(A, 0))}・公開 {rate(one(A, 1))} | 買う時刻ごと(業者): " + " ".join(f"{o:+d}秒 {rate([x[0] for x in A if x[2] == o])}" for o in S["off"]))
        print(f"  {NAME[n]} 通貨ごと(業者 / 公開): " + " ".join(f"{p} {rate([x[0] for (q, _), z in R[n].items() if q == p for x in z])} / {rate([x[1] for (q, _), z in R[n].items() if q == p for x in z])}" for p in S["pairs"]))
        if k != "F": print(f"  {NAME[n]} 月末 {rate([x[k == 'B'] for (_, d), z in R[n].items() if d in END for x in z])}・ほかの日 {rate([x[k == 'B'] for (_, d), z in R[n].items() if d not in END for x in z])} / 上を買った {rate([x[k == 'B'] for x in A if x[3] > 0])}・下を買った {rate([x[k == 'B'] for x in A if x[3] < 0])}")
    if k in "AB": X, _ = rows(k, Q, K, T, (15, 30), tuple(range(15, 41)), SEVEN if k == "A" else SIX); i = int(k == "B"); [print(f"  {NAME[n]} 1 秒ごと({'業者、7 通貨' if k == 'A' else '公開'}): " + " ".join(f":{o} {rate([x[i] for z in X[n].values() for x in z if x[2] == o])}" for o in (range(15, 41) if n == 15 else (15, 20, 25)))) for n in (15, 30)]; [print(f"  7 通貨 15 秒 15:57:20・25・30(業者): 全部 {rate([x[0] for z in X[15].values() for x in z if x[2] in S['off']])}・月末 {rate([x[0] for (_, d), z in X[15].items() if d in END for x in z if x[2] in S['off']])}") for _ in (1,) if k == "A"]
    if k == "A" and trades:
        O = collections.defaultdict(list)
        for f in trades.split(","):
            for r in csv.DictReader(open(f, encoding="utf-8-sig")):
                a, b = when(r["start_time"]), when(r["expiration_time"])
                if a and b and "|FD|" not in r["contract"]: O[r["contract"].split("|")[0]].append((a.timestamp(), b.timestamp(), 1 if r["selection"].upper().startswith("H") or r["contract"].endswith("|HIGH") else -1))
        z = [(x[0], any(a <= base(k, d) + x[2] < b and g != x[3] for a, b, g in O[p])) for (p, d), y in R[15].items() for x in y]; print(f"  本番・お試しの脚と反対向きになる回 {sum(c for _, c in z)}/{len(z)}。外すと(業者) {rate([m for m, c in z if not c])}")
    if k == "L" and T:
        np = T.np; big = set()
        for p in SEVEN:
            H = []; d = D(2025, 6, 2)
            while d <= S["last"]:
                j = dt.datetime.fromtimestamp(base("L", d), JST).date(); a, b = T.at(p, base("L", d) - 1020), T.at(p, base("L", d))
                if d.weekday() < 5 and (j.month, j.day) not in ((12, 24), (12, 25), (12, 31), (1, 1)) and None not in (a, b):
                    mv = abs(float(np.log(b / a))); med = float(np.percentile(H[-250:], 50)) if len(H) >= 100 else None; H.append(mv)
                    if med is not None and mv >= med and abs(b - a) >= 2: big.add((p, d, -1 if b > a else 1))
                d += DAY
        for nm, keep in (("Q245 の形(大きい半分、7 通貨、16:02:00)", lambda d: True), ("Q265 の形(月末だけ、大きい半分)", lambda d: d in END)): print(f"  {nm}: " + "・".join(f"{NAME[n]} 業者 {rate([move(Q.get(d, {}), p, base(k, d), n, g, 5) for p, d, g in sorted(big) if d in Q and keep(d)])}" for n in (30, 60, 300)))
    if k == "F" and T and spx:
        j = json.load(open(spx))["chart"]["result"][0]; sp = {dt.datetime.fromtimestamp(t, UTC).date(): c for t, c in zip(j["timestamp"], j["indicators"]["quote"][0]["close"]) if c}; sd = sorted(sp)
        def cond(p, d): i = bisect.bisect_left(sd, d); a, b = T.at(p, base(k, d) - 1500), T.at(p, base(k, d)); return None if i < 2 or (d - sd[i - 1]).days > 10 or None in (a, b) else int(b - a >= 2) + int(sp[sd[i - 1]] > sp[sd[i - 2]])
        G = [(p, d) for d in days(k) for p in YEN if cond(p, d)]; print(f"  Q239 の条件つきの下({len(G)} 通貨 × 日): " + " / ".join(f"{nm} " + "・".join(f"{NAME[n]} 業者 {rate([move(Q.get(d, {}), p, base(k, d) + o, n, -1, 5) for p, d in G for o in of])}" for n in (15, 30, 60, 180)) for nm, of in (("9:54:40〜52", S["off"]), ("9:55:00", (0,)))))
if __name__ == "__main__":
    a = sys.argv[1:]; opt = lambda x: a[a.index(x) + 1] if x in a else None
    if a[0] == "windows": sys.exit(windows(a[1]))
    k, root, ticks = a[:3]; S = SPEC[k]; kw = dict(final="--final" in a, fxcm=opt("--fxcm"), spx=opt("--spx"), trades=opt("--trades"))
    files = lambda: sorted(([] if k == "B" else glob.glob(os.path.join(root, f"short_*_{S['win']}*.csv"))) + glob.glob(os.path.join(ticks, "*.jsonl")) + [x for x in (kw["fxcm"], kw["spx"]) if x])
    if "--go" in a:
        with F.once(S["name"], S["first"], files, "--try" in a, made=[ticks] if k == "B" else [root]) as go: main(k, root, ticks, True, start=go, **kw)
    else: main(k, root, ticks, **kw)

"""q266_judge.py(台帳 Q266 の L・F と Q276 の A・B)の試験。答えの分かっている作り物の記録とティックを一時フォルダーに作り、そのとおりに数えるかを見る。答えは、道具の部品を使わずに、ここで別に数える。外にはつながない。
使い方: python3 -B test_q266_judge.py   (道具を直した時は、本物の記録に --go を付ける前に必ずこれを通す)"""
import contextlib, datetime as dt, io, json, os, random, re, sys, tempfile
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import q266_judge as Q, short_files as F
D = dt.date; TMP = tempfile.TemporaryDirectory(); NG = []; LDN, JST = ZoneInfo("Europe/London"), ZoneInfo("Asia/Tokyo"); P6 = {"USDJPY": 156., "EURJPY": 183., "GBPJPY": 210., "EURUSD": 1.17, "AUDUSD": .66, "AUDJPY": 103.}
def check(what, ok): print("OK" if ok else "NG", what); ok or NG.append(what)
def said(f, *a, **k):
    b = io.StringIO(); F.BAD.clear()
    with contextlib.redirect_stdout(b):
        try: f(*a, **k)
        except SystemExit as e: print("止まった:", e)
    return b.getvalue()
def iso(s): return dt.datetime.fromtimestamp(s, F.UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
def wd(a, b): return [a + dt.timedelta(days=i) for i in range((b - a).days + 1) if (a + dt.timedelta(days=i)).weekday() < 5]
def make(k, days, late=0, shift=0., pay=None, seed=1, skip=(), notick=(), broker=True):
    """1 秒ごとの公開の値(くじの歩き)と、それを late 秒遅らせた業者の値。shift = 買い終わった後の値を、買った向きと逆へずらす pip。答え = {(日, 通貨): {秒: (公開, 業者)}} と向き"""
    R = tempfile.mkdtemp(dir=TMP.name); open(R + "/作り物.txt", "w").close(); os.mkdir(R + "/t"); rnd = random.Random(seed); A = {}; G = {}; lines = {p: [] for p in P6}
    for d in days:
        if k == "F": b = int(dt.datetime(d.year, d.month, d.day, 9, 55, tzinfo=JST).timestamp()); lo, hi = b - 45, b + 240; cut = b - 7
        else: b = int(dt.datetime(d.year, d.month, d.day, 15, 57, tzinfo=LDN).timestamp()); lo, hi = b - 925, b + 700; cut = b + 311 if k == "L" else b + 31
        tick, pays = [], []
        for p, v0 in P6.items():
            if k == "F" and p not in ("USDJPY", "EURJPY", "GBPJPY"): continue
            u = .01 if p.endswith("JPY") else .0001; dg = 3 if u == .01 else 5; x = 0; W = {}
            for s in range(lo - 10, hi + 1): x += rnd.choice((-3, -2, -1, 0, 0, 1, 2, 3)); W[s] = round(v0 + x * u / 10, dg)
            if k == "F": g = -1
            else: m = round((W[b + 300] - W[b - 720]) / u if k == "L" else (W[b] - W[b - 900]) / u, 3); g = 0 if abs(m) < .1 - 1e-6 else (1 if m > 0 else -1) * (-1 if k == "L" else 1)
            Y = {s: round(W[s - late] - (g * shift * u if s >= cut else 0), dg) for s in range(lo, hi + 1)}; A[(d, p)] = {s: (W[s], Y[s]) for s in range(lo, hi + 1)}; G[(d, p)] = g
            if (d, p) not in notick: lines[p].append(json.dumps(dict(s="frx" + p, a=lo, b=hi, times=list(range(lo, hi + 1)), prices=[W[s] for s in range(lo, hi + 1)])))
            for s in range(lo if k == "F" else b, hi + 1): tick.append((s, p, Y[s]))
            for du in ("15S", "30S", "1M", "3M", "5M"): pays.append((p, du, (pay or {}).get((p, du), (pay or {}).get(du, 2.0 if du == "15S" else 1.95 if du == "30S" else 1.9))))
        if not broker or d in skip: continue
        j = dt.datetime.fromtimestamp(b, JST).date(); w = "fix" if k == "F" else "ldn"; tick.sort()
        with open(f"{R}/short_payouts_demo_{j:%Y%m%d}_{w}.csv", "w") as f: f.write(",".join(F.HEAD["short_payouts_demo"]) + "\n" + "".join(f"{j},{w},00:57:01,{p},{du},{ty},{v},{v},Active,,\n" for p, du, v in pays for ty, v in (("HIGHLOW", v), ("SPREAD", 3.))) + "".join(f"{j},{w},00:57:01,C{i},{du},HIGHLOW,1.8,1.8,Active,,\n" for i in range(20) for du in ("15S", "30S", "1M", "3M", "5M")))
        if k == "F":
            with open(f"{R}/short_fast_demo_{j:%Y%m%d}_fix.csv", "w") as f: f.write(",".join(F.HEAD["short_fast_demo"]) + "\n" + "".join(f"{iso(s + 1)},{p}|FD|{du}|{ty}|LOW,{v + z},{iso(s)},{v}\n" for s, p, v in tick for du, ty, z in (("1M", "HIGHLOW", 0), ("3M", "HIGHLOW", 0), ("1M", "SPREAD", 9))))
        else:
            with open(f"{R}/short_ticks_demo_{j:%Y%m%d}_ldn.csv", "w") as f: f.write(",".join(F.HEAD["short_ticks_demo"]) + "\n" + "".join(f"{iso(s + 1)},{p},{v},{iso(s)},3\n" for s, p, v in tick))
    for p, z in lines.items():
        if z: open(f"{R}/t/frx{p}.jsonl", "w").write("\n".join(z) + "\n")
    return R, A, G
def truth(k, A, G, n, offs):
    """別の数え方: (通貨 × 日の数, G, 業者の勝率, 公開の勝率, 一致)"""
    r = []
    for (d, p), W in A.items():
        g = G[(d, p)]
        if not g: continue
        b = int(dt.datetime(d.year, d.month, d.day, *((9, 55) if k == "F" else (16, 2) if k == "L" else (15, 57)), tzinfo=JST if k == "F" else LDN).timestamp()); u = .01 if p.endswith("JPY") else .0001; z = []
        for o in offs: a, c = W[b + o], W[b + o + n]; z.append([round(g * (c[i] - a[i]) / u, 3) for i in (1, 0)])
        w = [[x >= .0999 for x in y] for y in z]; r.append((sum(y[0] - y[1] for y in z) / len(z), sum(y[0] for y in w) / len(w), sum(y[1] for y in w) / len(w), sum(y[0] == y[1] for y in w) / len(w)))
    m = [sum(x[i] for x in r) / len(r) for i in range(4)]; return len(r), m[0], 100 * m[1], 100 * m[2], 100 * m[3]
def reads(o, name):
    z = re.search(r"^" + name + r": (\d+) 通貨 × 日・\d+ 回 \| \(a\) G ([+-][\d.]+) pip.*?業者 ([\d.]+)%・公開 ([\d.]+)%.*?一致 ([\d.]+)%.*→ (\S+)$", o, re.M | re.S); return z and (int(z[1]), float(z[2]), float(z[3]), float(z[4]), float(z[5]), z[6].split("\n")[0])
def close(a, b): return a is not None and a[0] == b[0] and abs(a[1] - b[1]) < .00051 and all(abs(x - y) < .051 for x, y in zip(a[2:5], b[2:5]))
go = lambda k, R, **q: said(Q.main, k, R, R + "/t", True, final=q.pop("final", False), start=lambda: SEEN.append(1), **q); SEEN = []
LD = wd(D(2027, 1, 5), D(2027, 2, 26)); FX = Q.FIX; last = lambda o: next((l for l in o.splitlines() if l.startswith("まとめ")), "")
check("記録する日: 平日 39 日・ゴトー日 12 日", len(Q.days("L")) == 39 and Q.days("L") == LD and len(FX) == 12 and Q.days("A") == LD and Q.days("B") == wd(D(2027, 1, 4), D(2027, 6, 30)))
# L
for nm, kw, want in (("ずれ無し", {}, "まとめ: 合格"), ("後の値が 0.2 pip 不利", dict(shift=.2), "まとめ: 不合格")):
    R, A, G = make("L", LD, **kw); SEEN.clear(); o = go("L", R); T = {n: truth("L", A, G, n, (0, 3, 5, 10)) for n in (30, 60, 300)}; check(f"L {nm}: 3 つの長さの数が、別の数え方と同じ・{want}", all(close(reads(o, Q.NAME[n]), T[n]) for n in T) and last(o) == want and SEEN == [1]); print("   ", {n: tuple(round(x, 2) for x in T[n]) for n in T})
R, A, G = make("L", LD, pay={"30S": 1.85}); o = go("L", R); check("L 30 秒の倍率だけが 1.85: その長さだけを使わない", last(o) == "まとめ: 合格(30 秒だけは使わない)")
R, A, G = make("L", LD, pay={"30S": 1.85, "5M": 1.8}); check("L 2 つの長さが落ちたら不合格", last(go("L", R)) == "まとめ: 不合格")
R, A, G = make("L", LD, late=7); o = go("L", R); check("L 業者が 7 秒遅い: 数は別の数え方と同じ", all(close(reads(o, Q.NAME[n]), truth("L", A, G, n, (0, 3, 5, 10))) for n in (30, 60, 300)))
quiet = lambda o: not any(x in o.replace("通貨 × 日", "") for x in ("○", "×", "勝率", "(a)", "並べるだけ")); stop = lambda o: "数えない(1 回だけの分は使っていない)" in o and quiet(o) and not SEEN   # 「通貨 × 日」は数の名前
R, A, G = make("L", LD, skip=(LD[-1],)); SEEN.clear(); o = go("L", R); check("L 最後の日が無い → 数えない", stop(o) and "最後の日の記録が無い" in o)
R, A, G = make("L", LD, notick=((LD[3], "GBPJPY"),)); SEEN.clear(); o = go("L", R); check("L ティックが無い所を名指しして止まる", stop(o) and f"{LD[3]:%m/%d} GBPJPY" in o); check("L --final なら、ある分で数える", last(go("L", R, final=True)).startswith("まとめ: 合格"))
R, A, G = make("L", LD[-20:]); SEEN.clear(); o = go("L", R); check("L 日が足りない → 数えない", stop(o) and "要る数 150" in o); check("L --final でも、足りなければ「確かめられず」", last(go("L", R, final=True)) == "まとめ: 確かめられず")
o = said(Q.main, "L", R, R + "/t"); check("--go が無ければ、値を出さない", "値は出していない" in o and quiet(o))
# F
R, A, G = make("F", FX); o = go("F", R); check("F ずれ無し: 3 つの長さ・合格", all(close(reads(o, Q.NAME[n]), truth("F", A, G, n, range(-20, -7))) for n in (30, 60, 180)) and last(o) == "まとめ: 合格")
R, A, G = make("F", FX, shift=.3); o = go("F", R); check("F 後の値が 0.3 pip 不利: 不合格(数は別の数え方と同じ)", all(close(reads(o, Q.NAME[n]), truth("F", A, G, n, range(-20, -7))) for n in (30, 60, 180)) and last(o) == "まとめ: 不合格")
# A
def table(A, days, flip=1, hole=()):
    """1 分足の表。作り物の値から(買値 + 売値)の整数。flip = -1 なら、15 分の動きを逆にする"""
    t0 = int(dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc).timestamp()) // 60; n = 60 * 24 * 185; Z = {"t0": t0}
    for p in P6: Z[p + "_o"] = np.full(n, -1, np.int64); Z[p + "_c"] = np.full(n, -1, np.int64)
    for (d, p), W in A.items():
        b = int(dt.datetime(d.year, d.month, d.day, 15, 57, tzinfo=LDN).timestamp())
        if (d, p) in hole: continue
        k = 2000 if p.endswith("JPY") else 200000; x, y = round(W[b - 900][0] * k), round(W[b][0] * k); i = b // 60 - t0; Z[p + "_o"][i - 15] = Z[p + "_c"][i - 15] = x; Z[p + "_o"][i] = Z[p + "_c"][i] = x + flip * (y - x)
    f = tempfile.mktemp(suffix=".npz", dir=TMP.name); np.savez(f, **Z); return f
R, A, G = make("A", LD); f = table(A, LD); o = go("A", R, fxcm=f); check("A ずれ無し: 数・遅れ 0 秒・合格", close(reads(o, "15 秒"), truth("A", A, G, 15, (20, 25, 30))) and "遅れ 0 秒 ○" in o and last(o) == "まとめ: 合格")
SEEN.clear(); check("A 表を渡し忘れたら止まる", stop(go("A", R)))
o = go("A", R, fxcm=table(A, LD, -1)); check("A 向きは FXCM の表から(表を逆にすると、逆を買った数になる)", close(reads(o, "15 秒"), truth("A", A, {k: -g for k, g in G.items()}, 15, (20, 25, 30))))
o = go("A", R, fxcm=table(A, LD, -1, {(d, "USDJPY") for d in LD})); check("A 表に無い所だけ、Deriv の値で向きを決める", close(reads(o, "15 秒"), truth("A", A, {k: g if k[1] == "USDJPY" else -g for k, g in G.items()}, 15, (20, 25, 30))) and "Deriv" in o.splitlines()[0])
for L, ok in ((1, True), (3, False)): R, A, G = make("A", LD, late=L); o = go("A", R, fxcm=table(A, LD)); check(f"A 業者が {L} 秒遅い: 遅れを {L} 秒と読む・(e) {'○' if ok else '×'}", f"遅れ {L} 秒 {'○' if ok else '×'}" in o and (ok or last(o) == "まとめ: 不合格"))
R, A, G = make("A", LD, pay={("EURUSD", "15S"): 1.9}); check("A 1 つの通貨だけ 1.90 倍でも不合格", last(go("A", R, fxcm=table(A, LD))) == "まとめ: 不合格")
R, A, G = make("A", LD, shift=.1); o = go("A", R, fxcm=table(A, LD)); r = reads(o, "15 秒"); check("A 0.1 pip 不利で (a) が ×(L・F の線なら ○)", close(r, truth("A", A, G, 15, (20, 25, 30))) and abs(r[1] + .1) < .001 and re.search(r"\(a\) G -0\.100 pip.*?× \(b\)", o) is not None and last(o) == "まとめ: 不合格")
# B
BD = Q.days("B"); R, A, G = make("B", BD, broker=False); f = table(A, BD); H = {}
for (d, p), W in A.items():
    b = int(dt.datetime(d.year, d.month, d.day, 15, 57, tzinfo=LDN).timestamp()); u = .01 if p.endswith("JPY") else .0001
    if G[(d, p)]: H.setdefault(d, []).extend((G[(d, p)] * (W[b + x + 15][0] - W[b + x][0]) / u >= .0999) - (1 / 2.05 if p == "USDJPY" else .5) for x in (20, 25, 30))
m = 100 * sum(sum(v) / len(v) for v in H.values()) / len(H); o = go("B", R, fxcm=f); z = re.search(r"1 日の値の平均 ([+-][\d.]+)pt\((\d+) 日.*→ (\S+)", o); check(f"B 1 日の値の平均 {m:+.2f}pt・{len(H)} 日", bool(z) and abs(float(z[1]) - m) < .0051 and int(z[2]) == len(H) and z[3] == ("合格" if m >= 2 else "不合格"))
SEEN.clear(); R2, A2, G2 = make("B", BD[:80], broker=False); check("B 100 日に届かなければ止まる", stop(go("B", R2, fxcm=table(A2, BD[:80]))))
# 1 回だけ
with contextlib.redirect_stdout(io.StringIO()):
    try:
        with F.once("q266_L", D(2099, 1, 1), lambda: [], folder=TMP.name): pass
        e = ""
    except SystemExit as x: e = str(x)
check("決めた日より前は止まる", "まだ数えない" in e); check("本物の置き場では --try が動かない", "作り物" in said(lambda: F.once("q266_L", D(2020, 1, 1), lambda: [], True, made=["/"]).__enter__()))
print(("全部 OK" if not NG else f"NG {len(NG)}: " + " / ".join(NG))); sys.exit(bool(NG))

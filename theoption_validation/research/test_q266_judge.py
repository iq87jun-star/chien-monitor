"""q266_judge.py(台帳 Q266 の L・F と Q276 の A・B)の試験。答えの分かっている作り物の記録とティックを一時フォルダーに作り、そのとおりに数えるかを見る。答えは、道具の部品を使わずに、ここで別に数える。外にはつながない。
使い方: python3 -B test_q266_judge.py   (Python 3.12 以上。1 分ほど、一時フォルダーを 0.3 GB ほど使う。道具を直した時は、本物の記録に --go を付ける前に必ずこれを通す)"""
import contextlib, datetime as dt, io, json, os, random, re, sys, tempfile
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import q266_judge as Q, short_files as F
D = dt.date; TMP = tempfile.TemporaryDirectory(); NG = []; LDN, JST = ZoneInfo("Europe/London"), ZoneInfo("Asia/Tokyo"); P6 = {"USDJPY": 156., "EURJPY": 183., "GBPJPY": 210., "EURUSD": 1.17, "AUDUSD": .66, "AUDJPY": 103.}; P7 = {**P6, "NZDJPY": 90.}
def check(what, ok): print("OK" if ok else "NG", what, flush=True); ok or NG.append(what)
def said(f, *a, **k):
    b = io.StringIO(); F.BAD.clear()
    with contextlib.redirect_stdout(b):
        try: f(*a, **k)
        except (SystemExit, KeyError, ValueError) as e: print("止まった:", e)
    return b.getvalue()
def iso(s): return dt.datetime.fromtimestamp(round(s, 3), F.UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
def wd(a, b): return [a + dt.timedelta(days=i) for i in range((b - a).days + 1) if (a + dt.timedelta(days=i)).weekday() < 5]
def unit(p): return .01 if p.endswith("JPY") else .0001
def at0(k, d): return int(dt.datetime(d.year, d.month, d.day, *((9, 55) if k == "F" else (16, 2) if k == "L" else (15, 57)), tzinfo=JST if k == "F" else LDN).timestamp())
def lists(R, w, j, pay):
    """一覧のファイル。pay(通貨, 長さ) = (上, 下) か None。SPREAD と暗号資産の行も入れる(どちらも数えてはいけない)"""
    z = [(p, du, "HIGHLOW", pay(p, du)) for p in P7 for du in ("15S", "30S", "1M", "3M", "5M")]
    open(f"{R}/short_payouts_demo_{j:%Y%m%d}_{w}.csv", "w").write(",".join(F.HEAD["short_payouts_demo"]) + "\n" + "".join(f"{j},{w},00:57:01,{p},{du},{ty},{v[0]},{v[1]},Active,,\n" for p, du, ty, v in z + [(p, du, "SPREAD", (3., 3.)) for p, du, *_ in z] + [(f"C{i}", du, "HIGHLOW", (1.8, 1.8)) for i in range(20) for du in ("15S", "30S", "1M", "3M", "5M")] if v))
def usual(p, du): return (2., 2.) if du == "15S" else (1.95, 1.95) if du == "30S" else (1.9, 1.9)
def files(R, k, j, rows, split=False):
    """業者の値の記録。rows = [(時刻, 通貨, 値)]。split なら、通貨の半分を「_b」に書く"""
    def put(name, z): open(f"{R}/{name}.csv", "w").write(z)
    if k == "F": H = ",".join(F.HEAD["short_fast_demo"]) + "\n"; L = [(p, "".join(f"{iso(s + .2)[:-1]},{p}|FD|{du}|{ty}|LOW,{v + x},{iso(s)},{v}\n" for du, ty, x in (("1M" if i % 2 else "3M", "HIGHLOW", 0), ("1M", "SPREAD", 9)))) for i, (s, p, v) in enumerate(rows)]; n = f"short_fast_demo_{j:%Y%m%d}_fix"   # 値は 1 分と 3 分の契約に 1 つおき
    else: H = ",".join(F.HEAD["short_ticks_demo"]) + "\n"; L = [(p, f"{iso(s + .2)[:-1]},{p},{v},{iso(s)},3\n") for s, p, v in rows]; n = f"short_ticks_demo_{j:%Y%m%d}_ldn"
    b = set(list(P7)[::2]) if split else set(); put(n, H + "".join(x for p, x in L if p not in b)); split and put(n + "_b", "".join(x for p, x in L if p in b))
def make(k, days, late=0, shift=0., pay=None, seed=1, skip=(), notick=(), broker=True):
    """1 秒ごとの公開の値(くじの歩き)と、それを late 秒遅らせた業者の値(負なら先を行く。None なら関係の無い値)。shift = 買い終わった後の値を、買った向きと逆へずらす pip。答え = {(日, 通貨): {秒: (公開, 業者)}} と向き"""
    R = tempfile.mkdtemp(dir=TMP.name); open(R + "/作り物.txt", "w").close(); os.mkdir(R + "/t"); rnd = random.Random(seed); A = {}; G = {}; lines = {p: [] for p in P6}
    for d in days:
        b = at0("F" if k == "F" else "A", d); lo, hi, cut = (b - 45, b + 240, b - 7) if k == "F" else (b - 925, b + 700, b + 311 if k == "L" else b + 31); tick = []
        for p, v0 in P6.items():
            if k == "F" and p not in ("USDJPY", "EURJPY", "GBPJPY"): continue
            u = unit(p); dg = 3 if u == .01 else 5; W = {}; E = {}; x = y = 0
            for s in range(lo - 20, hi + 11): x += rnd.choice((-3, -2, -1, 0, 0, 1, 2, 3)); y += rnd.choice((-3, -2, -1, 0, 0, 1, 2, 3)); W[s] = round(v0 + x * u / 10, dg); E[s] = round(v0 + y * u / 10, dg)
            if k == "F": g = -1
            else: m = round((W[b + 300] - W[b - 720]) / u if k == "L" else (W[b] - W[b - 900]) / u, 3); g = 0 if abs(m) < .1 - 1e-6 else (1 if m > 0 else -1) * (-1 if k == "L" else 1)
            Y = {s: round((E[s] if late is None else W[s - late]) - (g * shift * u if s >= cut else 0), dg) for s in range(lo, hi + 1)}; A[(d, p)] = {s: (W[s], Y[s]) for s in range(lo, hi + 1)}; G[(d, p)] = g
            if (d, p) not in notick: lines[p].append(json.dumps(dict(s="frx" + p, a=lo, b=hi, times=list(range(lo, hi + 1)), prices=[W[s] for s in range(lo, hi + 1)])))
            for s in range(lo if k == "F" else b, hi + 1): tick.append((s, p, Y[s]))
        if not broker or d in skip: continue
        j = dt.datetime.fromtimestamp(b, JST).date(); tick.sort(); files(R, k, j, tick); lists(R, "fix" if k == "F" else "ldn", j, pay or usual)
    for p, z in lines.items():
        if z: open(f"{R}/t/frx{p}.jsonl", "w").write("\n".join(z) + "\n")
    return R, A, G
def truth(k, A, G, n, offs):
    """別の数え方: (通貨 × 日の数, 回の数, 業者の勝ち, 公開の勝ち, 一致の数, G)。買う時刻はどの日も全部そろっているので、通貨 × 日の平均の平均 = 全部の平均"""
    z = [[round(g * (A[(d, p)][at0(k, d) + o + n][i] - A[(d, p)][at0(k, d) + o][i]) / unit(p), 3) for i in (1, 0)] for (d, p), g in G.items() if g for o in offs]; w = [[x >= .0999 for x in y] for y in z]
    return len(z) // len(offs), len(z), sum(a for a, _ in w), sum(b for _, b in w), sum(a == b for a, b in w), sum(a - b for a, b in z) / len(z)
def world(k, spec, days, flat=(), pay=None, drop=(), split=False, more=None):
    """要る秒だけに値を置いた記録。spec(通し番号, 長さ, 買う秒) = 買った向きの (公開, 業者) の動き(0.1 pip の数。None = 判定の値が無い)。通し番号は、前の 15 分に動いている(flat でない)通貨 × 日の順。
    drop = 業者の値が無い 通貨 × 日。more(d, p, 公開の値, 業者の値) = 値の手直し。買う向き: L は前の動きの逆、A は同じ、F は下。答え = {長さ: (通貨 × 日, 回, 業者の勝ち, 公開の勝ち, 一致, G)}"""
    R = tempfile.mkdtemp(dir=TMP.name); open(R + "/作り物.txt", "w").close(); os.mkdir(R + "/t"); lens, offs = {"L": ((30, 60, 300), (0, 3, 5, 10)), "F": ((15, 30, 60, 180), range(-20, -7)), "A": ((15,), (20, 25, 30))}[k]; T = {}; Z = {n: {} for n in lens}; V = {}; i = -1
    for d in days:
        b = at0(k, d); rows = []; j = dt.datetime.fromtimestamp(b, JST).date()
        for h, p in enumerate(P7):
            if k == "F" and h > 2: continue
            I = round(P7[p] / unit(p) * 10); m = 0 if (d, p) in flat else 1 if (d.toordinal() + h) % 2 else -1; g = -1 if k == "F" else m * (-1 if k == "L" else 1); U = {-1020 if k == "L" else -900: -m * 50, 0: 0} if k != "F" else {}; B = {}
            if p != "NZDJPY" and g: i += 1
            for n in lens:
                for o in offs:
                    x = spec(i, n, o) if g and p != "NZDJPY" else (0, 0); U[o] = B[o] = 0
                    if x: U[o + n], B[o + n] = g * x[0], g * x[1]
                    if x and g and p != "NZDJPY" and (d, p) not in drop: Z[n].setdefault((d, p), []).append(x)
            more and more(d, p, U, B); val = lambda q: round((I + q) * unit(p) / 10, 4 if unit(p) == .01 else 6); V[(d, p)] = (val(-m * 50), val(0))
            if p != "NZDJPY": T.setdefault(p, []).append(json.dumps(dict(s="frx" + p, a=b - 1300, b=b + 700, times=[b + s for s in sorted(U)], prices=[val(U[s]) for s in sorted(U)])))
            if (d, p) not in drop: rows += [(b + s, p, val(B[s])) for s in sorted(B)]
        files(R, k, j, sorted(rows), split); lists(R, "fix" if k == "F" else "ldn", j, (lambda p, du: pay(d, p, du)) if pay else usual)
    for p, z in T.items(): open(f"{R}/t/frx{p}.jsonl", "w").write("\n".join(z) + "\n")
    out = {}
    for n in lens:
        e = [x for z in Z[n].values() for x in z]; out[n] = (len(Z[n]), len(e), sum(b >= 1 for _, b in e), sum(a >= 1 for a, _ in e), sum((a >= 1) == (b >= 1) for a, b in e), sum(sum(b - a for a, b in z) / len(z) for z in Z[n].values()) / len(Z[n]) / 10) if e else (0, 0, 0, 0, 0, 0.)
    return R, out, V
def counts(o): return [(*map(int, z[:5]), float(z[5])) for z in re.findall(r"数え直しと比べる数: 通貨 × 日 (\d+)・回 (\d+)・業者の勝ち (\d+)・公開の勝ち (\d+)・一致 (\d+)・G ([+-][\d.]+)", o)]
def same(o, want): z = counts(o); return len(z) == len(want) and all(a[:5] == b[:5] and abs(a[5] - b[5]) < .000051 for a, b in zip(z, want))
def marks(o): return ["".join(z) for z in re.findall(r"^\S+ \S: \d+ 通貨 × 日.*?\(a\).*?([○×]) \(b\).*?([○×]) \(c\).*?([○×]) \(d\) 倍率の真ん中 \S+ ([○×])", o, re.M)]
def shown(o): return [tuple(map(float, z)) for z in re.findall(r"\(a\) G ([+-][\d.]+) pip.*?業者 ([\d.]+)%・公開 ([\d.]+)%、差 ([+-][\d.]+)pt.*?一致 ([\d.]+)%", o)]
def fits(o, want): return len(shown(o)) == len(want) and all(abs(z[0] - w[5]) < .000051 and all(abs(x - 100 * y / w[1]) < .051 for x, y in zip(z[1:], (w[2], w[3], w[2] - w[3], w[4]))) for z, w in zip(shown(o), want))   # 画面の % が、数から出した % と同じか(買う時刻の数がどの通貨 × 日も同じ時だけ)
SEEN = []; go = lambda k, R, **q: said(Q.main, k, R, R + "/t", True, final=q.pop("final", False), start=lambda: SEEN.append(1), **q)
LD = wd(D(2027, 1, 5), D(2027, 2, 26)); FX = [D.fromisoformat("2027-" + x) for x in "01-05 01-08 01-15 01-20 01-25 01-29 02-05 02-10 02-15 02-19 02-25 02-26".split()]; last = lambda o: next((l[5:] for l in o.splitlines() if l.startswith("まとめ: ")), "")
quiet = lambda o: not any(x in o.replace("通貨 × 日", "") for x in ("○", "×", "勝率", "(a)", "並べるだけ")); stop = lambda o: "数えない(1 回だけの分は使っていない)" in o and quiet(o) and not SEEN   # 「通貨 × 日」は数の名前
check("記録する日: 平日 39 日・ゴトー日 12 日・B は 128 日", Q.days("L") == Q.days("A") == LD and len(LD) == 39 and Q.days("F") == FX and Q.days("B") == wd(D(2027, 1, 4), D(2027, 6, 30)) and len(Q.days("B")) == 128); check("月末の日(その月の最後の月〜金。英国の休日は見ない)", list(Q.END)[:2] == [D(2027, 1, 29), D(2027, 2, 26)] and {D(2027, 3, 31), D(2027, 4, 30), D(2027, 5, 31), D(2027, 6, 30)} == set(list(Q.END)[2:]))
def table(V, end=2028, tweak=None):
    """1 分足の表(2025-06-01 から)。V = {(通貨, 分の時刻): 値}。tweak(Z, t0) = 手直し"""
    t0 = int(dt.datetime(2025, 6, 1, tzinfo=dt.timezone.utc).timestamp()) // 60; n = int(dt.datetime(end, 1, 1, tzinfo=dt.timezone.utc).timestamp()) // 60 - t0; Z = {"t0": t0}
    for p in P7: Z[p + "_o"] = np.full(n, -1, np.int32); Z[p + "_c"] = np.full(n, -1, np.int32); Z[p + "_s"] = np.zeros(n, np.uint8)
    for (p, s), v in V.items(): i = s // 60 - t0; x = round(v * (2000 if p.endswith("JPY") else 200000)); Z[p + "_o"][i] = Z[p + "_c"][i] = x; Z[p + "_s"][i] = 1
    tweak and tweak(Z, t0); f = tempfile.mktemp(suffix=".npz", dir=TMP.name); np.savez_compressed(f, **Z); return f
def bars(A, k="A", flip=1): return {(p, at0("A", d) - 900 * i): (W[at0("A", d) - 900 * i][0] if i or flip > 0 else 2 * W[at0("A", d) - 900][0] - W[at0("A", d)][0]) for (d, p), W in A.items() for i in (1, 0)}   # flip = -1 なら、15 分の動きを逆にする
def bars7(V): return {(p, at0("A", d) - 900 * i): v[1 - i] for (d, p), v in V.items() for i in (1, 0)}
# ---- くじの歩き: 数・G・割合が、別の数え方と同じか
for nm, kw, want in (("ずれ無し", {}, "合格"), ("後の値が 0.2 pip 不利", dict(shift=.2), "不合格"), ("業者が 7 秒遅い", dict(late=7), None)):
    R, A, G = make("L", LD, **kw); SEEN.clear(); o = go("L", R); T = [truth("L", A, G, n, (0, 3, 5, 10)) for n in (30, 60, 300)]; check(f"L {nm}: 3 つの長さの数が、別の数え方と同じ・まとめ {want}", same(o, T) and fits(o, T) and want in (None, last(o)) and SEEN == [1])
o = said(Q.main, "L", R, R + "/t"); check("--go が無ければ、値を出さない。表を渡していなければ、出ない一覧を知らせる", "値は出していない" in o and quiet(o) and "出ないものがある" in o and "--fxcm" in o)
for nm, kw, want in (("ずれ無し", {}, "合格"), ("後の値が 0.3 pip 不利", dict(shift=.3), "不合格")):
    R, A, G = make("F", FX, **kw); o = go("F", R); T = [truth("F", A, G, n, range(-20, -7)) for n in (30, 60, 180)]; T15 = truth("F", A, G, 15, range(-20, -7)); z = re.search(r"並べるだけ 15 秒: (\d+) 通貨 × 日 \| G ([+-][\d.]+) pip・勝率の差 ([+-][\d.]+)pt・一致 ([\d.]+)%", o)
    check(f"F {nm}: 3 つの長さ・{want}・15 秒の一覧", same(o, T) and fits(o, T) and last(o) == want and bool(z) and int(z[1]) == T15[0] and abs(float(z[2]) - T15[5]) < .00051 and abs(float(z[3]) - 100 * (T15[2] - T15[3]) / T15[1]) < .051 and abs(float(z[4]) - 100 * T15[4] / T15[1]) < .051)
R, A, G = make("A", LD); f = table(bars(A)); o = go("A", R, fxcm=f); T = truth("A", A, G, 15, (20, 25, 30)); check("A ずれ無し: 数・遅れ 0 秒・合格", same(o, [T]) and fits(o, [T]) and "遅れ 0 秒 ○" in o and last(o) == "合格" and f"FXCM {T[0]}" in o.splitlines()[0]); of = lambda *ps: sum(1 for (_, p), g in G.items() if g and p in ps)   # その通貨の、動いている 通貨 × 日
SEEN.clear(); check("A 表を渡し忘れたら止まる", stop(go("A", R)))
o = go("A", R, fxcm=table(bars(A, flip=-1))); check("A 向きは FXCM の表から(表を逆にすると、逆を買った数になる)", same(o, [truth("A", A, {k: -g for k, g in G.items()}, 15, (20, 25, 30))]))
f = table({k: v for k, v in bars(A, flip=-1).items() if k[0] != "USDJPY"}); SEEN.clear(); check("A 表に無い通貨があれば、名指しして止まる", stop(z := go("A", R, fxcm=f)) and "FXCM の値が無い通貨 USDJPY。" in z)
o = go("A", R, fxcm=f, final=True); check("A 表に無い所だけ、Deriv の値で向きを決める", same(o, [truth("A", A, {k: g if k[1] == "USDJPY" else -g for k, g in G.items()}, 15, (20, 25, 30))]) and f"Deriv {of('USDJPY')}・FXCM {T[0] - of('USDJPY')}" in o.splitlines()[0])
def older(Z, t0):   # 15:57 の足だけが無く、2 分前に逆向きの足がある(EURJPY)。Deriv の足で埋めた分(GBPJPY)。どちらも「FXCM に無い」
    for d in LD:
        i = at0("A", d) // 60 - t0; Z["EURJPY_o"][i - 2] = Z["EURJPY_c"][i - 2] = 2 * Z["EURJPY_o"][i - 15] - Z["EURJPY_o"][i]; Z["EURJPY_s"][i - 2] = 1; Z["EURJPY_o"][i] = Z["EURJPY_c"][i] = -1; Z["EURJPY_s"][i] = 0
        Z["GBPJPY_o"][i] = Z["GBPJPY_c"][i] = 2 * Z["GBPJPY_o"][i - 15] - Z["GBPJPY_o"][i]; Z["GBPJPY_s"][i] = Z["GBPJPY_s"][i - 15] = 2
o = go("A", R, fxcm=table(bars(A), tweak=older), final=True); check("A その分ちょうどの足が無い時と、Deriv の足で埋めた時は、Deriv のティックで向きを決める", same(o, [T]) and f"Deriv {of('EURJPY', 'GBPJPY')}・FXCM {T[0] - of('EURJPY', 'GBPJPY')}" in o.splitlines()[0])
f = table({k: v for k, v in bars(A).items() if k[1] < at0("A", LD[-5]) - 86400}); SEEN.clear(); check("A 最後の週が表に無ければ、日を名指しして止まる", stop(z := go("A", R, fxcm=f)) and "FXCM の値が無い日 5(02/22・02/23・02/24・02/25・02/26)。" in z); check("A その時も --final なら、無い日だけ Deriv のティックで数える", same(o := go("A", R, fxcm=f, final=True), [T]) and f"Deriv {sum(1 for (d, _), g in G.items() if g and d in LD[-5:])}・" in o.splitlines()[0])
def filled(Z, t0): [Z[p + "_s"].__setitem__(at0("A", d) // 60 - t0 - x, 2) for d in LD[-5:] for p in P6 for x in (0, 15)]
SEEN.clear(); check("A 最後の週が Deriv の足で埋めてあるだけでも、止まる", stop(z := go("A", R, fxcm=table(bars(A), tweak=filled))) and "FXCM の値が無い日 5(02/22" in z)
SEEN.clear(); check("A 表が 2026 年で終わっていれば止まる", stop(z := go("A", R, fxcm=table({}, 2027))) and "T1_YEAR=2028" in z)
for L, ok in ((-1, False), (0, True), (1, True), (2, False), (3, False), (15, False), (None, False)):
    d = LD[-12:]; R, A, G = make("A", d, late=L); o = go("A", R, fxcm=table(bars(A)), final=True); z = re.search(r"相関が一番高い遅れ (-?\d+) 秒 ([○×])", o); check(f"A 業者が {L} 秒遅い(負 = 先を行く、None = 関係の無い値): (e) {'○' if ok else '×'}", bool(z) and z[2] == ("○" if ok else "×") and (L is None or int(z[1]) == L) and ("登録の文字どおり" in o) == (L == -1))
for i in range(1, 30):   # 関係の無い値なのに、たまたま 1 秒以下で一番高い時。相関が 0.1 に届かないので、読めない = ×
    R, A, G = make("A", LD[-6:], late=None, seed=i); o = go("A", R, fxcm=table(bars(A)), final=True); z = re.search(r"相関が一番高い遅れ (-?\d+) 秒 ([○×])", o)
    if int(z[1]) <= 1: break
check(f"A 関係の無い値で、一番高い遅れが {z[1]} 秒でも (e) ×", int(z[1]) <= 1 and z[2] == "×" and last(o) != "合格")
BD = Q.days("B"); R, A, G = make("B", BD, broker=False); f = table(bars(A)); H = {}
for (d, p), W in A.items():
    if G[(d, p)]: H.setdefault(d, []).extend((G[(d, p)] * (W[at0("A", d) + x + 15][0] - W[at0("A", d) + x][0]) / unit(p) >= .0999) - (1 / 2.05 if p == "USDJPY" else .5) for x in (20, 25, 30))
m = 100 * sum(sum(v) / len(v) for v in H.values()) / len(H); o = go("B", R, fxcm=f); z = re.search(r"1 日の値の平均 ([+-][\d.]+)pt\((\d+) 日.*→ (\S+)", o); check(f"B 1 日の値の平均 {m:+.2f}pt・{len(H)} 日", bool(z) and abs(float(z[1]) - m) < .00051 and int(z[2]) == len(H) and z[3] == ("合格" if m >= 2 else "不合格"))
SEEN.clear(); check("B 表が 2026 年で終わっていれば止まる", stop(z := go("B", R, fxcm=table({}, 2027))) and "T1_YEAR=2028" in z)
R, A, G = make("B", BD, broker=False, notick=((BD[50], "GBPJPY"),)); SEEN.clear(); check("B 1 つの通貨の 1 日だけティックが無くても、名指しして止まる", stop(z := go("B", R, fxcm=table(bars(A)))) and f"{BD[50]:%m/%d} GBPJPY" in z)
R, A, G = make("B", BD[:80], broker=False); SEEN.clear(); check("B 100 日に届かなければ止まる", stop(go("B", R, fxcm=table(bars(A)))))
# ---- 境目: 線の上はちょうど合格、少しでも越えたら不合格
KEYS = [(d, p) for d in LD for p in P6]; flat = lambda n: set(KEYS[: 234 - n])   # 数えられる 通貨 × 日を n にする
def split(n, i, plan):
    """plan = {長さ: (公開だけ勝ち, 業者だけ勝ち, 残りの値の差の合計)}。通し番号 i の (公開, 業者)"""
    lose, gain, rest = plan[n]; m = 200 - lose - gain; return (1, 0) if i < lose else (0, 1) if i < lose + gain else (20, 20 - rest // m - (i - lose - gain < rest % m))
ON = {30: (20, 20, 200), 60: (18, 12, 0), 300: (13, 7, 0)}; PAST = {30: (20, 21, 202), 60: (7, 0, 0), 300: (10, 11, 0)}   # 200 通貨 × 日での線: G −0.1 pip = 値の差の合計 −200、勝率 −3pt = 6、一致 80/85/90% = 40/30/20
half = lambda d, p, du: ((1.9, 1.9) if LD.index(d) % 2 == 0 else (1.5, 1.5)) if du == "30S" else (1.85, 1.85) if du in ("1M", "5M") else usual(p, du)   # 30 秒は 20 日が 1.90、19 日が 1.50 → 真ん中は 1.90(平均なら 1.7)
R, W, V = world("L", lambda i, n, o: split(n, i, ON), LD, flat(200), half, split=True); lists(R, "ldn", D(2027, 1, 5), lambda p, du: (1.5, 1.5)); lists(R, "ldn", D(2026, 12, 31), lambda p, du: (1.5, 1.5))   # 期間より前(ロンドンの 1/4 と 12/30)の一覧は数えない
SEEN.clear(); o = go("L", R); check("L 線の上(G −0.1 pip・勝率 −3pt・一致 80/85/90%・倍率 1.90/1.85/1.85)は合格。「_b」に分かれた記録も読む", same(o, [W[n] for n in (30, 60, 300)]) and marks(o) == ["○○○○"] * 3 and last(o) == "合格" and [w[:2] for w in W.values()] == [(200, 800)] * 3)
R, W, V = world("L", lambda i, n, o: split(n, i, PAST), LD, flat(200), lambda d, p, du: (1.84, 1.84) if du == "5M" else half(d, p, du)); o = go("L", R); check("L 線を少し越えたら不合格: 30 秒は G と一致、1 分は勝率、5 分は一致と倍率", same(o, [W[n] for n in (30, 60, 300)]) and marks(o) == ["×○×○", "○×○○", "○○××"] and last(o) == "不合格")
R, W, V = world("L", lambda i, n, o: split(n, i, {**ON, 60: (10, 21, 0)}), LD, flat(200)); o = go("L", R); check("L 1 つの長さだけが落ちたら(1 分の一致 84.5%)、その長さだけを使わない", marks(o) == ["○○○○", "○○×○", "○○○○"] and last(o) == "合格(1 分だけは使わない)")
R, W, V = world("L", lambda i, n, o: ((1, .5), (.5, 1), (.9, .9), (20, 20))[i % 4], LD); o = go("L", R); check("L 勝ちは 0.1 pip から(0.05・0.09 pip は勝ちに数えない)", same(o, [W[n] for n in (30, 60, 300)]) and W[30][2:4] == (sum(4 for i in range(234) if i % 4 in (1, 3)), sum(4 for i in range(234) if i % 4 in (0, 3))))
for n, w in ((150, "合格"), (149, "確かめられず")): R, W, V = world("L", lambda i, n, o: (20, 20), LD, flat(n)); check(f"L {n} 通貨 × 日 → {w}", last(o := go("L", R, final=True)) == w and counts(o)[0][0] == n)
R, W, V = world("L", lambda i, n, o: (20, 20), LD, flat(149)); SEEN.clear(); check("L 足りなければ、--final が無い時は数えない", stop(z := go("L", R)) and "要る数 150" in z)
short = lambda *ns: lambda i, n, o: None if n in ns and i < 100 else (20, 20)
for ns, pay, w in (((300,), usual, "合格(5 分だけは使わない)"), ((60, 300), usual, "確かめられず"), ((300,), lambda p, du: (1.5, 1.5) if du == "30S" else usual(p, du), "不合格"), ((60, 300), lambda p, du: (1.5, 1.5) if du == "30S" else usual(p, du), "不合格")):
    R, W, V = world("L", short(*ns), LD, pay=lambda d, p, du: pay(p, du)); check(f"L 本数の足りない長さ {ns}{'・30 秒は不合格' if pay is not usual else ''} → {w}", last(go("L", R, final=True)) == w)
def nth(i, o): return i * 13 + o + 20                  # F の通し番号(36 通貨 × 日 × 13 = 468 回)
def some(plan): return lambda i, n, o: (1, 0) if nth(i, o) < plan.get(n, (0, 0))[0] else (0, 1) if nth(i, o) < sum(plan.get(n, (0, 0))) else (20, 20)
low = lambda d, p, du: (1.95, 1.90) if du == "30S" else (1.95, 1.85)   # F は下を買うので、下の倍率だけを見る
R, W, V = world("F", some({30: (58, 35), 60: (46, 24), 180: (23, 23)}), FX, pay=low); [lists(R, "fix", d, lambda p, du: (1.5, 1.5)) for d in wd(D(2026, 12, 1), D(2027, 1, 4))]
o = go("F", R); check("F 線のすぐ内側(勝率 −4.9pt・一致 80.1/85.0/90.2%)は合格", same(o, [W[n] for n in (30, 60, 180)]) and marks(o) == ["○○○○"] * 3 and last(o) == "合格" and W[30][:2] == (36, 468))
R, W, V = world("F", some({30: (47, 47), 60: (36, 35), 180: (36, 11)}), FX, pay=lambda d, p, du: (1.95, 1.84) if du == "1M" else low(d, p, du)); o = go("F", R); check("F 線のすぐ外側: 30 秒は一致、1 分は一致と倍率(下だけ安い)、3 分は勝率と一致", same(o, [W[n] for n in (30, 60, 180)]) and marks(o) == ["○○×○", "○○××", "○××○"] and last(o) == "不合格")
for days, drop, w in ((FX[-8:], (), "合格"), (FX[-8:], ((FX[-3], "EURJPY"),), "確かめられず")): R, W, V = world("F", lambda i, n, o: (20, 20), days, drop=drop); check(f"F {24 - len(drop)} 通貨 × 日 → {w}", last(go("F", R, final=True)) == w)
three = lambda lose, gain, rest: lambda i, n, o: split(15, i, {15: (lose, gain, rest)})
R, W, V = world("A", three(17, 13, 96), LD, flat(200), lambda d, p, du: (1.95, 1.95)); f = table(bars7(V)); o = go("A", R, fxcm=f); check("A 線の上(G −0.05 pip・勝率 −2pt・一致 85%・どの通貨も 1.95)は (a)〜(d) が ○", same(o, [W[15]]) and marks(o) == ["○○○○"] and last(o) == "合格" and abs(W[15][5] + .05) < 1e-9)
R, W, V = world("A", three(18, 13, 96), LD, flat(200), lambda d, p, du: (1.95, 1.95) if p != "NZDJPY" else (1.9, 1.9)); o = go("A", R, fxcm=table(bars7(V))); check("A 線を少し越えたら (a)〜(d) が ×(倍率は NZDJPY だけ 1.90)", same(o, [W[15]]) and marks(o) == ["××××"] and last(o) == "不合格" and "NZDJPY 1.9" in o)
for n, w in ((150, "合格"), (149, "確かめられず")): R, W, V = world("A", lambda i, n, o: (20, 20), LD, flat(n)); o = go("A", R, fxcm=table(bars7(V)), final=True); check(f"A {n} 通貨 × 日 → {w}", last(o) == w and counts(o)[0][0] == n)
R, W, V = world("A", lambda i, n, o: (20, 20), LD, pay=lambda d, p, du: None if (p, du) == ("NZDJPY", "15S") else usual(p, du)); SEEN.clear(); check("A 1 つの通貨だけ 15 秒の倍率が無ければ、名指しして止まる", stop(z := go("A", R, fxcm=table(bars7(V)))) and "倍率の記録が無い通貨 NZDJPY" in z)
def gone(d, p, U, B): (d, p) == (LD[3], "GBPJPY") and U.clear()
R, W, V = world("A", lambda i, n, o: (20, 20), LD, more=gone); SEEN.clear(); check("A ティックが無い 通貨 × 日を名指しして止まる", stop(z := go("A", R, fxcm=table(bars7(V)))) and f"{LD[3]:%m/%d} GBPJPY" in z)
R, W, V = world("L", lambda i, n, o: (20, 20), LD, more=gone); SEEN.clear(); check("L ティックが無い所を名指しして止まる", stop(z := go("L", R)) and f"{LD[3]:%m/%d} GBPJPY" in z); check("L --final なら、ある分で数える", last(o := go("L", R, final=True)) == "合格" and counts(o)[0][0] == 233)
R, W, V = world("L", lambda i, n, o: (20, 20), LD[:-1]); SEEN.clear(); check("L 最後の日が無い → 数えない", stop(z := go("L", R)) and "最後の日の記録が無い" in z)
def old(d, p, U, B):   # 業者の値は 5.000 秒前まで、公開の値は 20 秒前まで数える
    if p == "USDJPY": B[15.0] = B.pop(20)
    if p == "EURJPY": B[14.999] = B.pop(20)
    if p == "GBPJPY": del U[20]
    if p == "AUDJPY": del U[20]; U[-1] = U.pop(0)
R, W, V = world("A", lambda i, n, o: (20, 20), LD[-2:], more=old); o = go("A", R, fxcm=table(bars7(V)), final=True); check("値の古さの線: 業者 5.000 秒は数え 5.001 秒は数えない、公開 20 秒は数え 21 秒は数えない", counts(o)[0][:2] == (12, 2 * 6 * 3 - 4))
for w, res in ((1194, "合格"), (1193, "不合格")):   # 128 日 × 18 回 = 2,304 回。分岐の平均 49.80% に + 2pt = 1,193.4 勝
    R, W, V = world("A", lambda i, n, o: (1, 1) if i * 3 + (o - 20) // 5 < w else (0, 0), BD); o = go("B", R, fxcm=table(bars7(V))); z = re.search(r"1 日の値の平均 ([+-][\d.]+)pt\(128 日.*?勝率 (\d+)/2304 .*→ (\S+)", o); check(f"B {w} 勝 → {res}", bool(z) and z[2] == str(w) and z[3] == res and abs(float(z[1]) - 100 * (w / 2304 - (3 / 2.05 + 7.5) / 18)) < .00051)
for n, w in ((100, "合格"), (99, "確かめられず")): R, W, V = world("A", lambda i, n, o: (1, 1), BD[:n]); check(f"B {n} 日 → {w}", f"({n} 日" in (o := go("B", R, fxcm=table(bars7(V)), final=True)) and f"→ {w}" in o)
# ---- 合否に使わない一覧
hist = wd(D(2025, 6, 2), D(2027, 1, 4)); big = lambda d: LD.index(d) % 3 != 1; W0 = lambda i, n, o: ((20, 20) if n == 30 else (0, 0)) if o == 0 else (3, 3)
R, W, V = world("L", W0, LD); T = {}
for h, p in enumerate(P7):
    u = unit(p) / 10
    for d in hist: b = at0("L", d); T[(p, b - 1020)] = P7[p]; T[(p, b)] = P7[p] + 10 * u
    for d in LD: b = at0("L", d); g = 1 if (d.toordinal() + h) % 2 else -1; T[(p, b - 1020)] = P7[p]; T[(p, b)] = P7[p] + g * (20 if big(d) else 5) * u
check("L 表が古ければ、一覧が出ない日を知らせる", "--fxcm の表に値の無い日 39(01/05・" in said(Q.main, "L", R, R + "/t", fxcm=table({}, 2027)) and "値の無い日" not in said(Q.main, "L", R, R + "/t", fxcm=table(T)))
o = go("L", R, fxcm=table(T)); nb = sum(map(big, LD)); me = sum(big(d) for d in (D(2027, 1, 29), D(2027, 2, 26)))
check(f"L 大きい半分だけの一覧({nb} 日 × 7 通貨、月末 {me} 日)と Q264 (B) の形", f"Q245 の形(大きい半分、7 通貨、16:02:00): 30 秒 業者 {6 * nb}/{7 * nb}" in o and f"1 分 業者 0/{7 * nb}" in o and "月末でない日、0 通貨 × 日" in o and f"Q265 の形(月末だけ、大きい半分): 30 秒 業者 {6 * me}/{7 * me}" in o and f"+0秒 {nb}/{nb} = 100.0% +3秒 {nb}/{nb}" in o.split("Q264 (B)")[1])
m = nb - me; [T.__setitem__((p, at0("L", d)), P7[p] + (1 if (d.toordinal() + h) % 2 else -1) * 40 * unit(p) / 10) for h, p in enumerate(P7) for d in LD if big(d)]; z = go("L", R, fxcm=table(T)).split("Q278 の形")[1].splitlines()[0]
check(f"L ふだんの 4 倍動いた日の一覧(月末を抜いた {m} 日 × 7 通貨、+5・+10 秒)", f"、{7 * m} 通貨 × 日)" in z and all(f"{nm} {o} 業者 {6 * m}/{7 * m} = {100 * 6 / 7:.1f}% / 公開 {6 * m}/{6 * m} = 100.0%" in z for nm in ("30 秒", "1 分", "5 分") for o in ("+5秒", "+10秒")))
R, W, V = world("F", lambda i, n, o: (20, 20) if i % 2 else (0, 0), FX); T = {}; sp = {}
for i, d in enumerate(wd(D(2026, 12, 28), D(2027, 2, 25))): sp[d] = 6000 + (i % 3) * 50   # 3 日に 2 日上がる
for i, (d, p) in enumerate((d, p) for d in FX for p in list(P6)[:3]): T[(p, at0("F", d) - 1500)] = 150.; T[(p, at0("F", d))] = 150. + (.001 if i % 3 == 0 else -.001)   # 自分が 0.1 pip 上がったのは 3 つに 1 つ
j = TMP.name + "/spx.json"; json.dump({"chart": {"result": [{"timestamp": [int(dt.datetime(d.year, d.month, d.day, 14, 30, tzinfo=dt.timezone.utc).timestamp()) for d in sp], "indicators": {"quote": [{"close": list(sp.values())}]}}]}}, open(j, "w"))
up = lambda d: (z := [x for x in sp if x < d]) and sp[z[-1]] > sp[z[-2]]; pick = [i for i, (d, p) in enumerate((d, p) for d in FX for p in list(P6)[:3]) if up(d) or i % 3 == 0]; o = go("F", R, fxcm=table(T), spx=j)
check(f"F 条件つきの一覧({len(pick)} 通貨 × 日)", f"Q239 の条件つきの下({len(pick)} 通貨 × 日)" in o and f"30 秒 業者 {13 * sum(i % 2 for i in pick)}/{13 * len(pick)}" in o and 0 < len(pick) < 36)
check("F S&P500 が 2/25 まであれば知らせない。2/24 までなら知らせる", "出ないものがある" not in said(Q.main, "F", R, R + "/t", fxcm=table(T), spx=j) and (z := json.load(open(j))) and (z["chart"]["result"][0]["timestamp"].pop(), json.dump(z, open(j, "w")) or 1) and "--spx の最後の日が 2027-02-24" in said(Q.main, "F", R, R + "/t", fxcm=table(T), spx=j))
SEEN.clear(); open(j, "w").write('{"chart": {"result": [{"indicators": {}}]}}'); check("S&P500 のファイルがこわれていれば、数える前に止まる", "止まった" in go("F", R, fxcm=table(T), spx=j) and not SEEN)
R, W, V = world("A", lambda i, n, o: (20, 20), LD); c = TMP.name + "/h.csv"; H = "trade_action_id,contract,asset,selection,amount,payout_multiplier,strike,expiration_strike,income,status,state,start_time,expiration_time\n"; d = LD[4]; b = at0("A", d); s = V[(d, "EURJPY")]; opp, sam = ("LOW", "HIGH") if s[1] > s[0] else ("HIGH", "LOW")
row = lambda i, con, sel, x, y: f"{i},{con},{con[:6]},{sel},1,1.9,1,1,0,Closed,Won,{iso(x)},{iso(y)}\n"
open(c, "w").write(H + row(1, f"EURJPY|FE|1H|HIGHLOW|{opp}", opp, b + 25, b + 3600) + row(2, f"GBPJPY|FE|1H|HIGHLOW|{sam}", sam, b - 9000, b + 20) + row(3, f"EURJPY|FD|1M|HIGHLOW|{opp}", opp, b, b + 60))
o = go("A", R, fxcm=table(bars7(V)), trades=c); check("A 本番・お試しの脚と反対向きになる回(買う 25・30 秒の 2 回だけ。短い商品と、終わった脚は数えない)", "反対向きになる回 2/702。外すと(業者) 700/700" in o)
check("A 履歴が古ければ知らせる", "最後の取引が、最後の日より 3 日以上前" in said(Q.main, "A", R, R + "/t", fxcm=table(bars7(V)), trades=c)); open(c, "a").write(row(4, f"EURJPY|FE|1H|HIGHLOW|{opp}", opp, at0("A", LD[-1]) - 90000, at0("A", LD[-1]) - 86400)); check("A 履歴が新しければ知らせない", "最後の取引" not in said(Q.main, "A", R, R + "/t", fxcm=table(bars7(V)), trades=c))
SEEN.clear(); open(c, "w").write(H); check("履歴に使える行が無ければ、数える前に止まる", "使える行が 1 つも無い" in go("A", R, fxcm=table(bars7(V)), trades=c) and not SEEN)
# ---- 点検で足した分
# (1) pair-day mean first
R, W, V = world("L", lambda i, n, o: None if i % 2 and o < 10 else (1, 0) if i % 2 else (20, 20), LD); o = go("L", R, final=True); check("L 買う時刻の一部にしか値が無くても、1 通貨 × 日は 1 つと数える(一致 50%。回の数でならすと 80%)", same(o, [W[n] for n in (30, 60, 300)]) and o.count("(c) 一致 50.0% ×") == 3)
# (2) floor of the correlation
R, W, V = world("A", lambda i, n, o: (20, 20), LD); f = table(bars7(V)); keep = Q.lag
for v, w in ((.1, "○"), (.09, "×")): Q.lag = lambda *a, v=v: {L: v if L == 1 else 0. for L in range(-5, 16)}; o = go("A", R, fxcm=f); check(f"A 一番高い相関が {v} → (e) {w}", f"遅れ 1 秒 {w}" in o)
Q.lag = keep
# (4) L: direction from the public ticks even when a table is given
R, W, V = world("L", lambda i, n, o: (20, 20) if i % 3 else (-20, 20), LD); T = {}
for (d, p), v in V.items(): b = at0("L", d); T[(p, b - 1020)] = P7[p]; T[(p, b)] = P7[p] if p == "NZDJPY" else v[1] if (d.toordinal() + list(P7).index(p)) % 2 else 2 * v[0] - v[1]   # 表の動きは、半分は本当の向き、半分は逆(表の向きをそのまま使っても、裏返して使っても、数が変わる)
o = go("L", R, fxcm=table(T)); check("L の向きは、表を渡しても Deriv の値で決める", same(o, [W[n] for n in (30, 60, 300)]))
# (5) F: lists of every weekday of the period, not only the fixing days
R, W, V = world("F", lambda i, n, o: (20, 20), FX); [lists(R, "fix", d, lambda p, du: (1.5, 1.5)) for d in LD if d not in FX]; o = go("F", R); check("F の倍率は、期間の平日の一覧の全部から(ゴトー日だけではない)", o.count("倍率の真ん中 1.5 ×") == 3)
# (6) L: both sides of the contract count
R, W, V = world("L", lambda i, n, o: (20, 20), LD, pay=lambda d, p, du: (1.5, 1.9)); o = go("L", R); check("L の倍率は上と下の両方から", o.count("倍率の真ん中 1.7 ×") == 3)
# (7) direction from 0.1 pip on
def small(d, p, U, B):
    if (d, p) == (LD[0], "USDJPY"): U[-1020] /= 50     # 0.1 pip
    if (d, p) == (LD[0], "EURJPY"): U[-1020] /= 100    # 0.05 pip
R, W, V = world("L", lambda i, n, o: (20, 20), LD, more=small); o = go("L", R); check("L 向きは 0.1 pip から(0.05 pip は「動いていない」)", counts(o)[0][0] == 233 and "動いていない 1" in o)
R, W, V = world("A", lambda i, n, o: (20, 20), LD); T = bars7(V); b = at0("A", LD[0]); T[("USDJPY", b)] = T[("USDJPY", b - 900)] + (.001 if T[("USDJPY", b)] > T[("USDJPY", b - 900)] else -.001); T[("EURJPY", b)] = T[("EURJPY", b - 900)] + .0005
o = go("A", R, fxcm=table(T)); check("A 向きは 0.1 pip から(FXCM の表でも)", counts(o)[0][0] == 233 and "動いていない 1" in o)
# ---- 材料が足りない時は、名指しして止まる
R, A, G = make("A", LD); f = table({k: v for k, v in bars(A).items() if not (k[0] == "AUDJPY" and k[1] >= at0("A", D(2027, 2, 1)) - 1000)}); SEEN.clear(); check("A 1 つの通貨だけ、表に無い日が多ければ止まる", stop(z := go("A", R, fxcm=f)) and "AUDJPY 20 日" in z)
R, A, G = make("L", LD, skip=LD[5:17]); SEEN.clear(); check("L 業者の記録が届いていない日を名指しして止まる", stop(z := go("L", R)) and "業者の値の記録が無い日 12(01/12" in z)
R, A, G = make("L", LD); [os.remove(R + "/" + x) for x in sorted(os.listdir(R)) if x.startswith("short_payouts_demo_") and not x.startswith("short_payouts_demo_20270227")]; SEEN.clear(); check("L 倍率の一覧が 1 日分しか無ければ止まる", stop(z := go("L", R)) and "倍率の一覧がある日が 1 日しか無い" in z)
def early(d, p, U, B): p == "GBPJPY" and [U.pop(s) for s in list(U) if s > 200]
R, W, V = world("L", lambda i, n, o: (20, 20), LD, more=early); SEEN.clear(); check("L 5 分後のティックだけが無くても止まる", stop(z := go("L", R)) and "GBPJPY" in z)
# ---- 1 回だけ
with contextlib.redirect_stdout(io.StringIO()):
    try:
        with F.once("q266_L", D(2099, 1, 1), lambda: [], folder=TMP.name): pass
        e = ""
    except SystemExit as x: e = str(x)
check("決めた日より前は止まる", "まだ数えない" in e); check("本物の置き場では --try が動かない", "作り物" in said(lambda: F.once("q266_L", D(2020, 1, 1), lambda: [], True, made=["/"]).__enter__()))
check("最初に数えてよい日と、結果の名前", {k: (s["name"], str(s["first"])) for k, s in Q.SPEC.items()} == {"L": ("q266_L", "2027-02-27"), "F": ("q266_F", "2027-02-27"), "A": ("q276_A", "2027-02-27"), "B": ("q276_B", "2027-07-01")})
print(("全部 OK" if not NG else f"NG {len(NG)}: " + " / ".join(NG))); sys.exit(bool(NG))

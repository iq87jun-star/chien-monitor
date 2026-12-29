#!/usr/bin/env python3
"""Q233: 夜の円の 5:00 の脚(USDJPY・EURJPY・GBPJPY の上、判定 6:00 JST)を、定刻の 8 秒前から出し始める案の確かめ。登録文 = ideas.csv の Q233。

(a)(b) FXCM の 1 分足 15 年: 5:00 の直前・ちょうど・1 分後に買った時の勝率。  (c)(d) Deriv の公開のティック 1 年: 拒否の模型を入れて、いまの出し方(C)と案(P)で買える時刻と勝ち数。
金額は使わない。ネットワークは使わない。ティックの丸ごとは公開しない(--ticks・--judge に置き場所を渡す)。
使い方: python3 -I -B q233_five_oclock.py --fxcm DIR[,DIR...] --ticks DIR --judge DIR [--out DIR]
  --fxcm  = <通貨>_<年>_<週>.csv.gz の置き場(前に書いた方を優先)。--ticks = 5:00 の窓(定刻の 30 秒前〜120 秒後)の <frx通貨>.jsonl と、16:00 UTC の始値 ref.json。
  --judge = 6:00 の窓(判定の 5 秒前から)の <frx通貨>.jsonl(Q232 で固定したもの)。
"""
import argparse, bisect, csv, datetime as dt, glob, gzip, json, math, os, statistics as st
UTC = dt.timezone.utc; PAIRS = ("USDJPY", "EURJPY", "GBPJPY")   # この順 = コードが発注する順
LAT = 0.9; WAIT_OK = 6.0; WAIT_2ND = 2.0; GAP = 1.2; STALE = 15.0; LAST_SEND = 114.0; START_P = -8.0; ROUND = 2.4; UNTIL = 30.0
SECS = (-20, -8, -5, -3, -1, 0, 1, 3, 5, 10, 15, 20, 30, 45, 60, 90)
# 本番の 5:00 の発注の記録(v1.47 より後。応答の時刻 = 定刻からの秒、1 = 約定・0 = 拒否)。追補419 に書いた 8 本
LIVE = [("2026-12-09", "USDJPY", [(1.3, 0), (7.0, 1)]), ("2026-12-10", "USDJPY", [(1.1, 0), (6.5, 1)]), ("2026-12-14", "USDJPY", [(1.2, 0), (5.2, 1)]), ("2026-12-15", "USDJPY", [(3.6, 0), (11.4, 1)]),
        ("2026-12-17", "USDJPY", [(1.1, 0), (4.0, 1)]), ("2026-12-21", "USDJPY", [(1.0, 0), (3.9, 1)]), ("2026-12-21", "EURJPY", [(10.2, 0), (13.1, 1)]), ("2026-12-21", "GBPJPY", [(19.0, 0), (21.9, 0), (39.0, 1)])]
def skip_day(d):
    """業者が休み・短縮の日(UTC の日付): 12/23〜1/1 と、米国の感謝祭の木曜。"""
    if (d.month == 12 and d.day >= 23) or (d.month == 1 and d.day == 1): return True
    return d.month == 11 and d.weekday() == 3 and 22 <= d.day <= 28
def is_dst(d):
    """米国の夏時間の日か(3 月の第 2 日曜〜11 月の第 1 日曜の前日)。"""
    a = dt.date(d.year, 3, 8); a += dt.timedelta((6 - a.weekday()) % 7); b = dt.date(d.year, 11, 1); b += dt.timedelta((6 - b.weekday()) % 7); return a <= d < b
def pct(k, n): return f"{100*k/n:.1f}%" if n else "-"

# ---------- (a)(b) 1 分足
def load_pair(p, dirs):
    """{UTC の日付: {時×60+分: (始値, 終値)}}。中値 × 2000 の整数。16:00〜16:02・19:55〜20:02・20:55〜20:59 だけ。"""
    want = set(range(960, 963)) | set(range(1195, 1203)) | set(range(1255, 1260)); D = {}; seen = set()
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, p + "_*.csv.gz"))):
            b = os.path.basename(f)
            if b in seen: continue
            try: rows = gzip.open(f, "rt").read().splitlines()[1:]
            except Exception: continue
            seen.add(b)
            for r in rows:
                q = r.split(",")
                try: h, m = int(q[0][11:13]), int(q[0][14:16]); k = h * 60 + m
                except Exception: continue
                if k not in want: continue
                try: o = int(round((float(q[1]) + float(q[5])) * 1000)); c = int(round((float(q[4]) + float(q[8])) * 1000))
                except Exception: continue
                if o <= 0 or c <= 0: continue
                D.setdefault(dt.date(int(q[0][6:10]), int(q[0][0:2]), int(q[0][3:5])), {})[k] = (o, c)
    return D
def first_open(x, a, b): return next((x[k][0] for k in range(a, b + 1) if k in x), None)
def last_close(x, a, b): return next((x[k][1] for k in range(b, a - 1, -1) if k in x), None)
def part_a(dirs):
    R = []
    for p in PAIRS:
        for d, x in sorted(load_pair(p, dirs).items()):
            if d.weekday() > 3 or d.year < 2012 or skip_day(d): continue
            ref = first_open(x, 960, 962); e0 = first_open(x, 1200, 1202); em = last_close(x, 1195, 1199); e1 = last_close(x, 1195, 1200); e60 = x[1199][0] if 1199 in x else last_close(x, 1195, 1198); j = last_close(x, 1255, 1259)
            if None in (ref, e0, em, e1, e60, j) or not e0 < ref: continue
            R.append(dict(p=p, d=d, m60=int(j > e60), m0=int(j > em), z=int(j > e0), p60=int(j > e1)))
    def line(name, Q):
        n = len(Q); w = {k: sum(r[k] for r in Q) for k in ("m60", "m0", "z", "p60")}; days = {}
        for r in Q: days.setdefault(r["d"], []).append(r)
        def se(a, b): v = [sum(r[a] - r[b] for r in g) for g in days.values()]; return 100 * math.sqrt(sum(t * t for t in v)) / n if n else float("nan")   # 日ごとにまとめた標準誤差
        dm = 100 * (w["m0"] - w["z"]) / n; dp = 100 * (w["p60"] - w["z"]) / n
        print(f"  {name:12} {n:5} 本 | 1 分前 {pct(w['m60'],n)} | 直前 {pct(w['m0'],n)} | ちょうど {pct(w['z'],n)} | 1 分後 {pct(w['p60'],n)} | 直前 − ちょうど {dm:+.2f}pt(誤差 {se('m0','z'):.2f})| 1 分後 − ちょうど {dp:+.2f}pt(誤差 {se('p60','z'):.2f})"); return dm, dp
    print("(a)(b) FXCM の 1 分足。期間", min(r["d"] for r in R), "〜", max(r["d"] for r in R))
    al = line("3 通貨", R); per = [line(p, [r for r in R if r["p"] == p]) for p in PAIRS]; h1 = line("2012〜18", [r for r in R if r["d"].year <= 2018]); h2 = line("2019〜26", [r for r in R if r["d"].year >= 2019])
    line("冬時間", [r for r in R if not is_dst(r["d"])]); line("夏時間", [r for r in R if is_dst(r["d"])])
    a = al[0] >= -0.5 and all(x[0] >= -1.0 for x in per) and h1[0] >= -1.0 and h2[0] >= -1.0; b = al[1] <= -1.0 and h1[1] < 0 and h2[1] < 0
    print("  (a) 直前に買っても落ちない:", "満たす" if a else "満たさない", "| (b) 1 分遅れは損:", "満たす" if b else "満たさない"); return a, b

# ---------- (c)(d) ティック
def load_ticks(folder):
    W = {}
    for p in PAIRS:
        for l in open(os.path.join(folder, f"frx{p}.jsonl")):
            o = json.loads(l); W[(p, o["a"])] = (o["times"], [int(round(float(v) * 1000)) for v in o["prices"]])
    return W
class Night:
    """1 通貨・1 夜の窓。時刻は定刻からの秒。"""
    def __init__(s, p, T, win): s.p = p; s.t = [x - T for x in win[0]]; s.v = win[1]
    def at(s, x): i = bisect.bisect_right(s.t, x) - 1; return None if i < 0 else s.v[i]
    def rng(s, x):
        i = bisect.bisect_right(s.t, x - 5) - 1; j = bisect.bisect_right(s.t, x); v = s.v[max(i, 0):j]; return max(v) - min(v) if v else 0   # 0.001 円の単位(5 = 0.5 pip)
def sim_c(N, th):
    """いまの出し方: 定刻から 1 本ずつ。戻り値 = 通貨 → 約定した時刻(無ければ None)。"""
    F = {n.p: None for n in N}; ok = lambda n, x: n.rng(x) < th; t = 0.1; P = []
    for n in N:
        if ok(n, t + LAT): F[n.p] = t + LAT; t += LAT + WAIT_OK; continue
        t += LAT + WAIT_2ND
        if ok(n, t + LAT): F[n.p] = t + LAT; t += LAT + WAIT_OK; continue
        P.append(n); t += LAT + GAP
    return stale(F, P, t, ok)
def stale(F, P, t, ok):
    while P:
        t += STALE
        if t > LAST_SEND: break
        for n in list(P):
            if t > LAST_SEND: break
            if ok(n, t + LAT): F[n.p] = t + LAT; P.remove(n)
            t += LAT
            if P and n is not P[-1]: t += GAP
    return F
def sim_p(N, th, start=START_P):
    """案: 仲値と同じ出し方。start 秒から 1.2 秒おきに一巡し、拒否された脚だけを回る。定刻 +30 秒の後は、いまと同じ 15 秒おき。"""
    F = {n.p: None for n in N}; ok = lambda n, x: n.rng(x) < th; now = start; last = [start - GAP]; P = []; S = []
    def send():
        s = max(now, last[0] + GAP); last[0] = s; return s + LAT
    for n in N:
        now = send()
        if ok(n, now): F[n.p] = now
        else: P.append([n, 1])
    rounds = 1
    while P:
        rounds += 1; r0 = now
        for it in list(P):
            now = send(); it[1] += 1
            if ok(it[0], now): F[it[0].p] = now; P.remove(it)
            elif it[1] >= 20 or (it[1] >= 3 and now >= UNTIL): P.remove(it); S.append(it[0])
        if P and rounds >= 3 and now - r0 < ROUND: now = r0 + ROUND
    return stale(F, S, now, ok)
def part_c(tick_dir, judge_dir):
    W = load_ticks(tick_dir); J = load_ticks(judge_dir); ref = json.load(open(os.path.join(tick_dir, "ref.json"))); nights = {}; drop = []
    for (p, a), win in sorted(W.items(), key=lambda z: (z[0][1], PAIRS.index(z[0][0]))):
        T = a + 30; d = dt.datetime.fromtimestamp(T, UTC).date()
        if d.weekday() > 3 or skip_day(d): continue
        n = Night(p, T, win); jw = J.get((p, T + 3600 - 5)); jv = None
        if jw: k = bisect.bisect_right(jw[0], T + 3600) - 1; jv = jw[1][k] if k >= 0 else None
        r = ref.get(f"{p}_{d}"); c = n.at(-20)
        if None in (jv, r, c): drop.append((str(d), p, "判定" if jv is None else "4 時間前" if r is None else "条件の値")); continue
        n.j = jv; n.d = d
        if c < int(round(float(r) * 1000)): nights.setdefault(d, []).append(n)
    A = [n for g in nights.values() for n in g]; N = len(A)
    print(f"\n(c)(d) Deriv のティック。条件が成り立った {N} 本・{len(nights)} 夜({min(nights)} 〜 {max(nights)})。値が無くて外した {len(drop)} 本"); print("  外した本:", drop)
    print("  建てた秒ごと(並べるだけ): 秒 | 直前 5 秒の値幅 0.5 pip 以上 | 1.0 pip 以上 | 勝率")
    for s in SECS: print(f"   {s:+4d} | {pct(sum(n.rng(s) >= 5 for n in A), N):>6} | {pct(sum(n.rng(s) >= 10 for n in A), N):>6} | {pct(sum(n.j > n.at(s) for n in A), N):>6}")
    res = {}
    def score(sim, th, sel=None):
        T = []; w = 0; miss = 0; first = 0
        for g in nights.values():
            F = sim(g, th)
            for n in g:
                if sel and not sel(n): continue
                f = F[n.p]
                if f is None: miss += 1; continue
                T.append(f); w += n.j > n.at(f)
        return T, w, miss
    for th in (5, 10):
        print(f"  しきい値 {th/10} pip")
        for name, sel in [("全部", None)] + [(p, (lambda n, p=p: n.p == p)) for p in PAIRS] + [("冬", lambda n: not is_dst(n.d)), ("夏", lambda n: is_dst(n.d))]:
            m = sum(1 for n in A if not sel or sel(n)); out = []
            for lab, sim in (("C", sim_c), ("P", sim_p)):
                T, w, miss = score(sim, th, sel); out.append((T, w, miss))
                print(f"   {name:7} {lab}: {m} 本 | 約定の時刻 平均 {st.mean(T):+.1f} 秒・中央 {st.median(T):+.1f}・95% {sorted(T)[math.ceil(0.95*len(T))-1]:+.1f} | 定刻までに {pct(sum(t <= 0 for t in T), m)} | 買えず {miss} | 勝ち {w} = {pct(w, m)}")
            if name == "全部": res[th] = (st.mean(out[0][0]) - st.mean(out[1][0]), out[1][2] <= out[0][2], out[1][1] - out[0][1], m)
        for s in (-20.0, -12.0, -5.0, -3.0, 0.0):
            T, w, miss = score(lambda g, t, s=s: sim_p(g, t, s), th); print(f"   始める秒だけ変える(並べるだけ){s:+.0f}: 平均 {st.mean(T):+.1f} 秒・買えず {miss}・勝ち {w} = {pct(w, N)}")
    c = all(v[0] >= 5.0 and v[1] for v in res.values()); d = all(v[2] >= -0.01 * v[3] for v in res.values())
    print("  早くなる秒・勝ち数の差(P − C):", {k / 10: (round(v[0], 1), v[2]) for k, v in res.items()})
    print("  (c) 平均 5 秒以上早い・買えない本が増えない:", "満たす" if c else "満たさない", "| (d) 勝ち数が 1% より減らない:", "満たす" if d else "満たさない")
    print("  本番の記録との照らし合わせ(応答の時刻の直前 5 秒の値幅): ", end="")
    tab = {(o, t): 0 for o in (0, 1) for t in (0, 5, 10)}; k = 0
    for day, p, seq in LIVE:
        T = int(dt.datetime.fromisoformat(day + "T20:00:00+00:00").timestamp()); win = W.get((p, T - 30))
        if not win: continue
        n = Night(p, T, win)
        for x, o in seq: r = n.rng(x); tab[(o, 0)] += 1; tab[(o, 5)] += r >= 5; tab[(o, 10)] += r >= 10; k += 1
    print(f"{k} 回 | 拒否 {tab[(0,0)]} 回のうち 0.5 以上 {tab[(0,5)]}・1.0 以上 {tab[(0,10)]} | 約定 {tab[(1,0)]} 回のうち 0.5 以上 {tab[(1,5)]}・1.0 以上 {tab[(1,10)]}"); return c, d

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--fxcm", required=True); ap.add_argument("--ticks"); ap.add_argument("--judge"); a = ap.parse_args()
    r = list(part_a(a.fxcm.split(",")))
    if a.ticks: r += part_c(a.ticks, a.judge); print("\n答え:", "合格(提案する)" if all(r) else "不合格(いまのまま)", dict(zip("abcd", r)))

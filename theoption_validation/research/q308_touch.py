#!/usr/bin/env python3
"""Q308: ワンタッチ(買った時から N 分のあいだに 1 度でも線に触れたら 2.0 倍)で、仲値の直後の下を買う形。線の実物は知らないので、線がどこまで近ければ得かを数える(診断。合格は出さない)。登録の文は ideas.csv の Q308。
使い方: python3 -B q308_touch.py <q264_fetch_ticks.py の窓の置き場> <to_live.py のある場所> [--count] [--each]
読み方(計算の前に決めた分): s の 5 秒ごとの値 = その時までの最後の値(古さは問わない。値が来ないのは動いていないのと同じ)。窓の始まりにまだ値が無い刻みは飛ばす。 判定の時刻の値(10 秒以内)が無い回は、素の上下もワンタッチも数えない。 k は 0.01〜5.00 のうち 47% にいちばん近いもの(同じなら小さいほう)。 直近 3 年 = 2023-11-13 から。 4 つの長さの全部に判定の値がある回だけを数える。
--each = もう 1 つの読み方(別に書いた計算の読み方)。長さごとに、判定の値がある回を数える。s は、両端とも 10 秒以内の値がある 5 秒の刻みだけを使い、使った刻みの数で 15 分あたりに直す。"""
import sys, os, glob, csv, datetime as dt, collections, importlib.util
sys.dont_write_bytecode = True
import numpy as np
U = dt.timezone.utc; D = dt.date; R_ = os.path.dirname(os.path.abspath(__file__)); P3 = ("USDJPY", "EURJPY", "GBPJPY"); NS = (30, 60, 180, 300); SH = (-15, -10, -5, -3, 0, 3, 5, 10); Y3 = D(2023, 11, 13); TP = 2.0; PIP = 20; EACH = "--each" in sys.argv
def pay(p, n): return (2.0 if n == 30 else 1.95 if n == 60 else 1.90) if p == "USDJPY" else 1.95 if n == 30 else 1.90
def load(win, p):
    t, v = [], []
    for f in sorted(glob.glob(os.path.join(win, p + "_*.npz"))): z = np.load(f); t.append(z["t"].astype(np.int64)); v.append(z["b"].astype(np.int64) + z["a"].astype(np.int64))
    t, v = np.concatenate(t), np.concatenate(v); o = np.argsort(t, kind="stable"); return t[o], v[o]
def one(t, v, d, sh):
    """その日の 1 回ぶん。返すのは (下の最大の動き, 上の最大の動き, 判定の時の下への動き) を長さごとに、と s〔pip、15 分あたり〕。値が足りなければ None"""
    b = int(dt.datetime(d.year, d.month, d.day, 0, 40, tzinfo=U).timestamp()) * 1000; t0 = b + 900000 + sh * 1000; lo, hi = np.searchsorted(t, [b, b + 1800000]); T, V = t[lo:hi], v[lo:hi]
    def at(x, old=10000): i = int(np.searchsorted(T, x, "right")) - 1; return None if i < 0 or x - T[i] > old else int(V[i])
    e = at(t0)
    if e is None: return None
    g = b + 5000 * np.arange(0, (t0 - b) // 5000 + 1); i = np.searchsorted(T, g, "right") - 1; w = V[i[i >= 0]]; m = np.diff(w); part = (900000 / (t0 - b)) ** .5
    if EACH: ok = (i >= 0) & (g - T[np.maximum(i, 0)] <= 10000); m = np.diff(V[np.maximum(i, 0)])[ok[1:] & ok[:-1]]; part = (180 / max(1, len(m))) ** .5
    if (m != 0).sum() < 30: return None
    s = float(np.sqrt((m.astype(float) ** 2).sum()) / PIP * part); o = {}; a = int(np.searchsorted(T, t0, "right"))
    for n in NS:
        q = at(t0 + n * 1000); z = V[a:int(np.searchsorted(T, t0 + n * 1000, "right"))]
        if q is None and not EACH: return None
        o[n] = None if q is None else (e - int(z.min()) if len(z) else 0, int(z.max()) - e if len(z) else 0, e - q)
    return o, s
def line(k, s, n): return np.maximum(2, 2 * np.ceil(10 * k * s * (n / 900) ** .5 - 1e-9)).astype(np.int64)   # 0.1 pip に切り上げた距離(20 = 1 pip の整数)
def fit(rows, n, goal):
    rows = [r for r in rows if r[0][n]]; s = np.array([r[1] for r in rows]); dn = np.array([r[0][n][0] for r in rows]); up = np.array([r[0][n][1] for r in rows]); ks = np.arange(1, 501) / 100; P = np.array([((dn >= line(k, s, n)).mean() + (up >= line(k, s, n)).mean()) / 2 for k in ks]); i = int(np.argmin(np.round(np.abs(P - goal), 12))); return float(ks[i]), float(P[i])
def zday(x, day):
    g = collections.defaultdict(float)
    for a, b in zip(x, day): g[b] += a
    w = np.array(list(g.values())); return w.sum() / np.sqrt((w ** 2).sum()) if len(w) and (w ** 2).sum() else float("nan")
def build(win, ops):
    sp = importlib.util.spec_from_file_location("to_live", os.path.join(ops, "to_live.py")); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L); K = collections.defaultdict(set)
    for r in csv.DictReader(open(os.path.join(R_, "data", "q239_rounds.csv"), encoding="utf-8-sig")): K[r["pair"]].add(D.fromisoformat(r["day"]))
    G, O = {}, {}
    for p in P3:
        t, v = load(win, p); days = sorted({D(1970, 1, 1) + dt.timedelta(int(x)) for x in np.unique(t // 86400000)}); have = [d for d in days if d.weekday() < 5]
        for sh in SH:
            G[p, sh] = [(d, x) for d in have if d in K[p] for x in [one(t, v, d, sh)] if x]; O[p, sh] = [(d, x) for d in have if L.is_bizday(d) and not L.is_gotobi(d) for x in [one(t, v, d, sh)] if x] if sh in (0, -10) else []
    return G, O
def main():
    G, O = build(sys.argv[1], sys.argv[2]); print("回数", {p: (len(G[p, 0]), str(G[p, 0][0][0]), str(G[p, 0][-1][0])) for p in P3}, "ほかの平日", {p: len(O[p, 0]) for p in P3})
    if "--count" in sys.argv: return
    K = {(p, n, g): fit([x for _, x in O[p, 0]], n, g) for p in P3 for n in NS for g in (.47, .5, .45)}
    print("\n== k(ほかの平日の 9:55:00 に合わせたもの)。線の真ん中の距離は、ゴトー日の回の s で"); [print(f"  {p} {n:>3} 秒: 47% {K[p, n, .47][0]:.2f}({100 * K[p, n, .47][1]:.1f}%)・50% {K[p, n, .5][0]:.2f}・45% {K[p, n, .45][0]:.2f} | 距離の真ん中 {np.median([line(K[p, n, .47][0], np.array([x[1]]), n)[0] for _, x in G[p, 0]]) / PIP:.1f} pip(直近 3 年 {np.median([line(K[p, n, .47][0], np.array([x[1]]), n)[0] for d, x in G[p, 0] if d >= Y3]) / PIP:.1f})") for p in P3 for n in NS]
    def rows(sh, n, goal=.47, pairs=P3, src=G, since=None):
        """(日, 素の上下のもうけ, ワンタッチのもうけ, 素の勝ち, 触れた, 上側に触れた)"""
        o = []
        for p in pairs:
            k = K[p, n, goal][0]
            for d, (x, s) in src[p, sh]:
                if since and d < since or not x[n]: continue
                l = int(line(k, np.array([s]), n)[0]); w, h, u = x[n][2] >= 2, x[n][0] >= l, x[n][1] >= l; o.append((d, pay(p, n) * w - 1, TP * h - 1, w, h, u))
        return o
    def say(nm, o):
        if not o: print(f"  {nm}: 回なし"); return None
        a = np.array([x[1:] for x in o], float); dd = [x[0] for x in o]; r = dict(n=len(o), hl=a[:, 0].mean(), t=a[:, 1].mean(), w=a[:, 2].mean(), h=a[:, 3].mean(), u=a[:, 4].mean()); r["z"] = zday(a[:, 1] - a[:, 0], dd); print(f"  {nm}: {r['n']} 回 素の上下 {100 * r['w']:.1f}%(もうけ {100 * r['hl']:+.1f}) | 触れた {100 * r['h']:.1f}%(もうけ {100 * r['t']:+.1f}) 差 {100 * (r['t'] - r['hl']):+.1f} z {r['z']:.2f} | 上側に触れた {100 * r['u']:.1f}%"); return r
    print("\n== 乙(47% に合わせた線)で 9:55:00 に下を買う"); A = {(n, j): say(f"{n:>3} 秒 {'直近 3 年' if j else '全期間'}", rows(0, n, since=Y3 if j else None)) for n in NS for j in (0, 1)}
    print("\n== 9:54:50 に買う"); B = {(n, j): say(f"{n:>3} 秒 {'直近 3 年' if j else '全期間'}", rows(-10, n, since=Y3 if j else None)) for n in NS for j in (0, 1)}
    print("\n== 答え")
    for n in (60, 180, 300):
        a = all(A[n, j]["t"] - A[n, j]["hl"] >= .05 - 1e-12 for j in (0, 1)); b = A[n, 1]["t"] >= .10 - 1e-12; c = all(B[n, j]["t"] >= B[n, j]["hl"] - 1e-12 for j in (0, 1)); print(f"  {n // 60} 分: (a) {'○' if a else '×'} (b) {'○' if b else '×'} (c) {'○' if c else '×'} → {'満たす' if a and b and c else '満たさない'}")
    print("\n== 並べるだけ: 50%・45% に合わせた線"); [say(f"{int(100 * g)}% {n:>3} 秒 {'直近 3 年' if j else '全期間'}", rows(0, n, g, since=Y3 if j else None)) for g in (.5, .45) for n in NS for j in (0, 1)]
    print("\n== 並べるだけ: 買う時刻をずらす(線はその時刻の値から)"); [say(f"{sh:+d} 秒 {n:>3} 秒 {'直近 3 年' if j else '全期間'}", rows(sh, n, since=Y3 if j else None)) for n in NS for sh in SH for j in (0, 1)]
    print("\n== 並べるだけ: 通貨ごと"); [say(f"{p} {n:>3} 秒 {'直近 3 年' if j else '全期間'}", rows(0, n, pairs=(p,), since=Y3 if j else None)) for p in P3 for n in NS for j in (0, 1)]
    print("\n== 並べるだけ: 年ごと"); [say(f"{y} {n:>3} 秒", [x for x in rows(0, n) if x[0].year == y]) for n in (60, 180, 300) for y in range(2012, 2027)]
    print("\n== 並べるだけ: ゴトー日でない平日の下"); [say(f"{n:>3} 秒 {'直近 3 年' if j else '全期間'}", rows(0, n, src=O, since=Y3 if j else None)) for n in NS for j in (0, 1)]
    print("\n== 甲(決まった距離)。h0 = 期待値が 0 以上のいちばん遠い線、h1 = 素の上下以上のいちばん遠い線(pip)")
    for nm, ps in (("3 通貨", P3),) + tuple((p, (p,)) for p in P3):
        for j in (0, 1):
            c = []
            for n in NS:
                m = [(x[n][0], pay(p, n) * (x[n][2] >= 2) - 1) for p in ps for d, (x, s) in G[p, 0] if x[n] and (not j or d >= Y3)]; dn = np.array([q[0] for q in m]); hl = np.mean([q[1] for q in m]); e = np.array([TP * (dn >= 2 * i).mean() - 1 for i in range(1, 201)]); f = lambda lim: max([i for i in range(1, 201) if e[i - 1] >= lim - 1e-12], default=0) / 10; c.append(f"{n} 秒 h0 {f(0):.1f} h1 {f(hl):.1f}")
            print(f"  {nm} {'直近 3 年' if j else '全期間'}: " + "・".join(c))
if __name__ == "__main__": main()

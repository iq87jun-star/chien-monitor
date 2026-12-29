"""Q234: 今の本番の形を、欠けていた 2026-05〜08 を Deriv の公開の 1 分足で埋めて、直近 12 か月を通しで数える(見張り。登録文 = ideas.csv の Q234)。
脚・条件・額は q229 の段 1 と同じ(q125・q126・q185 の定義をそのまま動かす)。値は FXCM の 1 分足の中値。FXCM に 1 本も無い「通貨 × UTC の日」だけ、Deriv の足の始値で埋める。
買えない日(q203 と同じ): 12/24・12/25・12/31・1/1 は全部の脚、12/23〜12/30 と感謝祭の木・金は夜の脚と EURAUD を外す。
使い方: python3 -I -B q234_last_year_filled.py --fxcm DIR[,DIR...] --deriv DIR[,DIR...] --ops <to_live.py の場所> --work <作業フォルダ(値の下ごしらえを置く)> [--check <Q231 の賭けの一覧 CSV>]
 --check は、埋めずに 2026-08-28 まで数えて、Q229・Q231 の一覧と脚ごとの本数・勝ち数が同じかだけを見る(直近 12 か月の数字は出さない)。
出すのは本数・勝率・比だけ(金額は出さない)。発注・設定には触らない。"""
import sys, os, io, csv, gzip, glob, json, argparse, contextlib, collections, datetime as dt
sys.dont_write_bytecode = True
A = argparse.ArgumentParser(); [A.add_argument("--" + k, required=k != "check") for k in ("fxcm", "deriv", "ops", "work", "check")]; A = A.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__)); GSPC = os.path.join(HERE, "calendars", "gspc_daily.json"); DAY = dt.timedelta(days=1); D = dt.date
P = ("USDJPY", "EURJPY", "GBPJPY", "AUDUSD", "EURUSD", "GBPUSD", "USDCHF", "USDCAD")
W12, W24, HOLE, OLD, END = (D(2025, 12, 29), D(2026, 12, 21)), (D(2024, 12, 22), D(2026, 12, 21)), (D(2026, 5, 4), D(2026, 8, 7)), (D(2012, 1, 2), D(2025, 12, 28)), D(2026, 12, 21)
WANT = {"%02d:%02d" % (h, m) for h in range(24) for m in (0, 1, 2)} | {"00:%02d" % m for m in (30, 31, 32, 55, 56, 57)} | {"01:%02d" % m for m in (5, 6, 7)} | {"20:%02d" % m for m in range(55, 60)}      # q125 と同じ
def load_fxcm():
    X = {p: {} for p in P}; seen = {p: set() for p in P}; done = set()
    for folder in A.fxcm.split(","):
        for p in P:
            for f in sorted(glob.glob(os.path.join(folder, p + "_*.csv.gz"))):
                if os.path.basename(f) in done: continue      # 同じ名前のファイルは中身も同じ
                done.add(os.path.basename(f))
                try:
                    for r in csv.reader(gzip.open(f, "rt")):
                        if r and r[0][2:3] == "/":
                            seen[p].add(r[0][:10])
                            if r[0][11:16] in WANT: X[p][r[0][:16]] = (float(r[1]) + float(r[5])) / 2
                except (OSError, EOFError, ValueError): print("読めない:", f)
    return X, seen
def load_deriv(p, d):
    for folder in A.deriv.split(","):
        f = os.path.join(folder, "frx" + p, "%s.json.gz" % d)
        if os.path.exists(f): return {dt.datetime.fromtimestamp(c["epoch"], dt.timezone.utc).strftime("%m/%d/%Y %H:%M"): float(c["open"]) for c in json.load(gzip.open(f, "rt"))}
    return None
def cache(name, X): f = os.path.join(A.work, name); json.dump(X, open(f, "w")); return f
def bets(cache_file, end):
    """q185 → q126 → q125 をそのまま動かして、1 本ずつの並び [(群, 日, 額, 勝ち, 取り分)] を作る(q229 の段 1 と同じ。終わりの日だけ変える)。"""
    import builtins; LOG = []; ORIG = "def add(g,ds,stake,w,po): C[g][ds]+=stake*(po-1) if w else -stake"; OLDEND = "dt.date(2026,8,28)"; NEW = "dt.date(%d,%d,%d)" % (end.year, end.month, end.day)
    builtins.Q234 = (LOG, ORIG, OLDEND, NEW); path = os.path.join(HERE, "q185_v161_leg_by_leg.py"); src = open(path, encoding="utf-8").read(); src = src[:src.index('\nprint("== 群ごと')]
    hook = 'exec(src[:src.index("PER=((")])'; assert src.count(hook) == 1 and src.count(OLDEND) == 2
    src = src.replace(OLDEND, NEW).replace(hook, 'assert src.count(Q234[1])==1 and src.count(Q234[2])==1; src=src.replace(Q234[1],Q234[1]+"; Q234[0].append((g,ds,stake,bool(w),po))").replace(Q234[2],Q234[3]); exec(src[:src.index("PER=((")])')
    env = {"__file__": path, "__name__": "part"}; keep = sys.argv; sys.argv = ["q185", "x", "x", cache_file, GSPC, GSPC, A.ops]
    with contextlib.redirect_stdout(io.StringIO()): exec(compile(src, "q185", "exec"), env)
    sys.argv = keep; B = [(g, D.fromisoformat(d), s, w, po - 1) for g, d, s, w, po in LOG if g not in ("月曜", "EURGBP", "AUDJPY02 それ以外")]
    for k in ("EU00", "EU02", "EU05", "GB00", "GB02", "GB05"): B += [(k, D.fromisoformat(d), 16700.0, v > 0, 0.95) for d, v in env["C"]["候補 " + k].items()]
    return B, env
FX, SEEN = load_fxcm()
if A.check:
    B, _ = bets(cache("x_check.json", FX), D(2026, 8, 28)); N = collections.Counter(g for g, *_ in B); K = collections.Counter(g for g, _, _, w, _ in B if w); n = collections.Counter(); k = collections.Counter()
    for r in csv.DictReader(open(A.check, encoding="utf-8")):
        if r["layer"] == "1": n[r["group"]] += 1; k[r["group"]] += r["win"] == "1"
    for g in sorted(set(N) | set(n)): print("%-14s ここ %d 本 %d 勝 | Q231 の一覧 %d 本 %d 勝 %s" % (g, N[g], K[g], n[g], k[g], "" if (N[g], K[g]) == (n[g], k[g]) else "← 違う"))
    sys.exit(0)
# ---------- 穴を埋める(FXCM に 1 本も無い 通貨 × 日)
FILL = {p: [] for p in P}; NONE = {p: [] for p in P}; ONLY = {p: {} for p in P}; d = W12[0]
while d <= END + DAY:
    if d.weekday() < 5:
        for p in P:
            c = load_deriv(p, d)
            if c: ONLY[p].update({t: v for t, v in c.items() if t[11:] in WANT})
            if d.strftime("%m/%d/%Y") not in SEEN[p]:
                if c: FILL[p].append(d); FX[p].update({t: v for t, v in c.items() if t[11:] in WANT})
                else: NONE[p].append(d)
    d += DAY
print("埋めた日:", " / ".join("%s %d 日(%s〜%s)" % (p, len(v), min(v), max(v)) for p, v in FILL.items() if v)); print("どちらにも無い日:", {p: [str(x) for x in v] for p, v in NONE.items() if v})
B, ENV = bets(cache("x_filled.json", FX), END); BD, _ = bets(cache("x_deriv.json", ONLY), END)
def thanks(y): d = D(y, 11, 1); d += dt.timedelta(days=(3 - d.weekday()) % 7 + 21); return d
def skip(g, d):
    if (d.month, d.day) in ((12, 24), (12, 25), (12, 31), (1, 1)): return True
    return (g not in ("仲値",) and not g.startswith("月末")) and ((d.month == 12 and 23 <= d.day <= 30) or d in (thanks(d.year), thanks(d.year) + DAY))
B = [b for b in B if not skip(b[0], b[1])]; BD = [b for b in BD if not skip(b[0], b[1])]
# 夜の USDJPY は 3 本が 1 つの群なので、時刻ごとの並べ用に印を付ける(q126 は 15・17・20 時 UTC の順に足す)
at, last, hi, T = (ENV[k] for k in ("at", "last", "hi", "T"))
SIX = ("EU00", "EU02", "EU05", "GB00", "GB02", "GB05"); GROUPS = [("夜の USDJPY 3 本", ("USDJPY",), .5128), ("夜の EURJPY・GBPJPY 6 本", SIX, .5128), ("AUDJPY 2:00", ("AUDJPY02 下げた日",), .5128), ("仲値", ("仲値",), .5405), ("EURAUD 8:00", ("EURAUD",), .5128), ("月末", ("月末の直前 3", "月末 USDCHF", "月末の直後"), .5263)]
NIGHT = ("夜の円 10 本まとめ", ("USDJPY", "AUDJPY02 下げた日") + SIX, .5128); ALL = ("全部", tuple({b[0] for b in B}), None)
def cut(S, gs, w): return [b for b in S if b[0] in gs and w[0] <= b[1] <= w[1]]
def rate(S):
    n = len(S); k = sum(b[3] for b in S)
    if not n: return 0, 0, None, None
    p = k / n; by = collections.defaultdict(float)
    for b in S: by[b[1]] += b[3] - p
    return n, k, p, sum(v * v for v in by.values()) ** .5 / n      # 誤差は日ごとにまとめる
def rare(S, gs, now):
    """2012-01〜2025-12 の、月の初めから 12 か月の窓(1 か月ずつずらす)の勝率のうち、いまの勝率以下の割合。"""
    m = collections.defaultdict(lambda: [0, 0])
    for b in S:
        if b[0] in gs and b[1].year <= 2025: x = m[b[1].year * 12 + b[1].month - 1]; x[0] += b[3]; x[1] += 1
    r = []
    for s in range(2012 * 12, 2025 * 12 + 1):
        k = sum(m[s + i][0] for i in range(12) if s + i in m); n = sum(m[s + i][1] for i in range(12) if s + i in m)
        if n: r.append(k / n)
    return 100 * sum(v <= now + 1e-12 for v in r) / len(r), min(r)
f = lambda S: (lambda n, k, p, e: "%4d 本 %4d 勝 %s" % (n, k, "-" if p is None else "%.1f%%(誤差 %.1f)" % (100 * p, 100 * e)))(*rate(S))
print("\n(1)(2) 群 | 2012〜2025 | 直近 24 か月 | 直近 12 か月 | 12 か月の中で 穴だけ | 穴のほか | 珍しさ(下から %、過去の窓の最低)| 損益分岐 | Deriv の値だけの直近 12 か月")
ANS = {}
for nm, gs, be in GROUPS + [NIGHT, ALL]:
    now = rate(cut(B, gs, W12)); h = cut(B, gs, HOLE); rest = [b for b in cut(B, gs, W12) if not HOLE[0] <= b[1] <= HOLE[1]]; q = rare(B, gs, now[2]); p24 = rate(cut(B, gs, W24))[2]
    ANS[nm] = be and (now[2] < be and p24 < be + .03, q[0] < 5)
    print("  %s | %s | %s | %s | %s | %s | %.1f%%(最低 %.1f%%)| %s | %s" % (nm, f(cut(B, gs, OLD)), f(cut(B, gs, W24)), f(cut(B, gs, W12)), f(h), f(rest), q[0], 100 * q[1], "-" if be is None else "%.2f%%" % (100 * be), f(cut(BD, gs, W12))))
print("\n(並べるだけ)夜の 9 本 = 3 通貨 × 3 時刻。直近 12 か月 | 直近 24 か月 | 2012〜2025")
CELL = {}; d = OLD[0]
while d <= END:
    if d.weekday() < 4 and not skip("USDJPY", d):
        for p in P[:3]:
            c = last(p, d)
            for h in (15, 17, 20):
                b, q = at(p, T(d, h)), at(p, T(d, h - 4))
                if b and q and c and b < q: CELL.setdefault((p, h), []).append((p, d, 0, hi(p, b, c), 0))
    d += DAY
row = lambda nm, S: print("  %-12s %s | %s | %s" % (nm, *[f([b for b in S if w[0] <= b[1] <= w[1]]) for w in (W12, W24, OLD)]))
for (p, h), S in CELL.items(): row("%s %d:00" % (p, (h + 9) % 24), S)
for h in (15, 17, 20): row("3 通貨 %d:00" % ((h + 9) % 24), sum((CELL[(p, h)] for p in P[:3]), []))
print("  月ごと(夜の円 10 本まとめ、直近 12 か月): " + " ".join("%s %d/%d" % (m, k, n) for m, (k, n) in sorted({m: (sum(b[3] for b in S), len(S)) for m in {str(b[1])[:7] for b in cut(B, NIGHT[1], W12)} for S in [[b for b in cut(B, NIGHT[1], W12) if str(b[1])[:7] == m]]}.items())))
# ---------- (3) 全体の損益(額は比だけ)
def path(S, w, k, half):
    """w の初めを 0 から。1 日ごとに足して、紙の上の累計の落ち込みで翌日から半分(q229 の rule と同じ)。返す = (年の利益, 最大の落ち込み, 半分の日の割合, 最後の落ち込み)"""
    by = collections.defaultdict(float)
    for g, d, s, win, po in S:
        if w[0] <= d <= w[1]: v = s * ((1.34 if g == "仲値" else k) / 2.67); by[d] += v * po if win else -v
    c = pk = real = top = low = 0.0; h = False; nh = n = 0; d = w[0]
    while d <= w[1]:
        v = by.get(d, 0.0); real += v * (.5 if h else 1); top = max(top, real); low = max(low, top - real); n += 1; nh += h; c += v; pk = max(pk, c); h = True if pk - c > half else False if pk - c <= half / 2 else h; d += DAY
    return real / (n / 365.25), low, nh / n, top - real
print("\n(3) 全体の損益(落ち込みで半分にする決まり込み)。形 | 年の利益 ÷ 2012〜2025 の平均 | 最大の落ち込み ÷ 50 万円 | 半分になっていた日 | 期間の終わりの落ち込み ÷ 50 万円 | 穴の 14 週の損益 ÷ 15 年の平均の 14 週ぶん(決まりなし)")
for nm, k, half in (("50 万円版(1/2 からの予定)", 2.23, 272000.0), ("今の掛け金", 1.34, 163200.0)):
    a = path(B, OLD, k, half); b = path(B, W12, k, half); no = path(B, OLD, k, 1e18)[0]; ho = path(B, HOLE, k, 1e18)[0]
    print("  %s | %.2f | %.2f(過去 14 年の最大 %.2f)| %.0f%% | %.2f | %.2f" % (nm, b[0] / a[0], b[1] / 5e5, a[1] / 5e5, 100 * b[2], b[3] / 5e5, ho / no)); ANS[nm] = (b[0] / a[0] < 2 / 3, b[1] > 5e5)
print("\n答え"); [print("  %s: %s" % (g, "止める・下げる案を出す" if v[0] else "今のまま") + ("・過去に無い不調" if v[1] else "")) for g, v in ANS.items() if v and g not in ("50 万円版(1/2 からの予定)", "今の掛け金")]
print("  50 万円版: 年の利益が平均の 2/3 未満 %s・落ち込みが 50 万円超 %s" % ANS["50 万円版(1/2 からの予定)"])

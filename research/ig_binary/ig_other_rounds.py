"""IG 証券 2 時間物の他の回号で優位があるか(Q067 の続き)。Dukascopy 1 時間足のミッド(bid と ask の始値の平均)。
回号は NY 時間で固定: NY 11,13,15,17,19,21,23,1,3,5,7,9 時開始(冬の JST 01,03,...,23 時)。判定 = 2 時間後の足の始値。同値は負け。
損益分岐 53%(購入価格 53 と仮定)。前半 = 2021-11 まで。
型(先に決めたもの):
 A 時刻だけ HIGH / LOW(全回号 × 4 通貨)
 B 直前 4 時間に下げた → HIGH(Q067 の型。照合用)
 C 直前 4 時間に上げた → LOW(B の鏡)
 D ゴトー日(5・10・15・20・25・末日、土日は前倒し)の USDJPY: JST 07→09・09→11 の回、HIGH / LOW、前の 2 時間の騰落つき
 E 月曜の最初の回(JST 09:00 開始、冬)に円クロス HIGH: 全週 / 金曜に下げた週
 F 月末最終営業日のロンドン 16:00 の値決め: 直前の回(NY 09→11)と直後の回(NY 11→13)、USDJPY・EURUSD、S&P500 の月間騰落で向き
"""
import csv, gzip, datetime as dt, math, collections, sys
from zoneinfo import ZoneInfo
D = sys.argv[1]; NY = ZoneInfo("America/New_York"); JST = ZoneInfo("Asia/Tokyo"); UTC = dt.timezone.utc
BE = 0.53; H = "2021-12"
def load(p, ask=True):
    def rd(f):
        m = {}
        for r in csv.DictReader(gzip.open(f, "rt")):
            if float(r["volume"]) > 0: m[r["timestamp"][:13]] = float(r["open"])
        return m
    b = rd(f"{D}/{p}_hour.csv.gz")
    if not ask: return b
    a = rd(f"{D}/{p}_hour_ask.csv.gz")
    return {k: (b[k] + a[k]) / 2 for k in b if k in a}
PAIRS = ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY")
P = {p: load(p) for p in PAIRS}; P["EURUSD"] = load("EURUSD", ask=False)
def px(p, t): return P[p].get(t.astimezone(UTC).strftime("%Y-%m-%d %H"))
def st(v, be=BE):
    if len(v) < 40: return None
    w = [x for _, x in v]; a = [x for d, x in v if d < H]; b = [x for d, x in v if d >= H]
    yr = collections.defaultdict(list)
    for d, x in v: yr[d[:4]].append(x)
    ybe = sum(1 for y in yr.values() if len(y) >= 10 and sum(y) / len(y) < be)
    r = sum(w) / len(w)
    return dict(wr=100 * r, a=100 * sum(a) / max(1, len(a)), b=100 * sum(b) / max(1, len(b)), z=(r - be) / math.sqrt(be * (1 - be) / len(w)), n=len(w), ybe=ybe, ny=len(yr))
def fmt(s): return "%.1f%% (%.1f/%.1f) z%.1f n%d 割れ%d/%d" % (s["wr"], s["a"], s["b"], s["z"], s["n"], s["ybe"], s["ny"])
days = [dt.date(2016, 1, 4) + dt.timedelta(days=i) for i in range((dt.date(2026, 8, 31) - dt.date(2016, 1, 4)).days)]
NYH = (11, 13, 15, 17, 19, 21, 23, 1, 3, 5, 7, 9)
def rounds():
    """NY 日付 d の各回号。開始(aware)を返す。NY 金 15:00 以降の回と NY 日曜 19:00 より前は無し。"""
    for d in days:
        for h in NYH:
            nd = d + dt.timedelta(days=1) if h < 11 else d   # NY 11 時開始を 1 日の起点に
            s = dt.datetime(nd.year, nd.month, nd.day, h, tzinfo=NY)
            wd = s.weekday()
            if wd == 5 or (wd == 4 and h >= 15) or (wd == 6 and h < 19): continue
            yield s
R = list(rounds())
def jst(s): return s.astimezone(JST)
def winter_jst_label(s):
    # 冬の JST での名前(NY 時刻 + 14 時間)
    return "%02d:00" % ((s.hour + 14) % 24)
res = collections.defaultdict(list)
for s in R:
    e = s + dt.timedelta(hours=2)
    for p in PAIRS:
        a, b, q = px(p, s), px(p, e), px(p, s - dt.timedelta(hours=4))
        if not (a and b): continue
        k = (winter_jst_label(s), p); d = str(jst(s).date())
        res[("A-HIGH",) + k].append((d, b > a)); res[("A-LOW",) + k].append((d, b < a))
        if q:
            if a < q: res[("B 下げ→HIGH",) + k].append((d, b > a))
            if a > q: res[("C 上げ→LOW",) + k].append((d, b < a))
print("== A/B/C: 全回号 × 4 通貨(基準: 全体・前半・後半とも 56% 以上、z 3.5 以上。△ = 54.5% 以上・z 2.5 以上)")
cnt = collections.Counter()
for key in sorted(res, key=lambda k: (k[0], k[1], k[2])):
    s = st(res[key])
    if not s: continue
    cnt[key[0]] += 1
    star = "★" if min(s["wr"], s["a"], s["b"]) >= 56 and s["z"] >= 3.5 else ("△" if min(s["wr"], s["a"], s["b"]) >= 54.5 and s["z"] >= 2.5 else "")
    if star: print(star, key[0], "冬 JST", key[1], "開始", key[2], fmt(s))
print("見たセル数:", dict(cnt))

# D ゴトー日
def gotobi(d):
    import calendar
    last = calendar.monthrange(d.year, d.month)[1]
    targets = [5, 10, 15, 20, 25, last]
    out = set()
    for t in targets:
        x = dt.date(d.year, d.month, t)
        while x.weekday() >= 5: x -= dt.timedelta(days=1)
        out.add(x)
    return d in out
print("\n== D: ゴトー日の USDJPY(JST の朝の回。夏は 1 時間早い)")
for jh in (7, 9):
    v = collections.defaultdict(list)
    for s in R:
        j = jst(s)
        if s.hour != {7: 17, 9: 19}[jh]: continue   # NY 17 = 冬 JST 07 / NY 19 = 冬 JST 09
        if j.weekday() > 4: continue
        a, b, q = px("USDJPY", s), px("USDJPY", s + dt.timedelta(hours=2)), px("USDJPY", s - dt.timedelta(hours=2))
        if not (a and b): continue
        g = gotobi(j.date()); d = str(j.date())
        tag = "ゴトー日" if g else "他の日"
        v[(tag, "HIGH")].append((d, b > a)); v[(tag, "LOW")].append((d, b < a))
        if q and g:
            v[("ゴトー日・前 2h 上げ", "LOW")].append((d, b < a)) if a > q else v[("ゴトー日・前 2h 下げ", "HIGH")].append((d, b > a))
    for k in sorted(v):
        s = st(v[k])
        if s: print("  冬 JST %02d:00 開始" % jh, k[0], k[1], fmt(s))

print("\n== E: 月曜の最初の回(冬 JST 09:00 開始 → 11:00)HIGH")
for p in PAIRS:
    allw, fd = [], []
    for s in R:
        j = jst(s)
        if j.weekday() != 0 or s.hour != 19: continue
        a, b = px(p, s), px(p, s + dt.timedelta(hours=2))
        fri = (j - dt.timedelta(days=3)).date()
        f1 = px(p, dt.datetime(fri.year, fri.month, fri.day, 16, tzinfo=NY)); f0 = px(p, dt.datetime(fri.year, fri.month, fri.day, 16, tzinfo=NY) - dt.timedelta(days=1))
        if not (a and b): continue
        allw.append((str(j.date()), b > a))
        if f1 and f0 and f1 < f0: fd.append((str(j.date()), b > a))
    print(" ", p, "全週", fmt(st(allw)), "| 金曜に下げた週", fmt(st(fd)))

print("\n== F: 月末最終営業日のロンドン 16:00(= NY 11:00)の値決めの前後の回")
spx = {}
for r in csv.DictReader(open(f"{D}/US500_day.csv")):
    if float(r["volume"]) > 0 or True: spx[r["timestamp"][:10]] = float(r["close"])
def spx_month(y, m):
    ks = sorted(k for k in spx if k[:7] == "%04d-%02d" % (y, m))
    pm = dt.date(y, m, 1) - dt.timedelta(days=1)
    kp = sorted(k for k in spx if k[:7] == "%04d-%02d" % (pm.year, pm.month))
    if not ks or not kp: return None
    # 値決めの日の前日までの月間騰落(当日の終値はまだ無い)
    return 100 * (spx[ks[-2]] / spx[kp[-1]] - 1) if len(ks) >= 2 else None
import calendar
F = collections.defaultdict(list)
for y in range(2016, 2027):
    for m in range(1, 13):
        last = dt.date(y, m, calendar.monthrange(y, m)[1])
        while last.weekday() >= 5: last -= dt.timedelta(days=1)
        if last > dt.date(2026, 8, 31): continue
        sm = spx_month(y, m)
        if sm is None: continue
        for nm, h0 in (("前の回 NY 09→11", 9), ("後の回 NY 11→13", 11)):
            s = dt.datetime(last.year, last.month, last.day, h0, tzinfo=NY)
            for p in ("USDJPY", "EURUSD"):
                a, b = px(p, s), px(p, s + dt.timedelta(hours=2))
                if not (a and b): continue
                usd_up = (b > a) if p == "USDJPY" else (b < a)
                regime = "株高の月" if sm > 0 else "株安の月"
                F[(nm, p, regime, "ドル高")].append((str(last), usd_up))
                F[(nm, p, regime, "ドル安")].append((str(last), not usd_up and a != b))
                if sm > 2.5: F[(nm, p, "株高 2.5% 超", "ドル高")].append((str(last), usd_up))
for k in sorted(F):
    v = F[k]
    if len(v) < 20: continue
    w = sum(x for _, x in v) / len(v); a = [x for d, x in v if d < H]; b = [x for d, x in v if d >= H]
    print("  %s %s %s %s: %.1f%% (%.1f/%.1f) n%d z%.1f" % (k + (100 * w, 100 * sum(a) / max(1, len(a)), 100 * sum(b) / max(1, len(b)), len(v), (w - BE) / math.sqrt(BE * (1 - BE) / len(v)))))

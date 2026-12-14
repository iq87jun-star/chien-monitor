"""Q153(Deriv の調査の一部・ユーザー依頼 2026-12-14「条件なしまたは逆方向にいった場合の成績も合わせて」): 今の脚の形を、条件あり / 条件なし(全部の日)/ 条件の逆の日、
それぞれ上を買った場合(Rise)と下を買った場合(Fall)の 15 年の勝率にする(FXCM 1 分足の中値、2012-01〜2026-08、同値は負け)。Deriv は向きで倍率が違うので、
損益分岐 = 1 / 倍率 と比べる材料にする。Deriv の形に合わせ、仲値は 09:55 → 10:10 の 15 分。
使い方: python3 -I q153_uncond_reverse.py <q125_cache.json> <q147_cache.json> <to_live.py のある場所>
"""
import sys, json, math, datetime as dt, collections
C1, C2, OPS = sys.argv[1:4]; X = json.load(open(C1)); N = json.load(open(C2)); sys.path.insert(0, OPS); import to_live as L
SYN = {"AUDJPY": ("AUDUSD", "USDJPY", 1), "EURAUD": ("EURUSD", "AUDUSD", -1)}
def raw(src, p, k):
    if p in SYN:
        a, b, s = SYN[p]; x, y = src[a].get(k), src[b].get(k); return (x * y if s > 0 else x / y) if x and y else None
    return src[p].get(k)
def at(p, t, n=3, src=X):
    for i in range(n):
        v = raw(src, p, (t + dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def last(p, d):
    for m in (59, 58, 57, 56, 55):
        v = raw(X, p, d.strftime("%m/%d/%Y") + " 20:%02d" % m)
        if v: return v
dg = lambda p: 3 if p.endswith("JPY") else 5
T = lambda d, h, m=0: dt.datetime(d.year, d.month, d.day, h, m)
R = collections.defaultdict(lambda: [0, 0, 0])   # (脚, 状態) → [本数, 上で勝ち, 下で勝ち]
def add(leg, state, b, c, p):
    for st in (state, "条件なし(全部の日)"):
        r = R[(leg, st)]; r[0] += 1; r[1] += round(c, dg(p)) > round(b, dg(p)); r[2] += round(c, dg(p)) < round(b, dg(p))
d = dt.date(2012, 1, 2)
while d <= dt.date(2026, 8, 28):
    wd = d.weekday()
    if wd < 4:   # 判定が同じ日の 21:00 UTC(月〜木の UTC = 火〜金の JST)
        for p, hs in (("USDJPY", (15, 17, 20)), ("AUDJPY", (17,))):
            c = last(p, d)
            for h in hs:
                b, q = at(p, T(d, h)), at(p, T(d, h - 4))
                if b and q and c: add("%s %02d:00 JST → 06:00" % (p, (h + 9) % 24), "直前 4 時間に下げた日" if b < q else "下げていない日", b, c, p)
    if wd in (1, 2, 3):   # EURAUD 08:00 JST(火〜木)= 前日 23:00 UTC → 当日 21:00 UTC
        t1 = T(d, 21) - dt.timedelta(hours=22); t0 = t1 - dt.timedelta(hours=4); b, q, c = at("EURAUD", t1), at("EURAUD", t0), last("EURAUD", d); a1, a0 = at("AUDUSD", t1), at("AUDUSD", t0)
        if b and q and c and a1 and a0: add("EURAUD 08:00 JST → 翌 06:00", "上げた日 × 豪ドル安(今の条件)" if (b > q and a1 < a0) else "それ以外の日", b, c, "EURAUD")
    if wd < 5:
        for p in ("USDJPY", "EURJPY", "GBPJPY"):
            b, c, q = at(p, T(d, 0, 55), src=N), at(p, T(d, 1, 10), src=N), at(p, T(d, 0, 30), src=N)
            if b and c:
                add("仲値の時刻 09:55 → 10:10(15 分)", "ゴトー日" if L.is_gotobi(d) else "ゴトー日以外", b, c, p)
                if L.is_gotobi(d) and q: R[("仲値の時刻 09:55 → 10:10(15 分)", "  ゴトー日 × 直前に上げ" if b > q else "  ゴトー日 × 直前に下げ")] = [x + y for x, y in zip(R[("仲値の時刻 09:55 → 10:10(15 分)", "  ゴトー日 × 直前に上げ" if b > q else "  ゴトー日 × 直前に下げ")], [1, round(c, 3) > round(b, 3), round(c, 3) < round(b, 3)])]
    d += dt.timedelta(days=1)
be = lambda w: 1 / w if w else float("nan")
print("脚 | 状態 | 本数 | 上(Rise)の勝率 | 下(Fall)の勝率 | 上が損益分岐になる倍率 | 下が損益分岐になる倍率")
for (leg, st), (n, u, dn) in sorted(R.items()):
    if n < 30: continue
    print("%s | %s | %d | %.1f%% | %.1f%% | %.3f | %.3f" % (leg, st, n, 100 * u / n, 100 * dn / n, be(u / n), be(dn / n)))

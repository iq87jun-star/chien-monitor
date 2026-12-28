"""USDJPY spot value-date calendar and roll day-count n (calendar only; reads no price data).
Usage: python3 -I -B valuedate_cal.py <out_dir> [policy_rates.json]
Convention A (registered): trade date T = every Mon-Fri (NY date).  T+1 = next Tokyo business day after T
(US holidays ignored).  Spot V(T) = first day after T+1 that is a business day in BOTH Tokyo and New York.
n(d) = (V(next Mon-Fri after d) - V(d)).days = days rolled at NY 17:00 of NY date d.
Convention B (shown only): spot = first day after T that has >=2 Tokyo business days and >=1 NY business day
strictly between... i.e. needs one clear NY business day too (alternative reading of 'one clear working day for USD').
"""
import sys, json, datetime as dt, collections
D = dt.date; ONE = dt.timedelta(days=1)
def nth(y, m, wd, k): a = D(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (k - 1))
def equinox(y, spring): return int((20.8431 if spring else 23.2488) + 0.242194 * (y - 1980) - (y - 1980) // 4)
_JP = {}
def jp_holidays(y):
    if y in _JP: return _JP[y]
    H = {D(y, m, d) for m, d in ((1, 1), (2, 11), (4, 29), (5, 3), (5, 4), (5, 5), (11, 3), (11, 23))}
    if y >= 2016: H.add(D(y, 8, 11))            # Mountain Day from 2016
    if y <= 2018: H.add(D(y, 12, 23))
    if y >= 2020: H.add(D(y, 2, 23))
    H |= {D(y, 3, equinox(y, True)), D(y, 9, equinox(y, False))}
    H |= {nth(y, 1, 0, 2), nth(y, 7, 0, 3), nth(y, 9, 0, 3), nth(y, 10, 0, 2)}
    if y == 2019: H |= {D(2019, 4, 30), D(2019, 5, 1), D(2019, 5, 2), D(2019, 10, 22)}
    if y == 2020: H -= {nth(y, 7, 0, 3), nth(y, 10, 0, 2), D(2020, 8, 11)}; H |= {D(2020, 7, 23), D(2020, 7, 24), D(2020, 8, 10)}
    if y == 2021: H -= {nth(y, 7, 0, 3), nth(y, 10, 0, 2), D(2021, 8, 11)}; H |= {D(2021, 7, 22), D(2021, 7, 23), D(2021, 8, 8)}
    for h in sorted(H):                          # substitute holiday: Sunday holiday -> next non-holiday day
        if h.weekday() == 6:
            x = h + ONE
            while x in H: x += ONE
            H.add(x)
    a, b = nth(y, 9, 0, 3), D(y, 9, equinox(y, False))
    if (b - a).days == 2: H.add(a + ONE)         # citizens' holiday between two holidays
    H |= {D(y, 1, 2), D(y, 1, 3), D(y, 12, 31)}  # bank holidays
    _JP[y] = H; return H
def jp_biz(d): return d.weekday() < 5 and d not in jp_holidays(d.year)
_US = {}
def us_holidays(y):
    if y in _US: return _US[y]
    S = {nth(y, 1, 0, 3), nth(y, 2, 0, 3), nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)}
    m = D(y, 5, 31); S.add(m - dt.timedelta(days=m.weekday()))
    for mm, dd in ((1, 1), (7, 4), (11, 11), (12, 25)) + (((6, 19),) if y >= 2021 else ()):
        x = D(y, mm, dd); S.add(x + ONE if x.weekday() == 6 else x)   # Sunday -> Monday; Saturday: no shift (Fed)
    _US[y] = S; return S
def us_biz(d): return d.weekday() < 5 and d not in us_holidays(d.year)
def both(d): return jp_biz(d) and us_biz(d)
def spotA(t):
    x = t + ONE
    while not jp_biz(x): x += ONE
    x += ONE
    while not both(x): x += ONE
    return x
def spotB(t):   # needs additionally one clear NY business day strictly between T and spot
    x = spotA(t)
    while True:
        y = t + ONE; ok = False
        while y < x:
            if us_biz(y): ok = True
            y += ONE
        if ok and both(x): return x
        x += ONE
def nxt(d):
    x = d + ONE
    while x.weekday() >= 5: x += ONE
    return x
def n_roll(d, spot=spotA): return (spot(nxt(d)) - spot(d)).days
def us_dst(d):
    y = d.year; a = nth(y, 3, 6, 2); b = nth(y, 11, 6, 1); return a <= d < b
def rate(tab, c, d):
    v = None
    for ds, x in tab[c]:
        if ds <= d.isoformat(): v = x
    return v
OLD = {"USD": [["2008-12-17", 0.25]], "JPY": [["2010-10-06", 0.1]]}
def gap(tab, d): return round(rate(tab, "USD", d) - rate(tab, "JPY", d), 3)
def excluded(d): return (d.month == 12 and d.day >= 23) or (d.month == 1 and d.day <= 3)
if __name__ == "__main__":
    out = sys.argv[1]; RT = sys.argv[2] if len(sys.argv) > 2 else "/home/user/chien-monitor/theoption_validation/research/calendars/policy_rates.json"
    tab = json.load(open(RT))
    for c, v in OLD.items(): tab[c] = sorted(v + [x for x in tab[c] if x[0] > v[-1][0]])
    A, Z = D(2012, 1, 2), D(2026, 12, 31); WD = "月火水木金"
    rows = []; d = A
    while d <= Z:
        if d.weekday() < 5:
            n = n_roll(d); g = gap(tab, d)
            rows.append(dict(ny_date=d.isoformat(), wd=WD[d.weekday()], spot=spotA(d).isoformat(), n=n, nB=n_roll(d, spotB), gap=g, gate=g >= 2.0, excl=excluded(d), dst=us_dst(d),
                             entry_utc=(dt.datetime(d.year, d.month, d.day, 21 if us_dst(d) else 22, 0) - dt.timedelta(minutes=70)).strftime("%Y-%m-%d %H:%M")))
        d += ONE
    json.dump(rows, open(out + "/usdjpy_roll_n_2012_2026.json", "w"), ensure_ascii=False, indent=0)
    def tabulate(R, title):
        c = collections.Counter((r["wd"], min(r["n"], 7)) for r in R); ns = sorted({k[1] for k in c})
        print(title, "(%d 夜)" % len(R)); print("   曜日 | " + " ".join("n=%d" % x for x in ns))
        for w in WD: print("   %s   | " % w + " ".join("%4d" % c[(w, x)] for x in ns))
    tabulate(rows, "全部 2012-01-02〜2026-12-31 月〜金")
    G = [r for r in rows if r["gate"]]; tabulate(G, "門の中(金利差 2.0 以上)")
    M = [r for r in G if r["wd"] != "金" and not r["excl"]]; tabulate(M, "門の中・月〜木・12/23〜1/3 を除く")
    X = [r for r in G if r["wd"] != "金" and r["excl"]]; tabulate(X, "門の中・月〜木・12/23〜1/3(別に並べる)")
    print("門の期間:", [(a["ny_date"], b["ny_date"]) for a, b in zip(G, G[1:] + [None] if False else G[1:]) if False] or "", end="")
    seg = []; 
    for r in rows:
        if r["gate"] and (not seg or seg[-1][2] != "open"): seg.append([r["ny_date"], r["ny_date"], "open"])
        elif r["gate"]: seg[-1][1] = r["ny_date"]
        elif seg and seg[-1][2] == "open": seg[-1][2] = "closed"
    print([s[:2] for s in seg])
    sets = dict(
        skip=[r for r in M if r["wd"] == "水" and r["n"] <= 1],
        wed2=[r for r in M if r["wd"] == "水" and r["n"] == 2],
        wed3=[r for r in M if r["wd"] == "水" and r["n"] == 3],
        wed4=[r for r in M if r["wd"] == "水" and r["n"] >= 4],
        add_cal=[r for r in M if r["wd"] != "水" and r["n"] >= 3],
        ctrl=[r for r in M if r["wd"] != "水" and r["n"] == 1],
        mtt0=[r for r in M if r["wd"] != "水" and r["n"] == 0],
        mtt2=[r for r in M if r["wd"] != "水" and r["n"] == 2],
        diffAB=[r for r in M if r["n"] != r["nB"]])
    json.dump(sets, open(out + "/usdjpy_roll_sets.json", "w"), ensure_ascii=False, indent=0)
    for k, v in sets.items():
        print("\n[%s] %d 夜 年ごと: %s" % (k, len(v), " ".join("%s:%d" % (y, c) for y, c in sorted(collections.Counter(r["ny_date"][:4] for r in v).items()))))
        if len(v) <= 80: print("  " + " ".join("%s(%s,n%d%s)" % (r["ny_date"], r["wd"], r["n"], ",B%d" % r["nB"] if r["n"] != r["nB"] else "") for r in v))
    for k in ("skip", "wed4", "add_cal"):
        v = [r for r in X if (k == "skip" and r["wd"] == "水" and r["n"] <= 1) or (k == "wed4" and r["wd"] == "水" and r["n"] >= 4) or (k == "add_cal" and r["wd"] != "水" and r["n"] >= 3)]
        print("\n[年末 12/23〜1/3 の %s] %d 夜: " % (k, len(v)) + " ".join("%s(%s,n%d)" % (r["ny_date"], r["wd"], r["n"]) for r in v))
    print("\n2026-12-14〜12-31:", " ".join("%s(%s)→%s n%d" % (r["ny_date"][5:], r["wd"], r["spot"][5:], r["n"]) for r in rows if r["ny_date"] >= "2026-12-14"))
    wk = collections.defaultdict(int)
    for r in rows: wk[D.fromisoformat(r["ny_date"]).isocalendar()[:2]] += r["n"]
    print("週ごとの n の合計が 7 でない週:", [(k, v) for k, v in wk.items() if v != 7][:10])

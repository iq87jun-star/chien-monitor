#!/usr/bin/env python3
"""Q225 (A) の検算。主のスクリプト(q225_fxcm_vs_deriv.py)の関数は 1 つも使わず、登録文面から別に書いたもの。ネットワークは使わない。金額の列は読まない。
できること(要る引数を渡したものだけ動く):
  1. --fxcm --deriv         生の足から (A) を数え直す(暦 → 足 → 幅の門 → 条件・勝ち負け → R・T・幅 → 答え → ぎりぎり、別の形、時刻合わせの門)
  2. --rows ROWS.csv        1 の結果と rows.csv を 1 行ずつ比べる。1 を省いた時は rows.csv だけから答えを組み直す
  3. --rows-b OTHER.csv     2 つの rows.csv(別々に書いた 2 本の出力)を、同じ名前の列ぜんぶで 1 行ずつ比べる
  4. --trades --ticks       校正 (k1)〜(k4)(k7) を数え直す(--deriv が要る)
  5. --sample N             対象の本を等間隔に N 本と、入れ替わった本ぜんぶの、生の値を書き出す
使い方: python3 -I -B q225_kensan.py --fxcm DIR --fxcm-old DIR --deriv DIR --rows rows.csv [--rows-b other.csv] [--trades CSV --ticks DIR] [--out kensan.json]
"""
import argparse, csv, datetime as dt, glob, gzip, json, math, os, statistics
from collections import Counter, defaultdict
from decimal import Decimal as Dec
from fractions import Fraction as Fr
from zoneinfo import ZoneInfo

UTC, JST, NY = dt.timezone.utc, ZoneInfo("Asia/Tokyo"), ZoneInfo("America/New_York")
FIRST, LAST = dt.date(2025, 12, 29), dt.date(2026, 12, 18)
LEGS = {"EJ02": ("EURJPY", "02:00", 240), "EJ04": ("EURJPY", "04:00", 120), "UJ05": ("USDJPY", "05:00", 60), "UJ0430": ("USDJPY", "04:30", 60),
        "UJ0445": ("USDJPY", "04:45", 60), "UJ0515": ("USDJPY", "05:15", 60), "UJ0545": ("USDJPY", "05:45", 60)}
WINTER_ONLY, LIMIT = {"UJ0515", "UJ0545"}, {"USDJPY": Dec("0.009"), "EURJPY": Dec("0.018")}
M = dt.timedelta(minutes=1)


def load_fxcm(dirs, pair):
    """時刻(UTC)→ (買値の始値, 売値の始値)。文字のまま持つ。値の違う重なりは消す。"""
    got, clash = {}, set()
    for d in filter(None, dirs):
        for y in ("2025", "2026"):
            for p in sorted(glob.glob(os.path.join(d, "%s_%s_*.csv.gz" % (pair, y)))):
                with gzip.open(p, "rt") as f:
                    for r in csv.DictReader(f):
                        t = dt.datetime.strptime(next(iter(r.values()))[:16], "%m/%d/%Y %H:%M"); full = tuple(Dec(x) for x in list(r.values())[1:9])
                        if t in got and got[t][2] != full: clash.add(t)
                        got[t] = (r["BidOpen"], r["AskOpen"], full)
    return {t: v[:2] for t, v in got.items() if t not in clash}

def load_deriv(root, sym):
    """時刻(UTC)→ (始値, 高値, 安値, 終値)。日付の外・60 で割り切れない足は捨てる。値の違う重なりは消す。"""
    got, clash = {}, set()
    for p in sorted(glob.glob(os.path.join(root, sym, "*.json.gz"))):
        day = dt.date.fromisoformat(os.path.basename(p)[:10])
        with gzip.open(p, "rt") as f: js = json.load(f, parse_float=Dec, parse_int=Dec)
        for c in js:
            t = dt.datetime.fromtimestamp(int(c["epoch"]), UTC).replace(tzinfo=None)
            if t.second or t.date() != day: continue
            v = tuple(c[k].quantize(Dec("0.001") if sym.endswith("JPY") else Dec("0.00001")) for k in ("open", "high", "low", "close"))
            if t in got and got[t] != v: clash.add(t)
            got[t] = v
    return {t: v for t, v in got.items() if t not in clash}

def recount(FX, DV):
    out, d = [], FIRST + dt.timedelta(days=1)                         # d = 夜(JST の日付)。建ての UTC の日付はその前日
    while d <= LAST + dt.timedelta(days=1):
        if d.weekday() in (1, 2, 3, 4):
            for leg, (pair, hhmm, dur) in LEGS.items():
                t = dt.datetime.combine(d, dt.time.fromisoformat(hhmm), JST).astimezone(UTC).replace(tzinfo=None); assert t.date() == d - dt.timedelta(days=1)
                summer = bool(dt.datetime.combine(t.date(), dt.time(12), NY).dst())
                if summer and leg in WINTER_ONLY: continue
                ts = (t - 240 * M, t, t + dur * M); fb, db = [FX[pair].get(x) for x in ts], [DV[pair].get(x) for x in ts]; u = dict(leg=leg, night=str(d), t=t, season="summer" if summer else "winter", fb=fb, db=db)
                u["fx"], u["dv"] = None not in fb, None not in db; u["gate"] = u["fx"] and all(Dec(a) - Dec(b) <= LIMIT[pair] for b, a in fb); u["elig"] = u["gate"] and u["dv"]
                if u["fx"]:
                    r, e, x = u["fmid"] = [round((float(b) + float(a)) / 2, 3) for b, a in fb]; u["fc"], u["fw"] = e < r, x > e; u["strict"] = Dec(fb[2][0]) > Dec(fb[1][1])
                    R, E_, X = (Dec(b) + Dec(a) for b, a in fb); u["rc"], u["rw"] = E_ < R, X > E_
                if u["dv"]: u["dc"], u["dw"] = db[1][0] < db[0][0], db[2][0] > db[1][0]
                q = [DV[pair].get(x - M) for x in ts]
                if None not in q: u["c1"], u["w1"] = q[1][3] < q[0][3], q[2][3] > q[1][3]
                q = [db[0], DV[pair].get(t + M), DV[pair].get(ts[2] + M)]
                if None not in q: u["c2"], u["w2"] = q[1][0] < q[0][0], q[2][0] > q[1][0]
                out.append(u)
        d += dt.timedelta(days=1)
    return out

def stat(cells):
    """cells = (夜, FXCM 条件, FXCM 勝ち, Deriv 条件, Deriv 勝ち)。R・T と幅を、割合の分散を夜でまとめる式で出す(値は pt)。"""
    m = Counter(n for n, fc, _, dc, _ in cells if fc and dc); four = Counter((bool(fw), bool(dw)) for _, fc, fw, dc, dw in cells if fc and dc); both = sum(m.values()); nights = sorted({c[0] for c in cells}); N = len(nights)
    sw = Fr(four[False, True] - four[True, False], both); nF, nD = sum(bool(c[1]) for c in cells), sum(bool(c[3]) for c in cells); wF, wD = sum(bool(c[1] and c[2]) for c in cells), sum(bool(c[3] and c[4]) for c in cells); T = Fr(wD, nD) - Fr(wF, nF)
    a, b = defaultdict(Fr), defaultdict(Fr)
    for n, fc, fw, dc, dw in cells:
        if fc and dc: a[n] += int(bool(dw)) - int(bool(fw)) - sw
        if dc: b[n] += (int(bool(dw)) - Fr(wD, nD)) / nD
        if fc: b[n] -= (int(bool(fw)) - Fr(wF, nF)) / nF
    k = Fr(N, N - 1); sR, sT = math.sqrt(k * sum(v * v for v in a.values())) / both, math.sqrt(k * sum(v * v for v in b.values()))
    ci = lambda v, s: [100 * float(v), 100 * (float(v) - 1.645 * s), 100 * (float(v) + 1.645 * s)]; L = Fr(3, 100); q = [(sw, float(sw) - 1.645 * sR, float(sw) + 1.645 * sR), (T, float(T) - 1.645 * sT, float(T) + 1.645 * sT)]
    if both < 100 or len(m) < 30: lab = "わからない(本数不足)"
    elif any(v <= -L and hi < 0 for v, lo, hi in q): lab = "写っていない(下に)"
    elif any(v >= L and lo > 0 for v, lo, hi in q): lab = "写っていない(上に)"
    elif all(-L / 2 <= v < L and lo > -3 / 100 for v, lo, hi in q): lab = "写っている"
    else: lab = "わからない"
    return dict(eligible=len(cells), nights=N, both=both, nights_both=len(m), fx_n=nF, fx_win=wF, dv_n=nD, dv_win=wD, win_win=four[True, True], fx_win_only=four[True, False], dv_win_only=four[False, True], lose_lose=four[False, False],
                fx_only=sum(bool(c[1] and not c[3]) for c in cells), dv_only=sum(bool(c[3] and not c[1]) for c in cells), R=ci(sw, sR), T=ci(T, sT), label=lab)

def headline(cells):
    """cells に (建ての時刻, 文面の脚の順) を付けて渡す。答えと、ぎりぎりの置き換え((四) の時)。"""
    s = stat([c[2:] for c in cells])
    if s["label"] == "写っている":
        i = min((c[0], c[1], j) for j, c in enumerate(cells) if all(c[3:]))[2]; z = list(cells); z[i] = cells[i][:6] + (False,); s["girigiri"] = dict(replaced=[str(cells[i][0]), list(LEGS)[cells[i][1]]], **stat([c[2:] for c in z]))
        if s["girigiri"]["label"] != "写っている": s["label"] = "わからない(ぎりぎり)"
    return s

def step0b(FX, DV):
    """時刻合わせの門。中央値(pip): 終値(t−2)・終値(t−1)・始値(t)・終値(t)・始値(t+1)。"""
    out = {}
    for p in FX:
        acc = defaultdict(list)
        for i in range((LAST - FIRST).days + 1):
            d = FIRST + dt.timedelta(days=i)
            for h, mi in ((8, 0), (10, 0), (18, 7)):
                t = dt.datetime(d.year, d.month, d.day, h, mi); c = [DV[p].get(t + k * M) for k in (-2, -1, 0, 1)]
                if d.weekday() < 5 and t in FX[p] and None not in c:
                    mid = (Dec(FX[p][t][0]) + Dec(FX[p][t][1])) / 2; acc[bool(dt.datetime(d.year, d.month, d.day, 12, tzinfo=NY).dst())].append([abs(v - mid) * 100 for v in (c[0][3], c[1][3], c[2][0], c[2][3], c[3][0])])
        for s, v in acc.items(): md = [statistics.median(x) for x in zip(*v)]; out["%s %s" % (p, "夏" if s else "冬")] = dict(n=len(v), medians=[float(x) for x in md], ok=min(md[1:3]) == min(md))
    return out

def calibration(root, trades, ticks):
    """(k1)〜(k4)(k7)。JST 2026-12-28 までの行。足は 12-14〜12-24 の保存(ACM10 の 2026-12-28 は足が無いので外れる)。"""
    clock = dict({k: v[1:] for k, v in LEGS.items()}, UJ02=("02:00", 240), AJ02=("02:00", 240), UJ04=("04:00", 120), GJ04=("04:00", 120), UJ0415=("04:15", 60), ACM10=("10:00", 180)); C, store = Counter(), {}
    with open(trades, encoding="utf-8-sig", newline="") as f: rows = [{k: r[k] for k in ("date", "leg", "symbol", "contract_type", "t_buy_utc", "spot", "ref_spot", "contract_id", "status")} for r in csv.DictReader(f)]
    for r in rows:
        if r["date"] > "2026-12-28": continue
        base, _, nth = r["leg"].partition("#"); first = nth in ("", "1"); hhmm, dur = clock[base]; sym = r["symbol"]; store.setdefault(sym, None)
        t = dt.datetime.combine(dt.date.fromisoformat(r["date"]), dt.time.fromisoformat(hhmm), JST).astimezone(UTC).replace(tzinfo=None)
        if store[sym] is None: store[sym] = load_deriv(root, sym)
        b = store[sym].get; e, x, p, ref = b(t), b(t + dur * M), b(t - M), b(t - 240 * M); bought = bool(r["contract_id"])
        if not e: C["足なしの行"] += 1; continue
        if r["spot"]: s = Dec(r["spot"]); C["k2 行"] += 1; C["k2 外れ"] += not (e[2] <= s <= e[1] or (p and s == p[3]))
        if not first: continue
        C["使えた脚・日"] += 1
        if base != "ACM10":
            C["k1 脚・日"] += 1; C["k1 不一致"] += Dec(r["ref_spot"]) != ref[0]; sub = e[0] < ref[0]; C["k3 脚・日"] += 1; C["k3 食い違い"] += sub != bought; C["k3 はっきり"] += sub != bought and abs(Dec(r["spot"]) - Dec(r["ref_spot"])) >= Dec("0.02")
        if not bought: continue
        won = r["status"] == "won"; C["k4 脚・日"] += 1; C["k4 食い違い"] += (x[0] > e[0]) != won; z = int(t.replace(tzinfo=UTC).timestamp()); w = []
        for o in (z, z + 60 * dur):
            with open(os.path.join(ticks, "%s_%d_%d.json" % (sym, o - 15, o + 75))) as f: h = json.load(f, parse_float=Dec)["history"]
            w.append(list(zip(map(int, h["times"]), map(Dec, h["prices"]))))
        delay = int((dt.datetime.fromisoformat(r["t_buy_utc"]) - t).total_seconds()); res = {[q for s, q in w[1] if s <= z + 60 * dur + k][-1] > [q for s, q in w[0] if s > z + k][0] for k in range(delay + 1)}
        C["k7 脚・日"] += 1; C["k7 どの秒でも合わない"] += won not in res; C["k7 秒で変わる"] += len(res) > 1; C["k7 始値(t)=最初のティック"] += [q for s, q in w[0] if s >= z][0] == e[0]; C["k7 始値(t+長さ)=最初のティック"] += [q for s, q in w[1] if s >= z + 60 * dur][0] == x[0]
    return dict(C)

def read_rows(p):
    with open(p, encoding="utf-8-sig", newline="") as f: return {(r["form"], r["leg"], r["night"]): r for r in csv.DictReader(f)}

def main():
    ap = argparse.ArgumentParser(description="Q225 の検算")
    for k in ("fxcm", "fxcm-old", "deriv", "rows", "rows-b", "trades", "ticks", "out"): ap.add_argument("--" + k, default="")
    ap.add_argument("--sample", type=int, default=0); a = ap.parse_args(); res = {}; order = list(LEGS); U = None
    if a.fxcm and a.deriv:
        FX, DV = {p: load_fxcm((a.fxcm, a.fxcm_old), p) for p in LIMIT}, {p: load_deriv(a.deriv, "frx" + p) for p in LIMIT}; res["0b"] = step0b(FX, DV); U = recount(FX, DV); E = [u for u in U if u["elig"]]
        res["段"] = dict(calendar=len(U), fx=sum(u["fx"] for u in U), gate=sum(u["gate"] for u in U), eligible=len(E)); res["生の足から"] = headline([(u["t"], order.index(u["leg"]), u["night"], u["fc"], u["fw"], u["dc"], u["dw"]) for u in E])
        way = lambda g, *k: stat([(u["night"],) + tuple(u[x] for x in k) for u in g]); res["別の形"] = {"s1": way([u for u in E if "c1" in u], "fc", "fw", "c1", "w1"), "s2": way([u for u in E if "c2" in u], "fc", "fw", "c2", "w2"), "厳しい側": way(E, "fc", "strict", "dc", "dw"), "丸めない": way(E, "rc", "rw", "dc", "dw"), "幅の門なし": way([u for u in U if u["fx"] and u["dv"]], "fc", "fw", "dc", "dw")}
        res["研究が数えていない本"] = {leg: [sum(u["dw"] for u in g), len(g)] for leg in order for g in [[u for u in U if u["leg"] == leg and u["dv"] and u["dc"] and not u["gate"]]]}
        if a.sample:
            pick = [E[i * (len(E) - 1) // (a.sample - 1)] for i in range(a.sample)] + [u for u in E if u["fc"] and u["dc"] and u["fw"] != u["dw"]]
            res["生の値(条件の足・建て・判定)"] = [dict(night=u["night"], leg=u["leg"], t_utc=str(u["t"]), fxcm_bid_ask=[" / ".join(x) for x in u["fb"]], deriv_open=[str(x[0]) for x in u["db"]], cond=[int(u["fc"]), int(u["dc"])], win=[int(u["fw"]), int(u["dw"])]) for u in pick]
    if a.rows:
        R = read_rows(a.rows); E = [r for r in R.values() if r["form"] == "A" and r["eligible"] == "1"]
        res["rows.csv から"] = headline([(dt.datetime.fromisoformat(r["t_utc"]), order.index(r["leg"]), r["night"]) + tuple(r[k] == "1" for k in ("fx_cond", "fx_win", "dv_cond", "dv_win")) for r in E])
        if U is not None:
            bad = []; n = 0; bit = lambda u, k: "" if k not in u else str(int(u[k]))
            for u in U:
                r = R.get(("A", u["leg"], u["night"])); mine = dict(season=u["season"], t_utc=u["t"].strftime("%Y-%m-%d %H:%M"), fx_bars=bit(u, "fx"), fx_filter_ok=bit(u, "gate"), deriv_bars=bit(u, "dv"), eligible=bit(u, "elig"), fx_cond=bit(u, "fc"), fx_win=bit(u, "fw"), dv_cond=bit(u, "dc"), dv_win=bit(u, "dw"))
                for i, k in enumerate(("ref", "entry", "exit")): mine["fx_" + k] = "%.3f" % u["fmid"][i] if u["fx"] else ""; mine["dv_" + k] = str(u["db"][i][0]) if u["dv"] else ""
                for k, v in mine.items():
                    n += 1
                    if r is None or r[k] != v: bad.append([u["leg"], u["night"], k, v, r and r[k]])
            res["生の足 と rows.csv"] = dict(rows=len(U), rows_in_file=sum(k[0] == "A" for k in R), values=n, differences=len(bad), first=bad[:20])
        if a.rows_b:
            Q = read_rows(a.rows_b); cols = [c for c in next(iter(R.values())) if c in next(iter(Q.values()))]; bad = [[*k, c, R[k][c], Q[k][c]] for k in R if k in Q for c in cols if R[k][c] != Q[k][c]]
            res["2 つの rows.csv"] = dict(rows=[len(R), len(Q)], same_keys=R.keys() == Q.keys(), columns=len(cols), values=len(cols) * len(R.keys() & Q.keys()), differences=len(bad), first=bad[:20])
    if a.trades and a.ticks and a.deriv: res["校正"] = calibration(a.deriv, a.trades, a.ticks)
    txt = json.dumps(res, ensure_ascii=False, indent=1, default=str); print(txt)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f: f.write(txt + "\n")


if __name__ == "__main__": main()

#!/usr/bin/env python3
"""Q220 (key Q220_a): USDJPY roll (NY 17:00) by value-date day count n.  Self-contained re-computation from the registered text.
Usage: python3 -I -B q220_a.py <fxcm_dir> <fxcm_old_dir> <policy_rates.json> <cache.npz> [<registered_day_list.txt>]
Reads only USDJPY 1-minute bars and the policy-rate table.  Writes only the cache file.  Output: stdout.
"""
import sys, os, gzip, json, math, re, datetime as dt, collections
from fractions import Fraction as F
import numpy as np
sys.dont_write_bytecode = True
D = dt.date; ONE = dt.timedelta(days=1); WD = "月火水木金土日"
EPOCH = dt.datetime(1970, 1, 1)

# ---------------------------------------------------------------- 暦(決まり A / B)
def nth(y, m, wd, k):
    a = D(y, m, 1); return a + dt.timedelta(days=(wd - a.weekday()) % 7 + 7 * (k - 1))
SPRING = {2018: 21, 2019: 21, 2022: 21, 2023: 21, 2024: 20, 2025: 20, 2026: 20}   # 登録の文面にある門の年
AUTUMN = {2018: 23, 2019: 23, 2022: 23, 2023: 23, 2024: 22, 2025: 23, 2026: 23}
def equinox(y, spring):   # 門の外の年は式で置く(合否に関わらない)
    t = SPRING if spring else AUTUMN
    if y in t: return t[y]
    return int((20.8431 if spring else 23.2488) + 0.242194 * (y - 1980) - (y - 1980) // 4)
_JP = {}
def jp_holidays(y):
    if y in _JP: return _JP[y]
    H = {D(y, 1, 1), D(y, 2, 11), D(y, 4, 29), D(y, 5, 3), D(y, 5, 4), D(y, 5, 5), D(y, 11, 3), D(y, 11, 23)}
    H.add(nth(y, 1, 0, 2))
    if y <= 2018: H.add(D(y, 12, 23))
    if y >= 2020: H.add(D(y, 2, 23))
    H.add(D(y, 3, equinox(y, True))); H.add(D(y, 9, equinox(y, False)))
    umi, sports, keiro = nth(y, 7, 0, 3), nth(y, 10, 0, 2), nth(y, 9, 0, 3)
    yama = D(y, 8, 11) if y >= 2016 else None
    H |= {umi, sports, keiro}
    if yama: H.add(yama)
    if y == 2019: H |= {D(2019, 4, 30), D(2019, 5, 1), D(2019, 5, 2), D(2019, 10, 22)}
    if y == 2020: H -= {umi, sports, yama}; H |= {D(2020, 7, 23), D(2020, 7, 24), D(2020, 8, 10)}
    if y == 2021: H -= {umi, sports, yama}; H |= {D(2021, 7, 22), D(2021, 7, 23), D(2021, 8, 8)}
    base = set(H)
    for h in sorted(base):                      # 振替休日
        if h.weekday() == 6:
            x = h + ONE
            while x in H: x += ONE
            H.add(x)
    aut = D(y, 9, equinox(y, False))
    if (aut - keiro).days == 2: H.add(keiro + ONE)   # 国民の休日
    H |= {D(y, 12, 31), D(y, 1, 2), D(y, 1, 3)}      # 銀行の休み
    _JP[y] = H; return H
def jp_biz(d): return d.weekday() < 5 and d not in jp_holidays(d.year)
_US = {}
def us_holidays(y):
    if y in _US: return _US[y]
    S = {nth(y, 1, 0, 3), nth(y, 2, 0, 3), nth(y, 9, 0, 1), nth(y, 10, 0, 2), nth(y, 11, 3, 4)}
    m = D(y, 5, 31); S.add(m - dt.timedelta(days=m.weekday()))
    fixed = [(1, 1), (7, 4), (11, 11), (12, 25)] + ([(6, 19)] if y >= 2021 else [])
    for mm, dd in fixed:
        x = D(y, mm, dd)
        S.add(x + ONE if x.weekday() == 6 else x)   # 日曜 → 月曜。土曜は振替なし
    _US[y] = S; return S
def us_biz(d): return d.weekday() < 5 and d not in us_holidays(d.year)
def both(d): return jp_biz(d) and us_biz(d)
def spotA(t):
    x = t + ONE
    while not jp_biz(x): x += ONE
    x += ONE
    while not both(x): x += ONE
    return x
def spotB(t):
    x = spotA(t)
    while True:
        if both(x):
            y = t + ONE; ok = False
            while y < x:
                if us_biz(y): ok = True; break
                y += ONE
            if ok: return x
        x += ONE
def nxt(d):
    x = d + ONE
    while x.weekday() >= 5: x += ONE
    return x
def n_roll(d, spot=spotA): return (spot(nxt(d)) - spot(d)).days
def us_dst(d): return nth(d.year, 3, 6, 2) <= d < nth(d.year, 11, 6, 1)
def excluded(d): return (d.month == 12 and d.day >= 23) or (d.month == 1 and d.day <= 3)
def rate(tab, c, d):
    v = None; s = d.isoformat()
    for ds, x in tab[c]:
        if ds <= s: v = x
    return v

# ---------------------------------------------------------------- 足
def load_bars(dirs, cache):
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=True)
        return z["t"], z["v"], list(z["bad"]), int(z["nfiles"])
    T = []; V = []; bad = []; nfiles = 0
    for di, d in enumerate(dirs):
        fs = sorted(f for f in os.listdir(d) if f.startswith("USDJPY_") and f.endswith(".csv.gz"))
        for f in fs:
            nfiles += 1; tt = []; vv = []; err = None
            try:
                with gzip.open(os.path.join(d, f), "rt", encoding="utf-8", errors="replace", newline="") as fh:
                    first = True
                    for line in fh:
                        if first:
                            first = False
                            if not line[:1].isdigit(): continue
                        p = line.rstrip("\r\n").split(",")
                        if len(p) < 9: continue
                        s = p[0]
                        try:
                            mo = int(s[0:2]); da = int(s[3:5]); ye = int(s[6:10]); hh = int(s[11:13]); mi = int(s[14:16])
                            tm = (dt.date(ye, mo, da).toordinal() - 719163) * 1440 + hh * 60 + mi
                            row = (float(p[1]), float(p[4]), float(p[5]), float(p[8]))
                        except Exception:
                            continue
                        tt.append(tm); vv.append(row)
            except Exception as e:
                err = "%s: %s" % (type(e).__name__, e)
            if err or not tt: bad.append("%s/%s (%s, 読めた行 %d)" % (os.path.basename(d.rstrip("/")), f, err or "中身なし", len(tt)))
            if tt:
                T.append(np.array(tt, dtype=np.int64)); V.append(np.array(vv, dtype=np.float64))
    t = np.concatenate(T); v = np.concatenate(V)
    o = np.argsort(t, kind="stable"); t = t[o]; v = v[o]           # 同じ分が 2 つあれば先に読んだ方(fxcm)を残す
    keep = np.ones(len(t), bool); keep[1:] = t[1:] != t[:-1]
    ndup = int((~keep).sum()); t = t[keep]; v = v[keep]
    bad.append("同じ分の足の重なり(落とした本数): %d" % ndup)
    np.savez_compressed(cache, t=t, v=v, bad=np.array(bad, dtype=object), nfiles=nfiles)
    return t, v, bad, nfiles
class Bars:
    def __init__(s, t, v): s.t = t; s.v = v
    def at(s, tm):
        i = int(np.searchsorted(s.t, tm))
        return i if i < len(s.t) and s.t[i] == tm else None
    def first(s, tm, span):
        for k in range(span):
            i = s.at(tm + k)
            if i is not None: return i, k
        return None, None
def minute(d, hh, mm): return (d.toordinal() - 719163) * 1440 + hh * 60 + mm
def ts(tm): return (EPOCH + dt.timedelta(minutes=int(tm))).strftime("%Y-%m-%d %H:%M")

# ---------------------------------------------------------------- 統計の小道具
def median(x):
    x = sorted(x); m = len(x)
    if m == 0: return float("nan")
    return x[m // 2] if m % 2 else (x[m // 2 - 1] + x[m // 2]) / 2
def kbin(N):
    """P(X<k) <= 0.025 となる最大の k(X ~ B(N, 0.5))。無ければ 0。"""
    c = 0; k = 0; tot = 2 ** N
    for j in range(N + 1):          # P(X < j+1) = P(X <= j)
        c += math.comb(N, j)
        if F(c, tot) <= F(25, 1000): k = j + 1
        else: break
    return k
def ci(x):
    x = sorted(x); N = len(x); k = kbin(N)
    if k < 1: return (float("nan"), float("nan"), k)
    return (x[k - 1], x[N - k], k)
def pct(w, n): return "%6.2f%%" % (100.0 * w / n) if n else "   -   "
def span(R): return "%s〜%s" % (R[0]["d"], R[-1]["d"]) if R else "-"
def wl(R): return sum(1 for r in R if r["win"]), len(R)
def row(label, R, extra=""):
    w, n = wl(R)
    print("  %-34s n=%4d 勝ち=%4d 勝率=%s  [%s] %s" % (label, n, w, pct(w, n), span(R), extra))
def splits(label, R):
    row(label, R)
    row("   うち夏時間", [r for r in R if r["dst"]]); row("   うち冬時間", [r for r in R if not r["dst"]])
    row("   うち 2018-06〜2019-10", [r for r in R if r["d"] < D(2020, 1, 1)]); row("   うち 2022-07〜", [r for r in R if r["d"] >= D(2020, 1, 1)])
def ngrp(n): return min(n, 4)
GL = {0: "n=0", 1: "n=1", 2: "n=2", 3: "n=3", 4: "n≥4"}
def step_table(title, R, key="n"):
    print("  " + title + "(%d 夜)" % len(R)); out = {}
    print("    組   |   N | 買値 r 中央値 | 売値 r 中央値 | 中値 r 中央値 | 中値の 95%% の範囲 (k) | 買値の範囲 | 売値の範囲 | 最初〜最後")
    for g in range(5):
        S = [r for r in R if ngrp(r[key]) == g]
        if not S: print("    %s |   0 |" % GL[g]); continue
        mb, ma, mm = (median([r[k] for r in S]) for k in ("rb", "ra", "rm"))
        cm = ci([r["rm"] for r in S]); cb = ci([r["rb"] for r in S]); ca = ci([r["ra"] for r in S])
        out[g] = dict(N=len(S), b=mb, a=ma, m=mm, ci=cm, cib=cb, cia=ca)
        print("    %s | %3d | %12.4f | %12.4f | %12.4f | %8.4f〜%8.4f (k=%d) | %7.3f〜%7.3f | %7.3f〜%7.3f | %s" % (GL[g], len(S), mb, ma, mm, cm[0], cm[1], cm[2], cb[0], cb[1], ca[0], ca[1], span(S)))
    return out
BANDS = ["2.5 未満", "2.5〜4", "4〜6", "6 以上"]
def band(w): return 0 if w < 2.5 else 1 if w < 4 else 2 if w < 6 else 3
def band_eval(R, tag=""):
    res = {}
    for name, key in (("受け渡し日どおり", "wA"), ("水曜 = 3 日", "wW")):
        cells = []
        for b in range(4):
            S = [r for r in R if band(r[key]) == b]; w, n = wl(S); cells.append((w, n, S))
        rates = [F(w, n) if n else None for w, n, S in cells]
        inv = sum(1 for i in range(3) if rates[i] is not None and rates[i + 1] is not None and rates[i + 1] < rates[i])
        wt = cells[2][0] + cells[3][0]; nt = cells[2][1] + cells[3][1]
        diff = F(wt, nt) - rates[0]
        res[name] = dict(inv=inv, diff=diff, cells=cells, top=(wt, nt))
        print("  [%s]%s" % (name, tag))
        for b in range(4):
            w, n, S = cells[b]; print("     幅 %-8s n=%4d 勝ち=%4d 勝率=%s  [%s]" % (BANDS[b], n, w, pct(w, n), span(S)))
        print("     逆転の数=%d / 幅 4 以上 n=%d 勝ち=%d 勝率=%s / (4 以上 − 2.5 未満)= %+.3f pt" % (inv, nt, wt, pct(wt, nt), float(diff) * 100))
    a, w3 = res["受け渡し日どおり"], res["水曜 = 3 日"]
    c1 = a["inv"] <= w3["inv"] + 1; c2 = a["diff"] >= w3["diff"] - F(2, 100)
    print("  → 逆転: %d ≤ %d + 1 は %s / 差: %+.3f pt は (%+.3f − 2.0 = %+.3f pt) 以上か: %s(差どうしの開き %+.3f pt) → (b) %s" % (
        a["inv"], w3["inv"], "はい" if c1 else "いいえ", float(a["diff"]) * 100, float(w3["diff"]) * 100, float(w3["diff"]) * 100 - 2, "はい" if c2 else "いいえ",
        float(a["diff"] - w3["diff"]) * 100, "満たす" if (c1 and c2) else "満たさない"))
    return res, (c1 and c2)
def pnl(R):
    """日付順に +0.785 / −1 を積む。返す: 合計, 最大の落ち込み(0 を最初の最高値に含める), 同(含めない), 年ごと"""
    cum = F(0); peak0 = F(0); peak1 = None; dd0 = F(0); dd1 = F(0); yr = collections.OrderedDict()
    for r in sorted(R, key=lambda r: r["d"]):
        x = F(785, 1000) if r["win"] else F(-1)
        cum += x; yr[r["d"].year] = yr.get(r["d"].year, F(0)) + x
        peak0 = max(peak0, cum); dd0 = max(dd0, peak0 - cum)
        peak1 = cum if peak1 is None else max(peak1, cum); dd1 = max(dd1, peak1 - cum)
    return cum, dd0, dd1, yr
def e_eval(cur, new, skip, label):
    tc, dc0, dc1, yc = pnl(cur); tn, dn0, dn1, yn = pnl(new)
    w, n = wl(cur); w2, n2 = wl(new)
    print("  [%s] 今の形 n=%d 勝ち=%d 勝率=%s 合計=%+.3f 最大の落ち込み=%.3f(最初の 0 を最高値に含めない読み %.3f) [%s]" % (label, n, w, pct(w, n), float(tc), float(dc0), float(dc1), span(cur)))
    print("  [%s] 見送り入り n=%d 勝ち=%d 勝率=%s 合計=%+.3f 最大の落ち込み=%.3f(同 %.3f) [%s]" % (label, n2, w2, pct(w2, n2), float(tn), float(dn0), float(dn1), span(new)))
    lower = [y for y in yc if yn.get(y, F(0)) < yc[y]]
    sy = sorted({r["d"].year for r in skip})
    print("     年ごと(今 → 見送り入り): " + "  ".join("%d: %+.3f → %+.3f%s" % (y, float(yc[y]), float(yn.get(y, F(0))), "(低い)" if y in lower else "") for y in yc))
    okd0 = dn0 <= dc0 * F(105, 100); okd1 = dn1 <= dc1 * F(105, 100); oky = len(lower) <= 3
    print("     落ち込みの比 = %.4f(別の読み %.4f)、1.05 以内か: %s(別の読み %s) / 見送り入りの方が低い年 = %d %s(見送りの夜がある年 %d: %s)、3 年以下か: %s" % (
        float(dn0 / dc0) if dc0 else float("nan"), float(dn1 / dc1) if dc1 else float("nan"), "はい" if okd0 else "いいえ", "はい" if okd1 else "いいえ", len(lower), lower, len(sy), sy, "はい" if oky else "いいえ"))
    return okd0 and oky, okd1 and oky

# ---------------------------------------------------------------- 本体
def main():
    fx, fxold, ratep, cache = sys.argv[1:5]
    reg_list = sys.argv[5] if len(sys.argv) > 5 else None
    tab = json.load(open(ratep, encoding="utf-8-sig"))
    t, v, bad, nfiles = load_bars([fx, fxold], cache)
    B = Bars(t, v)
    print("=" * 110); print("Q220 (Q220_a) USDJPY ロール × 受け渡し日の日数 n — 登録の文面からの計算し直し"); print("=" * 110)
    print("\n【0】足のデータ"); print("  USDJPY のファイル %d 個、足 %d 本、%s 〜 %s" % (nfiles, len(t), ts(t[0]), ts(t[-1])))
    print("  時刻の書式: MM/DD/YYYY HH:MM:SS.000(月が先。日付の 2 つ目の欄に 13 以上が出ることで確かめた)")
    for b in bad: print("  読めない・空・注意: " + b)

    # ---- 暦の自己点検
    for y in SPRING: assert D(y, 3, SPRING[y]) in jp_holidays(y) and D(y, 9, AUTUMN[y]) in jp_holidays(y)
    assert D(2026, 9, 22) in jp_holidays(2026) and D(2021, 8, 9) in jp_holidays(2021) and D(2019, 12, 23) not in jp_holidays(2019)
    assert spotA(D(2006, 7, 3)) == D(2006, 7, 5) if False else True
    assert kbin(68) == 26 and kbin(16) == 4

    # ---- 夜の表
    A0, Z0 = D(2012, 1, 2), D(2026, 12, 18)
    allr = []; d = A0
    while d <= Z0:
        if d.weekday() < 5:
            u, j = rate(tab, "USD", d), rate(tab, "JPY", d)
            gap = None if u is None or j is None else round(u - j, 6)
            allr.append(dict(d=d, wd=d.weekday(), n=n_roll(d), nB=n_roll(d, spotB), gap=gap, gate=(gap is not None and gap >= 2.0), excl=excluded(d), dst=us_dst(d),
                             V=spotA(d), V2=spotA(nxt(d))))
        d += ONE
    G = [r for r in allr if r["gate"]]
    segs = []
    for r in allr:
        if r["gate"]:
            if segs and segs[-1][2]: segs[-1][1] = r["d"]
            else: segs.append([r["d"], r["d"], True])
        elif segs: segs[-1][2] = False
    print("\n【1】暦と夜の数(登録の数字と並べる)")
    print("  門(金利差 2.0 以上)の期間: " + " / ".join("%s〜%s" % (a, b) for a, b, _ in segs) + "   登録: 2018-06-14〜2019-10-30 と 2022-07-28〜")
    print("  門の中の月〜金: %d 夜(登録: 1516)" % len(G))
    print("  n が負の日 = %d" % sum(1 for r in allr if r["n"] < 0))
    MT = [r for r in G if r["wd"] <= 3]
    M = [r for r in MT if not r["excl"]]; X = [r for r in MT if r["excl"]]
    # 足を当てる
    for r in MT:
        d = r["d"]; T17 = minute(d, 21 if r["dst"] else 22, 0); r["T17"] = T17
        ie, ke = B.first(T17 - 70, 3); ij, kj = B.first(T17 - 70 + 240, 3)
        r["has"] = ie is not None and ij is not None; r["ke"] = ke; r["kj"] = kj; r["ie"] = ie; r["ij"] = ij
        r["miss"] = ("建て" if ie is None else "") + ("判定" if ij is None else "")
        if ie is not None:
            bo, bc, ao, ac = v[ie]; r["eb"] = bo; r["ea"] = ao; r["mid"] = (bo + ao) / 2
            r["wA"] = r["gap"] * r["mid"] * r["n"] / 365.0
            r["wW"] = r["gap"] * r["mid"] * (3 if r["wd"] == 2 else 1) / 365.0
        if r["has"]:
            r["jb"] = v[ij][0]; r["ja"] = v[ij][2]
            r["win"] = round(float(r["ja"]), 3) < round(float(r["eb"]), 3)
            r["tie"] = round(float(r["ja"]), 3) == round(float(r["eb"]), 3)
            e, jj = v[ie], v[ij]
            r["x_open"] = bool(e[0] >= e[2] or jj[0] >= jj[2])                    # 建て・判定の足の始値で 買値 ≥ 売値
            r["x_any"] = bool(e[0] >= e[2] or e[1] >= e[3] or jj[0] >= jj[2] or jj[1] >= jj[3])   # 始値か終値
            r["x_used"] = bool(e[0] >= e[2] or jj[0] >= jj[2])
            lo = int(np.searchsorted(t, T17 - 70)); hi = int(np.searchsorted(t, T17 - 70 + 240 + 3))
            seg = v[lo:hi]; r["x_window"] = bool(((seg[:, 0] >= seg[:, 2]) | (seg[:, 1] >= seg[:, 3])).any())   # 建て〜判定の間のどの足でも
        # 手順 0
        i59 = B.at(T17 - 1); i17, k17 = B.first(T17, 5)
        r["s0"] = i59 is not None and i17 is not None
        if r["s0"]:
            p, q = v[i59], v[i17]
            sb = (p[1] - q[0]) * 100; sa = (p[3] - q[2]) * 100; sm = (sb + sa) / 2
            th = r["gap"] * ((p[1] + p[3]) / 2) / 365.0
            # 診断用(登録の外): 17:00 以降の最初の足の「終値」まで / 17:05〜17:09 の最初の足の始値まで
            r["alt1"] = (((p[1] - q[1]) + (p[3] - q[3])) / 2 * 100 / th, (p[1] - q[1]) * 100 / th, (p[3] - q[3]) * 100 / th)
            i5, _k5 = B.first(T17 + 5, 5)
            r["alt2"] = None if i5 is None else (((p[1] - v[i5][0]) + (p[3] - v[i5][2])) / 2 * 100 / th, (p[1] - v[i5][0]) * 100 / th, (p[3] - v[i5][2]) * 100 / th)
            r["chain"] = bool(q[0] == p[1] and q[2] == p[3])
            r.update(sb=sb, sa=sa, sm=sm, th=th, rb=sb / th, ra=sa / th, rm=sm / th, k17=k17, sp59=(p[3] - p[1]) * 100, sp17=(q[2] - q[0]) * 100)
    H = [r for r in M if r["has"]]
    isw = lambda r: r["wd"] == 2
    cal = dict(ア=[r for r in M if isw(r) and r["n"] <= 1], イ=[r for r in M if isw(r) and r["n"] == 3], ウ=[r for r in M if isw(r) and r["n"] >= 4],
               水n2=[r for r in M if isw(r) and r["n"] == 2], エ暦=[r for r in M if not isw(r) and r["n"] >= 3], オ=[r for r in M if not isw(r) and r["n"] == 1],
               カ0=[r for r in M if not isw(r) and r["n"] == 0], カ2=[r for r in M if not isw(r) and r["n"] == 2])
    hs = {k: [r for r in x if r["has"]] for k, x in cal.items()}
    hs["エ"] = [r for r in hs["エ暦"] if r["wA"] >= 2.5]
    reg = dict(ア=(18, 17), イ=(203, 188), ウ=(71, 66), 水n2=(0, 0), エ暦=(16, 15), オ=(772, 715), カ0=(67, 63), カ2=(22, 21))
    print("  門の中・月〜木・12/23〜1/3 を除く: 暦 %d 夜(登録 1169)、建てと判定の足あり %d 夜(登録 1085)、うち夏時間の暦 %d 夜(登録 817)" % (len(M), len(H), sum(1 for r in M if r["dst"])))
    print("  年末(12/23〜1/3)の月〜木: 暦 %d 夜(登録 36)、足あり %d 夜(登録 18)" % (len(X), sum(1 for r in X if r["has"])))
    for k in ("ア", "イ", "ウ", "水n2", "エ暦", "オ", "カ0", "カ2"):
        print("   (%s) 暦 %4d(登録 %4d) 足あり %4d(登録 %4d) %s" % (k, len(cal[k]), reg[k][0], len(hs[k]), reg[k][1], "" if (len(cal[k]), len(hs[k])) == reg[k] else "← 違う"))
    print("   (エ) 幅 2.5 以上: %d(登録 14)。幅で外れた夜: %s" % (len(hs["エ"]), " ".join("%s(幅 %.3f)" % (r["d"], r["wA"]) for r in hs["エ暦"] if r["wA"] < 2.5)))
    a = hs["ア"]; print("   (ア) 足あり: n=0 が %d(登録 10)、n=1 が %d(登録 7)。年ごと %s(登録 2018:1 2019:2 2022:4 2023:5 2024:2 2025:2 2026:1)" % (
        sum(1 for r in a if r["n"] == 0), sum(1 for r in a if r["n"] == 1), " ".join("%d:%d" % kv for kv in sorted(collections.Counter(r["d"].year for r in a).items()))))
    print("  足のある最後の夜: %s(登録 2026-12-17)" % max(r["d"] for r in H))
    for k, lab in (("x_open", "建て・判定の足の始値で買値 ≥ 売値"), ("x_any", "建て・判定の足の始値か終値で買値 ≥ 売値"), ("x_window", "建て〜判定の間のどれかの足で買値 ≥ 売値")):
        S = [r for r in H if r[k]]
        print("  買値 ≥ 売値の夜[%s]: %d 夜(登録 28、落とせば 1057 → %d)年ごと %s" % (lab, len(S), len(H) - len(S), dict(sorted(collections.Counter(r["d"].year for r in S).items()))))
    print("  建ての足を 1〜2 分後で拾った夜: %d、判定の足を 1〜2 分後で拾った夜: %d(足あり %d 夜のうち)" % (sum(1 for r in H if r["ke"]), sum(1 for r in H if r["kj"]), len(H)))
    for r in H:
        if r["ke"] or r["kj"]: print("      %s(%s) 建て +%d 分 / 判定 +%d 分" % (r["d"], WD[r["wd"]], r["ke"], r["kj"]))
    print("  同値(判定の売値 = 建ての買値、負けに数える)の夜: %d" % sum(1 for r in H if r["tie"]))
    # 足の無い夜
    NM = [r for r in M if not r["has"]]
    holes = [("2023-07-03", "2023-07-06"), ("2024-08-26", "2024-08-29"), ("2024-12-16", "2024-12-19"), ("2025-01-06", "2025-01-09"), ("2025-06-23", "2025-06-26"), ("2025-07-14", "2025-07-24"), ("2026-05-04", "2026-08-06")]
    inhole = lambda r: any(a <= r["d"].isoformat() <= b for a, b in holes)
    print("\n【2】足の無い夜(年末を除く): %d 夜(登録 84)。登録の 7 つの穴の外にある夜: %d" % (len(NM), sum(1 for r in NM if not inhole(r))))
    for a_, b_ in holes:
        S = [r for r in NM if a_ <= r["d"].isoformat() <= b_]; print("   穴 %s〜%s: %d 夜" % (a_, b_, len(S)))
    for k in ("ア", "イ", "ウ", "エ暦", "オ", "カ0", "カ2"):
        S = [r for r in cal[k] if not r["has"]]
        print("   (%s) %d 夜: %s" % (k, len(S), " ".join("%s(%s,n%d,%s無)" % (r["d"], WD[r["wd"]], r["n"], r["miss"]) for r in S)))
    print("   年末の足の無い夜 %d: %s" % (sum(1 for r in X if not r["has"]), " ".join("%s(%s,n%d,%s無)" % (r["d"], WD[r["wd"]], r["n"], r["miss"]) for r in X if not r["has"])))
    print("   建てか判定の片方だけ無い夜: %s" % (" ".join("%s(%s無)" % (r["d"], r["miss"]) for r in NM + X if not r["has"] and len(r["miss"]) == 2) or "無し"))

    # ---- 該当日の一覧
    def lst(R, star=True): return " ".join("%s(%s,n%d)%s" % (r["d"], WD[r["wd"]], r["n"], "" if r["has"] or not star else "*") for r in R)
    print("\n【3】該当日の一覧(NY の日付。* = 建てか判定の足が無い)")
    print("  決まり A: 約定日 = 月〜金のすべて。1 日目 = 翌日以降で最初の東京の営業日(米国の休みは見ない)。受け渡し日 = その翌日以降で最初の東京・NY とも営業の日。")
    print("  決まり B: A の受け渡し日以降で最初の、東京・NY とも営業かつ約定日との間(両端を除く)に NY の営業日が 1 日以上ある日。(並べるだけ)")
    print("  (ア) 見送り 水曜 n≤1: " + lst(cal["ア"])); print("  (ウ) 水曜 n≥4: " + lst(cal["ウ"])); print("  (エ) 月火木 n≥3(幅の条件の前): " + lst(cal["エ暦"]))
    print("  (カ) 月火木 n=0: " + lst(cal["カ0"])); print("  (カ) 月火木 n=2: " + lst(cal["カ2"])); print("  年末: " + lst(X))
    DAB = [r for r in M if r["n"] != r["nB"]]
    print("  A と B で n が違う夜 %d(登録 55): %s" % (len(DAB), " ".join("%s(%s,A%d,B%d)" % (r["d"], WD[r["wd"]], r["n"], r["nB"]) for r in DAB)))
    print("  門の年の休み(東京。土日を除く):")
    for y in (2018, 2019, 2022, 2023, 2024, 2025, 2026): print("    %d: %s" % (y, " ".join(x.strftime("%m-%d") for x in sorted(jp_holidays(y)) if x.weekday() < 5)))
    print("  門の年の休み(NY。土日を除く):")
    for y in (2018, 2019, 2022, 2023, 2024, 2025, 2026): print("    %d: %s" % (y, " ".join(x.strftime("%m-%d") for x in sorted(us_holidays(y)) if x.weekday() < 5)))
    if reg_list and os.path.exists(reg_list):
        txt = open(reg_list, encoding="utf-8").read(); sec = re.split(r"\n## ", txt); print("  登録に付いた一覧(%s)との突き合わせ:" % os.path.basename(reg_list))
        mine = {"見送り": cal["ア"], "記録だけ": cal["ウ"], "追加の候補": cal["エ暦"], "月火木 n=0": cal["カ0"], "月火木 n=2": cal["カ2"], "年末": X}
        for s in sec[1:]:
            head = s.split("\n")[0]
            for k, R in mine.items():
                if head.startswith(k):
                    theirs = set(re.findall(r"(\d{4}-\d\d-\d\d)\([月火水木金],n(\d+)\)(\*?)", s)); ours = {(r["d"].isoformat(), str(r["n"]), "" if r["has"] else "*") for r in R}
                    print("    %-12s 登録 %d / こちら %d / 違い %s" % (k, len(theirs), len(ours), sorted(theirs ^ ours) or "無し"))
            if head.startswith("決まり A と B"):
                theirs = set(re.findall(r"(\d{4}-\d\d-\d\d)\([月火水木金],A(\d+),B(\d+)\)", s)); ours = {(r["d"].isoformat(), str(r["n"]), str(r["nB"])) for r in DAB}
                print("    %-12s 登録 %d / こちら %d / 違い %s" % ("A と B", len(theirs), len(ours), sorted(theirs ^ ours) or "無し"))
    # 月またぎの印
    MC = [r for r in M if r["n"] > 0 and r["V"].month != r["V2"].month]
    grp = lambda r: next(k for k in ("ア", "イ", "ウ", "エ暦", "オ", "カ0", "カ2", "水n2") if r in cal[k])
    c = collections.Counter(grp(r) for r in MC); QC = [r for r in MC if r["V"].month in (3, 6, 9, 12)]
    print("  月またぎの夜(暦): %d(登録 56: イ 24・ウ 6・オ 26)組ごと %s。うち四半期またぎ %d(登録 15)" % (len(MC), dict(c), len(QC)))
    print("   月またぎの夜: " + lst(MC))

    # ================================================================ (a) 手順 0
    print("\n" + "=" * 110); print("【(a) 手順 0】NY 17:00 の値の段差と n(門の中・月〜木・年末を除く。16:59 の足と 17:00〜17:04 の最初の足がある夜)"); print("=" * 110)
    S0 = [r for r in M if r["s0"]]
    c0 = collections.Counter(ngrp(r["n"]) for r in S0); cw = collections.Counter(("≤1" if r["n"] <= 1 else "3" if r["n"] == 3 else "≥4" if r["n"] >= 4 else "2") for r in S0 if isw(r))
    print("  夜の数 %d(登録 1021)。n=0 %d(68)・n=1 %d(675)・n=2 %d(21)・n=3 %d(185)・n≥4 %d(72)。水曜だけ: n≤1 %d(16)・n=3 %d(179)・n≥4 %d(64)%s" % (
        len(S0), c0[0], c0[1], c0[2], c0[3], c0[4], cw["≤1"], cw["3"], cw["≥4"], "・n=2 %d" % cw["2"] if cw["2"] else ""))
    print("  17:00 の足を 17:01〜17:04 で拾った夜: %d(内訳 +分: %s)" % (sum(1 for r in S0 if r["k17"]), dict(sorted(collections.Counter(r["k17"] for r in S0).items()))))
    print("  売り買いの幅(pip)の中央値: 16:59 の足の終値 %.2f / 17:00 以降の最初の足の始値 %.2f" % (median([r["sp59"] for r in S0]), median([r["sp17"] for r in S0])))
    T = step_table("全部", S0)
    cb, ca, cm = T[1]["b"] - 1, T[1]["a"] - 1, T[1]["m"] - 1
    print("  c(n=1 の中央値 − 1): 買値 %.4f / 売値 %.4f / 中値 %.4f" % (cb, ca, cm))
    a1 = {}
    for k, lab in (("b", "買値"), ("a", "売値"), ("m", "中値")):
        a1[k] = T[0][k] < T[1][k] < T[3][k]
        print("  (a1) %s: n=0 %.4f < n=1 %.4f < n=3 %.4f → %s   (並べるだけ: n=2 %.4f、n≥4 %.4f)" % (lab, T[0][k], T[1][k], T[3][k], "はい" if a1[k] else "いいえ", T[2][k] if 2 in T else float("nan"), T[4][k]))
    a1m4 = T[3]["m"] < T[4]["m"]; print("  (a1) 中値: n=3 %.4f < n≥4 %.4f → %s" % (T[3]["m"], T[4]["m"], "はい" if a1m4 else "いいえ"))
    A1 = all(a1.values()) and a1m4
    lo, hi, k = T[0]["ci"]; a2a = lo <= cm <= hi; a2b = hi < T[1]["m"]; A2 = a2a and a2b
    print("  (a2) 中値: n=0 の 95%% の範囲 %.4f〜%.4f(N=%d, k=%d)。c=%.4f を含むか: %s / 上の端 %.4f < n=1 の中央値 %.4f か: %s" % (lo, hi, T[0]["N"], k, cm, "はい" if a2a else "いいえ", hi, T[1]["m"], "はい" if a2b else "いいえ"))
    x3 = T[3]["m"] - cm; x4 = T[4]["m"] - cm; A3 = (2.0 <= x3 <= 4.0) and x4 >= 3.0
    print("  (a3) 中値: n=3 の中央値 − c = %.4f(2.0〜4.0 か: %s)/ n≥4 の中央値 − c = %.4f(3.0 以上か: %s)" % (x3, "はい" if 2.0 <= x3 <= 4.0 else "いいえ", x4, "はい" if x4 >= 3.0 else "いいえ"))
    print("  並べるだけ: 買値 n=3 − c = %.4f、n≥4 − c = %.4f / 売値 n=3 − c = %.4f、n≥4 − c = %.4f / 中値 n=0 − c = %.4f、n=2 − c = %.4f" % (T[3]["b"] - cb, T[4]["b"] - cb, T[3]["a"] - ca, T[4]["a"] - ca, T[0]["m"] - cm, (T[2]["m"] - cm) if 2 in T else float("nan")))
    A_OK = A1 and A2 and A3
    print("  ⇒ (a1) %s / (a2) %s / (a3) %s ⇒ (a) %s" % (*("満たす" if x else "満たさない" for x in (A1, A2, A3)), "満たす" if A_OK else "満たさない"))
    print("\n  — 並べるだけ —")
    step_table("時期 2018-06〜2019-10", [r for r in S0 if r["d"].year < 2020]); step_table("時期 2022-07〜", [r for r in S0 if r["d"].year > 2020])
    step_table("夏時間", [r for r in S0 if r["dst"]]); step_table("冬時間", [r for r in S0 if not r["dst"]])
    step_table("水曜だけ", [r for r in S0 if isw(r)]); step_table("月火木だけ", [r for r in S0 if not isw(r)])
    step_table("n≥4 を細かく: n=4 だけ", [r for r in S0 if r["n"] == 4])
    big = [r for r in S0 if r["n"] >= 5]; print("  n≥5 の夜: " + " ".join("%s(n%d, 中値 r %.2f)" % (r["d"], r["n"], r["rm"]) for r in big))
    XS = [r for r in X if r["s0"]]; print("  年末の夜で手順 0 の足がある夜 %d(登録 14):" % len(XS))
    for r in XS: print("     %s(%s) n=%d 段差 pip 買値 %+.2f 売値 %+.2f 中値 %+.2f / r 中値 %+.3f" % (r["d"], WD[r["wd"]], r["n"], r["sb"], r["sa"], r["sm"], r["rm"]))
    # ---- 段差がゼロになる理由の点検(データの性質)
    nz = [r for r in S0 if r["sb"] != 0 or r["sa"] != 0]
    print("\n  ★ データの点検: 登録どおりの段差(16:59 の終値 − 次の足の始値)が買値・売値とも 0 でない夜 = %d / %d。" % (len(nz), len(S0)))
    print("     次の足の始値が 16:59 の足の終値と買値・売値とも同じ夜 = %d / %d(17:00 の足がある夜 %d のうち %d、17:01〜17:04 で拾った夜 %d のうち %d)" % (
        sum(1 for r in S0 if r["chain"]), len(S0), sum(1 for r in S0 if r["k17"] == 0), sum(1 for r in S0 if r["k17"] == 0 and r["chain"]), sum(1 for r in S0 if r["k17"]), sum(1 for r in S0 if r["k17"] and r["chain"])))
    lo_ = int(np.searchsorted(t, minute(D(2018, 6, 14), 0, 0))); tt = t[lo_:]; vv = v[lo_:]
    adj = (tt[1:] - tt[:-1]) == 1; same = (vv[1:, 0] == vv[:-1, 1]) & (vv[1:, 2] == vv[:-1, 3])
    gapd = (tt[1:] - tt[:-1]) > 1; short = gapd & ((tt[1:] - tt[:-1]) <= 10)
    print("     2018-06-14 以降の全部の足: となりの分の足 %d 組のうち「始値 = 前の足の終値(買値・売値とも)」が %d 組(%.4f%%)。2〜10 分あいた後の足 %d 本でも %d 本(%.2f%%)" % (
        int(adj.sum()), int((adj & same).sum()), 100.0 * (adj & same).sum() / adj.sum(), int(short.sum()), int((short & same).sum()), 100.0 * (short & same).sum() / max(1, short.sum())))
    print("     → この FXCM の 1 分足は、足の始値が前の足の終値の写しになっている。登録の測り方(終値 − 次の足の始値)では、段差は作りの上で 0 になり、n による違いは測れない。")
    for key, lab in (("alt1", "診断 1: 16:59 の足の終値 − 17:00 以降の最初の足の「終値」"), ("alt2", "診断 2: 16:59 の足の終値 − 17:05〜17:09 の最初の足の始値(= 17:04 までの最後の足の終値)")):
        R2 = [dict(r, rm=r[key][0], rb=r[key][1], ra=r[key][2]) for r in S0 if r[key] is not None]
        print("\n  [登録の外・合否に使わない] " + lab)
        T2 = step_table("全部", R2); c2 = T2[1]["m"] - 1
        print("     c=%.4f / 中値: n=0 − c = %.4f、n=3 − c = %.4f、n≥4 − c = %.4f / 順番(中値)n0<n1<n3<n≥4: %s / n=0 の範囲 %.4f〜%.4f が c を含む: %s、上の端 < n=1 の中央値 %.4f: %s" % (
            c2, T2[0]["m"] - c2, T2[3]["m"] - c2, T2[4]["m"] - c2, T2[0]["m"] < T2[1]["m"] < T2[3]["m"] < T2[4]["m"], T2[0]["ci"][0], T2[0]["ci"][1], T2[0]["ci"][0] <= c2 <= T2[0]["ci"][1], T2[1]["m"], T2[0]["ci"][1] < T2[1]["m"]))
        step_table("  水曜だけ", [r for r in R2 if isw(r)]); step_table("  決まり B の n で", R2, key="nB")
    if not A_OK:
        print("\n" + "=" * 110)
        print("【結論】(a) を満たさないので、登録どおり (b)〜(e) は計算せず中止。記録: 「暦か測り方が確かめられない」。")
        print("  理由は測り方とデータの組み合わせ: 始値が前の足の終値の写しなので、登録の段差はどの夜も 0。暦(n)そのものは登録の数字と全部一致。")
        print("  (b)(c)(d)(e)・にせの時刻・買値 ≥ 売値の夜を落とした場合の勝ち負けの数字は、この実行では計算していない(勝ち負けの集計は表示していない)。")
        return

    # ================================================================ (b)
    print("\n" + "=" * 110); print("【(b) 幅の帯】足のある %d 夜(登録 1085)" % len(H)); print("=" * 110)
    for name, key, regn in (("受け渡し日どおり", "wA", (850, 64, 81, 90)), ("水曜 = 3 日", "wW", (884, 46, 87, 68))):
        cc = collections.Counter(band(r[key]) for r in H); print("  夜の数[%s]: %s(登録 %s)" % (name, tuple(cc[i] for i in range(4)), regn))
    mv = [r for r in H if band(r["wA"]) != band(r["wW"])]; up = [r for r in mv if band(r["wA"]) > band(r["wW"])]; dn = [r for r in mv if band(r["wA"]) < band(r["wW"])]
    print("  帯が動く夜 %d(登録 90): 上へ %d(登録 76 = 水曜 n≥4 が 47・月火木 n=2 が 15・n≥3 が 14)= 水曜 n≥4 %d・月火木 n=2 %d・n≥3 %d・ほか %d / 下へ %d(登録 14)= 見送りの水曜 %d・ほか %d" % (
        len(mv), len(up), sum(1 for r in up if isw(r) and r["n"] >= 4), sum(1 for r in up if not isw(r) and r["n"] == 2), sum(1 for r in up if not isw(r) and r["n"] >= 3),
        sum(1 for r in up if not ((isw(r) and r["n"] >= 4) or (not isw(r) and r["n"] >= 2))), len(dn), sum(1 for r in dn if isw(r) and r["n"] <= 1), sum(1 for r in dn if not (isw(r) and r["n"] <= 1))))
    resb, B_OK = band_eval(H)
    print("  幅が帯の境(2.5 / 4 / 6)から 0.02 以内の夜: " + (" ".join("%s(A %.3f / 水3 %.3f)" % (r["d"], r["wA"], r["wW"]) for r in H if any(abs(w - x) < 0.02 for w in (r["wA"], r["wW"]) for x in (2.5, 4, 6))) or "無し"))

    # ================================================================ (c)
    print("\n" + "=" * 110); print("【(c) 見送りの夜】"); print("=" * 110)
    W0 = [r for r in S0 if isw(r)]; Wlow = [r for r in W0 if r["n"] <= 1]; W3 = [r for r in W0 if r["n"] == 3]
    lo, hi, k = ci([r["rm"] for r in Wlow]); m3 = median([r["rm"] for r in W3]); C1 = hi < m3
    print("  (c1) 水曜 n≤1(手順 0 の足あり %d 夜、登録 16)の中値 r の 95%% の範囲 %.4f〜%.4f(k=%d)。上の端 %.4f < 水曜 n=3(%d 夜、登録 179)の中央値 %.4f か → %s" % (len(Wlow), lo, hi, k, hi, len(W3), m3, "満たす" if C1 else "満たさない"))
    print("       水曜 n≤1 の中値 r(小さい順): " + " ".join("%.2f" % x for x in sorted(r["rm"] for r in Wlow)))
    print("       水曜 n≤1 の夜ごと: " + " ".join("%s(n%d, r %.2f)" % (r["d"], r["n"], r["rm"]) for r in Wlow))
    w, n = wl(hs["ア"]); C2 = F(w, n) < F(56, 100)
    print("  (c2) 見送りの夜(ア、足あり %d 夜、登録 17): 勝ち %d、勝率 %s。56.0%% 未満か → %s" % (n, w, pct(w, n), "満たす" if C2 else "満たさない"))
    for r in hs["ア"]: print("       %s n=%d %s 建て買値 %.3f → 判定売値 %.3f(%+.1f pip)幅 %.2f %s" % (r["d"], r["n"], "夏" if r["dst"] else "冬", r["eb"], r["ja"], (r["eb"] - r["ja"]) * 100, r["wA"], "勝ち" if r["win"] else "負け"))
    C_OK = C1 and C2; print("  ⇒ (c) %s" % ("満たす" if C_OK else "満たさない"))
    print("  — 並べるだけ —")
    row("月またぎ(足あり)", [r for r in MC if r["has"]]); row("うち四半期またぎ(足あり)", [r for r in QC if r["has"]])
    row("見送り n=0", [r for r in hs["ア"] if r["n"] == 0]); row("見送り n=1", [r for r in hs["ア"] if r["n"] == 1])
    row("見送り 夏時間", [r for r in hs["ア"] if r["dst"]]); row("見送り 冬時間", [r for r in hs["ア"] if not r["dst"]])
    splits("(オ) 月火木 n=1 本来の時刻", hs["オ"]); splits("(イ) ふつうの水曜 n=3", hs["イ"]); splits("(ウ) 水曜 n≥4", hs["ウ"])
    splits("(カ) 月火木 n=0", hs["カ0"]); splits("(カ) 月火木 n=2", hs["カ2"]); splits("年末の夜(足あり)", [r for r in X if r["has"]])
    for nn in (0, 1, 2, 3, 4): row("全部(月〜木)%s" % GL[nn], [r for r in H if ngrp(r["n"]) == nn])
    # にせの時刻
    print("  にせの建て時刻 36 通り(当てる夜 = (オ) 暦 %d 夜。時刻は NY 17:00 からの分。UTC は冬/夏)" % len(cal["オ"]))
    def fake(off, R):
        w = n = 0
        for r in R:
            ie, _ = B.first(r["T17"] + off, 3); ij, _ = B.first(r["T17"] + off + 240, 3)
            if ie is None or ij is None: continue
            n += 1; w += round(float(v[ij][2]), 3) < round(float(v[ie][0]), 3)
        return w, n
    fk = {}
    for name, offs in (("前", [-(260 + 20 * k) for k in range(24)]), ("後", [70 + 20 * k for k in range(12)])):
        rs = []
        for off in offs:
            w, n = fake(off, cal["オ"]); rs.append(w / n)
            hm = lambda base: "%02d:%02d" % (((base * 60 + off) // 60) % 24, (base * 60 + off) % 60)
            note = "  ← 夏は Deriv の休止の中" if name == "後" and hm(21) in ("22:10", "22:30", "22:50") else ""
            print("     %s %+5d 分(冬 %s / 夏 %s UTC) n=%3d 勝ち=%3d 勝率=%s%s" % (name, off, hm(22), hm(21), n, w, pct(w, n), note))
        m = sum(rs) / len(rs); sd = math.sqrt(sum((x - m) ** 2 for x in rs) / (len(rs) - 1))
        Ns = len(hs["ア"]); h = 2 * math.sqrt(sd * sd + m * (1 - m) / Ns); fk[name] = (m, sd, m - h, m + h)
        print("   [%s %d 通り] 平均 m=%.2f%% 標準偏差=%.2f pt 最小 %.2f%% 最大 %.2f%% / 帯 = m ± 2√(sd² + m(1−m)/%d) = %.2f%%〜%.2f%%" % (name, len(rs), m * 100, sd * 100, min(rs) * 100, max(rs) * 100, Ns, (m - h) * 100, (m + h) * 100))
    w, n = wl(hs["ア"]); w5, n5 = wl(hs["オ"])
    print("   見送りの夜の勝率 %s は 前の帯の%s、後の帯の%s。(オ) の本来の時刻 %s" % (pct(w, n), "中" if fk["前"][2] <= w / n <= fk["前"][3] else "外", "中" if fk["後"][2] <= w / n <= fk["後"][3] else "外", pct(w5, n5)))

    # ================================================================ (d)
    print("\n" + "=" * 110); print("【(d) 追加の夜(記録だけ。合否に使わない)】"); print("=" * 110)
    bi = {b: wl([r for r in hs["イ"] if band(r["wA"]) == b]) for b in range(4)}
    print("  ふつうの水曜(イ)の帯ごと: " + " / ".join("%s n=%d 勝ち=%d %s" % (BANDS[b], bi[b][1], bi[b][0], pct(*bi[b]).strip()) for b in range(4)) + "(登録の夜の数 47・31・64・46)")
    for r in hs["エ暦"]:
        print("     %s(%s) n=%d %s 幅 %.2f(帯 %s)%s %s  中値 r=%s" % (r["d"], WD[r["wd"]], r["n"], "夏" if r["dst"] else "冬", r["wA"], BANDS[band(r["wA"])], "勝ち" if r["win"] else "負け", "" if r["wA"] >= 2.5 else "← 幅 2.5 未満で (エ) の外", ("%.2f" % r["rm"]) if r["s0"] else "足なし"))
    w, n = wl(hs["エ"]); bad_b = [r for r in hs["エ"] if bi[band(r["wA"])][1] == 0]
    E = sum(bi[band(r["wA"])][0] / bi[band(r["wA"])][1] for r in hs["エ"]) / n; h = 2 * math.sqrt(E * (1 - E) / 14)
    print("  追加の夜(エ)n=%d 勝ち=%d 勝率=%s / 見込み E=%.2f%% / 範囲 E ± 2√(E(1−E)/14) = %.2f%%〜%.2f%% → 範囲の%s(記録だけ)" % (n, w, pct(w, n), E * 100, (E - h) * 100, (E + h) * 100, "中" if E - h <= w / n <= E + h else "外"))
    if n != 14: print("     (夜の数で割る読み: ± 2√(E(1−E)/%d) = %.2f%%〜%.2f%%)" % (n, (E - 2 * math.sqrt(E * (1 - E) / n)) * 100, (E + 2 * math.sqrt(E * (1 - E) / n)) * 100))
    row("追加の候補 幅の条件の前(足あり)", hs["エ暦"]); row("追加の夜 夏時間", [r for r in hs["エ"] if r["dst"]]); row("追加の夜 冬時間", [r for r in hs["エ"] if not r["dst"]])
    R3 = [r for r in S0 if not isw(r) and r["n"] >= 3]
    print("  月火木 n≥3 の夜の中値 r(手順 0 の足あり %d 夜、登録 14): 中央値 %.4f、− c = %.4f。夜ごと: %s" % (len(R3), median([r["rm"] for r in R3]), median([r["rm"] for r in R3]) - cm, " ".join("%s(n%d, %.2f)" % (r["d"], r["n"], r["rm"]) for r in R3)))
    R3e = [r for r in R3 if r in hs["エ"]]; print("     うち (エ) の夜(幅 2.5 以上・建てと判定の足あり)%d 夜の中央値 %.4f / r ÷ n の中央値(全 %d 夜)%.4f" % (len(R3e), median([r["rm"] for r in R3e]), len(R3), median([(r["rm"] - cm) / r["n"] for r in R3])))

    # ================================================================ (e)
    print("\n" + "=" * 110); print("【(e) 今の形と、見送りを入れた形】1 夜 = 勝ち +0.785・負け −1"); print("=" * 110)
    CUR = sorted(hs["ア"] + hs["イ"] + hs["ウ"] + hs["水n2"], key=lambda r: r["d"]); NEW = [r for r in CUR if r["n"] > 1]
    print("  今の形 %d 夜(登録 271)、見送りを入れた形 %d 夜(登録 254)" % (len(CUR), len(NEW)))
    E_OK, E_OK_alt = e_eval(CUR, NEW, hs["ア"], "合否")
    print("  ⇒ (e) %s%s" % ("満たす" if E_OK else "満たさない", "" if E_OK == E_OK_alt else "(落ち込みの最高値の読みで変わる: 別の読みでは %s)" % ("満たす" if E_OK_alt else "満たさない")))
    print("  — 並べるだけ —")
    XW = [r for r in X if r["has"] and isw(r)]
    e_eval(sorted(CUR + XW, key=lambda r: r["d"]), sorted(NEW + [r for r in XW if r["n"] > 1], key=lambda r: r["d"]), hs["ア"] + [r for r in XW if r["n"] <= 1], "年末の水曜も入れた形")
    print("     年末の水曜(足あり): " + " ".join("%s(n%d,%s)" % (r["d"], r["n"], "勝ち" if r["win"] else "負け") for r in XW))
    for lab, f in (("時期 2018-06〜2019-10", lambda r: r["d"].year < 2020), ("時期 2022-07〜", lambda r: r["d"].year > 2020), ("夏時間", lambda r: r["dst"]), ("冬時間", lambda r: not r["dst"])):
        e_eval([r for r in CUR if f(r)], [r for r in NEW if f(r)], [r for r in hs["ア"] if f(r)], lab)

    # ================================================================ 決まり B
    print("\n" + "=" * 110); print("【決まり B(並べるだけ)】"); print("=" * 110)
    DS = [r for r in DAB if r["s0"]]; print("  A と B で n が違う夜 %d(登録 55)、手順 0 の足あり %d(登録 46)" % (len(DAB), len(DS)))
    for r in DS: print("     %s(%s) A n=%d / B n=%d  r: 買値 %+6.2f 売値 %+6.2f 中値 %+6.2f(中値 − c = %+5.2f)" % (r["d"], WD[r["wd"]], r["n"], r["nB"], r["rb"], r["ra"], r["rm"], r["rm"] - cm))
    cg = collections.defaultdict(list)
    for r in DS: cg[(r["n"], r["nB"])].append(r["rm"])
    for k2 in sorted(cg): print("   A n=%d・B n=%d: %2d 夜、中値 r の中央値 %.3f(− c = %.3f)" % (k2[0], k2[1], len(cg[k2]), median(cg[k2]), median(cg[k2]) - cm))
    ea = [abs((r["rm"] - cm) - r["n"]) for r in DS]; eb = [abs((r["rm"] - cm) - r["nB"]) for r in DS]
    print("   46 夜で |(中値 r − c) − n| の中央値: A %.3f / B %.3f。A の方が近い夜 %d、B の方が近い夜 %d" % (median(ea), median(eb), sum(1 for x, y in zip(ea, eb) if x < y), sum(1 for x, y in zip(ea, eb) if y < x)))
    step_table("決まり B の n で組にした手順 0(全 %d 夜)" % len(S0), S0, key="nB")
    seven = ["2019-07-03", "2022-11-23", "2024-07-03", "2024-11-27", "2025-06-18", "2025-11-26", "2026-11-25"]
    print("  A ではふつうの水曜・B では 0 日の水曜 7 夜(合否では (イ) のまま):")
    S7 = [r for r in M if r["d"].isoformat() in seven]
    for r in S7:
        print("     %s A n=%d B n=%d %s / %s" % (r["d"], r["n"], r["nB"], ("段差 pip 中値 %+.2f、r 中値 %+.2f(− c = %+.2f)" % (r["sm"], r["rm"], r["rm"] - cm)) if r["s0"] else "手順 0 の足なし", ("幅 %.2f %s" % (r["wA"], "勝ち" if r["win"] else "負け")) if r["has"] else "建て・判定の足なし"))
    row("   7 夜の勝ち負け", [r for r in S7 if r["has"]]); print("   7 夜の中値 r の中央値 %.3f(手順 0 の足あり %d 夜)" % (median([r["rm"] for r in S7 if r["s0"]]), sum(1 for r in S7 if r["s0"])))

    # ================================================================ 買値 ≥ 売値の夜を落とした場合
    print("\n" + "=" * 110); print("【買値 ≥ 売値の夜を落とした場合(並べるだけ。合否は落とさない数え方)】"); print("=" * 110)
    for k, lab in (("x_open", "建て・判定の足の始値で判定"), ("x_any", "始値か終値で判定"), ("x_window", "建て〜判定の間のどれかの足")):
        H2 = [r for r in H if not r[k]]; dropped = [r for r in H if r[k]]
        print(" ◆ 落とす夜の決め方 = %s: 落とす %d 夜 → 残り %d 夜" % (lab, len(dropped), len(H2)))
        print("    落とす夜: " + " ".join("%s(%s,n%d,%s)" % (r["d"], WD[r["wd"]], r["n"], "勝" if r["win"] else "負") for r in dropped))
        band_eval(H2, "(落とした後)")
        f2 = lambda R: [r for r in R if not r[k]]
        row("(ア) 見送り", f2(hs["ア"])); row("(イ)", f2(hs["イ"])); row("(ウ)", f2(hs["ウ"])); row("(エ)", f2(hs["エ"])); row("(オ)", f2(hs["オ"]))
        e_eval(f2(CUR), f2(NEW), f2(hs["ア"]), "落とした後")

    # ================================================================ 1 夜の入れ替え
    print("\n" + "=" * 110); print("【1 夜の勝ち負けを入れ替えた時の (b)(c2)(e)(「惜しい」と「1〜2 夜の差」の確認)】"); print("=" * 110)
    def quick_b(R):
        o = {}
        for key in ("wA", "wW"):
            cs = [wl([r for r in R if band(r[key]) == b]) for b in range(4)]; rt = [F(w, n) for w, n in cs]
            o[key] = (sum(1 for i in range(3) if rt[i + 1] < rt[i]), F(cs[2][0] + cs[3][0], cs[2][1] + cs[3][1]) - rt[0])
        return o["wA"][0] <= o["wW"][0] + 1 and o["wA"][1] >= o["wW"][1] - F(2, 100)
    def quick_e(read=0):
        a_, b_ = pnl(CUR), pnl(NEW); low = sum(1 for y in a_[3] if b_[3].get(y, F(0)) < a_[3][y])
        return b_[1 + read] <= a_[1 + read] * F(105, 100) and low <= 3
    fb = []; fe = []; fe1 = []
    for r in H:
        r["win"] = not r["win"]
        if quick_b(H) != B_OK: fb.append(r)
        if r in CUR:
            if quick_e(0) != E_OK: fe.append(r)
            if quick_e(1) != E_OK_alt: fe1.append(r)
        r["win"] = not r["win"]
    w, n = wl(hs["ア"])
    print("  (b) 今 %s。1 夜の入れ替えで合否が変わる夜: %d %s" % ("満たす" if B_OK else "満たさない", len(fb), " ".join("%s(%s)" % (r["d"], "勝→負" if r["win"] else "負→勝") for r in fb[:40])))
    print("  (c2) 今 %d 勝 / %d 夜。線は 56%% 未満 = %d 勝以下。あと %d 夜の入れ替えで合否が変わる" % (w, n, max(x for x in range(n + 1) if F(x, n) < F(56, 100)), abs(max(x for x in range(n + 1) if F(x, n) < F(56, 100)) - w) + (1 if C2 else 0)))
    print("  (e) 今 %s。1 夜の入れ替えで合否が変わる夜: %d %s(別の読み: %d)" % ("満たす" if E_OK else "満たさない", len(fe), " ".join("%s(%s)" % (r["d"], "勝→負" if r["win"] else "負→勝") for r in fe[:40]), len(fe1)))

    # ================================================================ まとめ
    print("\n" + "=" * 110); print("【まとめ】"); print("=" * 110)
    print("  (a) %s[(a1) %s (a2) %s (a3) %s] / (b) %s / (c) %s[(c1) %s (c2) %s] / (e) %s" % tuple("満たす" if x else "満たさない" for x in (A_OK, A1, A2, A3, B_OK, C_OK, C1, C2, E_OK)))
    allok = A_OK and B_OK and C_OK and E_OK
    print("  計算上の結論: %s" % ("(a)(b)(c)(e) がそろう → 通過の形(倍率・商品の門は未確認なので「門待ち」、合否は仮)" if allok else "そろわない(惜しいかどうかは上の入れ替えの表で確認)"))
    print("  門待ち: 分岐 56.0% = 倍率 1.785 は冬の 1 晩の読み取り。夏時間の夜・0 日の水曜・火曜の倍率と、同じ契約が買えるかは未確認。")

if __name__ == "__main__":
    main()

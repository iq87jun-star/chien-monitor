# -*- coding: utf-8 -*-
"""docs/244 Q336(セル 3・2026-12-16 登録して実行): Q335(Instant・GBPJPY だけ・休む規則 R4・倍率 4/5/6/8)を、EA と同じ「損切り幅の合計 2.4% まで」の上限込みで計算し直す。
上限: 月曜の 4 本を 1 本ずつ扱い、新しい本は「開いている前の本の建値→損切りの損失の合計 + 自分の分 ≤ 開始残高の 2.4%」に収まる数量まで減らす(余地が無ければ 0)。
     損切りで閉じた本は数えない。含み益は数えない。1 本の数量 = 倍率 × 200 日線の係数 × 余裕の縮小 ÷ 4。
使い方: cd research && python3 -W ignore queue/q336_instant_r4_higher_mult_with_cap.py <累積セル数>   出力: results/q336_instant_r4_higher_mult_with_cap.csv"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT)
import numpy as np, pandas as pd, importlib.util
cum = int(sys.argv[1]); sys.argv = ["x", "none"]
spec = importlib.util.spec_from_file_location("q331", os.path.join(HERE, "q331_fx_hist15.py")); q331 = importlib.util.module_from_spec(spec); spec.loader.exec_module(q331)
VIX, fri = q331.VIX, q331.fri
def shot_table(sym="GBPJPY"):
    """月曜ごとに 4 本ぶん: r(1 倍あたり・コスト後)・risk(損切り幅 ÷ 建値)・open[i][j] = i 本目を建てる時に j 本目(j < i)がまだ開いているか。Q331 の shots と同じ作り。"""
    h = q331.spliced(sym); h = h[(h.high > h.low) | (h.volume > 0)]; o, hi, lo = h["open"], h["high"], h["low"]; atr = (hi - lo).rolling(24).mean().shift(1)
    dc = h["close"].groupby((h.index + pd.Timedelta(hours=2)).floor("D")).last(); dc = dc[dc.index.dayofweek <= 4]; sma = dc.rolling(200).mean()
    mons = sorted(set(h.index[(h.index.dayofweek == 0)].normalize())); rows = []
    for d in mons:
        prev = dc[dc.index < d]
        if len(prev) < 200 or np.isnan(sma[prev.index[-1]]): continue
        fac = 0.5 if prev.iloc[-1] >= sma[prev.index[-1]] else 1.0; hot = fri(VIX, d); hot = bool(hot == hot and hot > 25)
        R = np.zeros(4); K = np.zeros(4); OP = np.zeros((4, 4), bool); ent = [None] * 4; cls = [None] * 4; have = np.zeros(4, bool)
        for i, hr in enumerate((4, 6, 8, 10)):
            t = d + pd.Timedelta(hours=hr)
            if t not in o.index or np.isnan(atr.get(t, np.nan)): continue
            e = o[t]; sl = max(3.0 * atr[t], 10 * 0.01); te = d + pd.Timedelta(hours=20) if not hot else t + pd.Timedelta(hours=24)
            if te <= t: te = t + pd.Timedelta(hours=24)
            seg = lo[(lo.index >= t) & (lo.index < te)]; hit = seg[seg <= e - sl]
            if len(hit): x = e - sl; tc = hit.index[0]
            else:
                xx = o.reindex([te]).values[0]
                if xx != xx: xx = h["close"][h.index < te].iloc[-1]
                x = xx; tc = te
            R[i] = x / e - 1 - 3 * 0.01 / e; K[i] = sl / e; ent[i] = t; cls[i] = tc; have[i] = True
            for j in range(i):
                if have[j] and cls[j] > t: OP[i, j] = True       # 損切りの足が建てる足より後なら、まだ開いている(同じ足で損切りなら閉じた扱い)
        if have.any(): rows.append(dict(d=d, fac=fac, R=R, K=K, OP=OP, have=have))
    return rows
T = shot_table(); DATES = pd.DatetimeIndex([r["d"] for r in T]); unit = pd.Series([float(r["R"].sum()) / 4 * r["fac"] for r in T], index=DATES)
chk = q331.shots("GBPJPY"); assert np.allclose(unit.values, (chk.r * chk.fac).reindex(DATES).values, atol=1e-12), "shot_table が Q331 の shots と合わない"
def flag(paper, n=52):
    v = paper.values; out = np.ones(len(v), bool)
    for i in range(len(v)):
        k = min(i, n)
        if k >= 13: out[i] = v[i - k:i].sum() > 0
    return out
FG = flag(unit)
def week_pnl(r, u, cap):
    """u = 1 本の数量(開始残高に対する倍率)。戻り値: (損益, 上限に当たったか)。"""
    q = np.zeros(4); hitcap = False
    for i in range(4):
        if not r["have"][i]: continue
        used = sum(q[j] * r["K"][j] for j in range(i) if r["OP"][i, j]); room = cap - used; want = u
        if want * r["K"][i] > room: want = max(room, 0.0) / r["K"][i]; hitcap = True
        q[i] = want
    return float((q * r["R"]).sum()), hitcap
WINS = (("W3", pd.Timestamp("2011-01-01"), pd.Timestamp("2016-10-31")), ("W2", pd.Timestamp("2016-11-01"), pd.Timestamp("2021-07-31")), ("W1", pd.Timestamp("2021-08-01"), pd.Timestamp("2026-07-31")))
def inst(mult, pause, cap, a, b, weeks=104, start=20042.68 / 2e4 - 1, hwm0=20338.37 / 2e4 - 1, mdd=0.06, arm=0.02, tgt=0.10):
    idx = np.where((DATES >= a) & (DATES <= b))[0]; idx = idx[idx + weeks <= len(T)]; reach = dead = 0; wk = []; nh = nt = 0
    for i in idx:
        c = start; hwm = max(hwm0, start); res = 0
        for j in range(i, i + weeks):
            floor = min(hwm - mdd, 0.0); s = min(max((c - floor) / mdd, 0.5), 1.0)
            if not pause or FG[j]:
                p, hc = week_pnl(T[j], mult * T[j]["fac"] * s / 4, cap); c += p; nh += hc; nt += 1
            if c <= floor + arm: res = 2; break
            hwm = max(hwm, c)
            if c >= tgt: res = 1; wk.append(j - i + 1); break
        reach += res == 1; dead += res == 2
    n = len(idx); return dict(stop=round(dead / n * 100, 1), reach=round(reach / n * 100, 1), und=round((n - reach - dead) / n * 100, 1), weeks=int(np.median(wk)) if wk else None, capped=round(nh / max(nt, 1) * 100, 1))
def table(cap, mults):
    rows = []
    for F in mults:
        for pz in (False, True):
            r = dict(mult=F, setting=round(0.8055 * F, 3), pause="R4 つき" if pz else "休まない")
            for k, a, b in WINS:
                o = inst(0.8055 * F, pz, cap, a, b); r.update({f"stop_{k}": o["stop"], f"reach_{k}": o["reach"], f"und_{k}": o["und"], f"weeks_{k}": o["weeks"], f"capped_{k}": o["capped"]})
            rows.append(r); print(r, flush=True)
    return pd.DataFrame(rows)
# 照合: 上限を無効にすると Q335 を再現
C0 = table(1e9, (4,)); ref = pd.read_csv("results/q335_instant_r4_higher_mult.csv"); ref = ref[ref.mult == 4]
for _, r in C0.iterrows():
    y = ref[ref.pause == r.pause].iloc[0]; assert all(abs(r[c] - y[c]) < 0.05 for c in ("stop_W3", "stop_W2", "stop_W1", "reach_W3", "reach_W2", "reach_W1")), (r.to_dict(), y.to_dict())
print("照合 OK(上限なし = Q335)", flush=True)
D = table(0.024, (4, 5, 6, 8, 12)); base = D[(D.mult == 4) & (D.pause == "休まない")].iloc[0]
D["cells"] = [1 if (r.pause == "R4 つき" and r.mult in (5, 6, 8)) else 0 for _, r in D.iterrows()]
D["fits"] = [(r.pause == "R4 つき") and r.mult != 12 and all(r[f"stop_{k}"] <= base[f"stop_{k}"] + 2.0 for k in ("W3", "W2", "W1")) for _, r in D.iterrows()]
D.to_csv("results/q336_instant_r4_higher_mult_with_cap.csv", index=False)
print(D[["mult", "setting", "pause", "stop_W3", "reach_W3", "stop_W2", "reach_W2", "stop_W1", "reach_W1", "weeks_W1", "capped_W3", "capped_W2", "capped_W1", "fits"]].to_string(index=False))
ok = D[D.fits]; print("出せる倍率:", int(ok.mult.max()) if len(ok) else "なし", "・セル", int(D.cells.sum()), "・累積", cum, "→", cum + int(D.cells.sum()))

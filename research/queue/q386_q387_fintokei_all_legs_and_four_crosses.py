# -*- coding: utf-8 -*-
"""docs/244 Q386(I-58・セル 5)・Q387(I-57・セル 4)(2027-01-02 登録・毎朝の改良検証): Fintokei 3 口座の月曜 × 0.75 を、配備中の USDJPY の逆張り(v4)と水曜ロールを入れて確かめ直す / ルビー・パールの円クロスを 2 本から 4 本に分ける。
Q310 の口座模型(時間の順)の ep に、逆張り(台帳・持ち越しの含み損益・その日の最悪)とロール(水曜・日次)を足す。q310 のファイルは変更しない(文字列の置き換え)。逆張り 0・ロール 0 なら元の ep と同じ。
日足 = 月曜の側は Q385 と同じ(保存庫の data_dukascopy)。逆張りだけは Yahoo の日足(data_live/USDJPY_rf.csv・研究の v4 と同じ出どころ)。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q386_q387_fintokei_all_legs_and_four_crosses.py chk | v4 | p <トパーズ|ルビー|パール> <52|104> [月内の停止 2(既定)|3(EA どおり・参考)] | sum <累積セル数>   出力: results/q386_*.csv"""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import numpy as np, pandas as pd, recentfit_screen as base
_ARGV = list(sys.argv); PART = _ARGV[1]; HALT = int(_ARGV[4]) if PART == "p" and len(_ARGV) > 4 else 2; K6 = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2"); TMP = tempfile.gettempdir(); _fetch0 = base.fetch
ROLL_X = 4.5; WF = {"GBPJPY": 0.2603, "EURJPY": 0.2663, "AUDJPY": 0.2152, "USDJPY": 0.2583}
#          キー, いまの残高, ガード, 月曜の倍率, 指数の係数, 逆張りの名目, 夜の指数の係数(1.39 / 1.5)
ACC = {"トパーズ": ("6104739", 33801952 / 35e6 - 1, 0.026, 8.0, 0.5, 0.0, 0.0), "ルビー": ("6104736", 9545035 / 1e7 - 1, 0.024, 8.35, 1.0, 12.0 * 0.304, 0.0), "パール": ("6071612", 4826158 / 5e6 - 1, 0.024, 5.57, 1.0, 8.0 * 0.304, 1.39 / 1.5)}
FORMS = {"基準(いま)": (1.0, 1.0, False), "L × 0.75": (0.75, 0.75, False), "LV × 0.75・逆張りなし": (0.75, 0.0, False), "D4 4 本・同じ合計": (1.0, 1.0, True), "D4L 4 本 × 0.75": (0.75, 0.75, True)}
NOMON = {pd.Timestamp("2018-12-31")}                                          # 月曜の足のデータが無く、Q307 のロールの系列に入っていない週(2019-01-02 の円の急騰を含む。EA も年末年始は建てない)
def day_file(n):                                                              # Q385 と同じ
    p = f"data_dukascopy/{n}_day.csv"
    if os.path.exists(p): return p
    t = os.path.join(TMP, f"q386_{os.getpid()}_{n}.csv")
    if not os.path.exists(t): pd.read_csv(f"data_dukascopy/{n}_hour.csv.gz", parse_dates=["timestamp"]).set_index("timestamp").resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().to_csv(t)
    return t
V4SRC = os.environ.get("Q386_V4SRC", "yahoo")                                  # 参考: duka = 逆張りの合図を Dukascopy の日足(UTC 区切り・〜2025-12-31)で作る
def ledger(p="USDJPY"):
    """recentfit_screen.v4_cell と同じ規則(Q321 の v4_trades と同じ)で、取引ごとに 日付・日次の損益・その日の最悪 を返す。"""
    base.fetch = lambda n: f"data_live/{n}_rf.csv" if V4SRC == "yahoo" else f"data_dukascopy/{n}_day.csv"; df = base.load_daily(p); ref = base.v4_cell(p); base.fetch = _fetch0
    o, hh, ll, c = (df[k].values for k in ("open", "high", "low", "close")); idx = df.index; n = len(c); rsi = base.rsi_w(c); atr = base.atr_d(hh, ll, c); bb = 20; cost = 2 * base.pip_size(p); T = []; i = bb + 2
    while i < n - 1:
        win = c[i - bb:i]; mean = win.mean(); sd = win.std(ddof=1); z = (c[i] - mean) / sd if sd > 0 else 0; down = up = 0
        for k in range(12):
            if i - k - 1 >= 0 and c[i - k] < c[i - k - 1]: down += 1
            else: break
        for k in range(12):
            if i - k - 1 >= 0 and c[i - k] > c[i - k - 1]: up += 1
            else: break
        ret = (c[i] - c[i - 1]) / c[i - 1] if c[i - 1] else 0
        buy = int(rsi[i] < 35) + int(z < -1.5) + int(down >= 3) + int(ret < -.005); sell = int(rsi[i] > 65) + int(z > 1.5) + int(up >= 3) + int(ret > .005)
        sig = 1 if (buy >= 4 and buy > sell) else (-1 if (sell >= 4 and sell > buy) else 0)
        if sig == 0: i += 1; continue
        entry = o[i + 1]; sld = 1.5 * atr[i]; tpd = 1.2 * sld
        if sld <= 0 or entry <= 0: i += 1; continue
        sl = entry - sig * sld; tp = entry + sig * tpd; ex = None; j = i + 1; held = 0
        while j < n and held < 8:
            if sig > 0:
                if ll[j] <= sl: ex = sl; break
                if hh[j] >= tp: ex = tp; break
            else:
                if hh[j] >= sl: ex = sl; break
                if ll[j] <= tp: ex = tp; break
            j += 1; held += 1
        jx = min(j, n - 1); ex = c[jx] if ex is None else ex; prev = entry; ds, pn, wo = [], [], []
        for t in range(i + 1, jx + 1):
            px = ex if t == jx else c[t]; r = sig * (px - prev) / entry; adv = max(ll[t], sl) if sig > 0 else min(hh[t], sl); wr = sig * (adv - prev) / entry
            if t == i + 1: r -= cost / entry; wr -= cost / entry
            ds.append(idx[t]); pn.append(r); wo.append(min(r, wr)); prev = px
        T.append(dict(dates=ds, pnl=pn, worst=wo, sig=sig)); i = max(i + 1, j)
    return T, ref
def v4_arrays(T, MONS, W):
    """模型の日の番号(5 × 週 + 曜日)ごとに: 取引の番号・初日か・前日までの含み損益・その日の損益・その日の最悪。"""
    N = 5 * W; DID = {pd.Timestamp(d) + pd.Timedelta(days=i): 5 * w + i for w, d in enumerate(MONS) for i in range(5)}; TID = np.full(N, -1); FIRST = np.zeros(N, bool); VF, VC, VL = np.zeros(N), np.zeros(N), np.zeros(N)
    for k, t in enumerate(T):
        cum = np.cumsum(t["pnl"]); ids = [DID.get(pd.Timestamp(x).normalize()) for x in t["dates"]]
        for m, did in enumerate(ids):
            if did is None: continue
            TID[did] = k; VC[did] = t["pnl"][m]; VL[did] = t["worst"][m]; VF[did] = cum[m - 1] if m else 0.0; FIRST[did] = m == 0
    return TID, FIRST, VF, VC, VL
def patch_ep(src):
    a = src.index("def ep(ML, tag"); b = src.index("def runx("); e = src[a:b]
    def rep(s, old, new): assert s.count(old) == 1, old; return s.replace(old, new)
    e = rep(e, "mkey = None; mf = 0; tmon = None", "mkey = None; mf = 0; tmon = None; dead = int(TID[5 * s]) if (VW > 0 and TID[5 * s] >= 0 and not FIRST[5 * s]) else -2")
    e = rep(e, "real = 0.0; mon_closed = False;", "real = 0.0; vwk = 0.0; mon_closed = False;")
    e = rep(e, "halted = mf >= 2; a = 24 * i", f"halted = mf >= {HALT}; a = 24 * i;" + " did = 5 * w + i; vfc = 0.0; vday = 0.0; vclose = 0.0; rday = RW * RDA[did] if (RW > 0 and not halted) else 0.0\n            if VW > 0 and TID[did] >= 0:\n                if FIRST[did] and halted: dead = int(TID[did])\n                if TID[did] != dead: vfc = VW * VF[did]; vclose = VW * VC[did]; vday = vfc + (VW * VL[did] if tag == \"lo\" else vclose)")
    e = rep(e, "metric = mm + fl; hit", "metric = mm + fl + vday + min(rday, 0.0); hit")
    e = rep(e, "gcum = (flc if e is not None else 0.0) - f0 + real; mpath", "gcum = (flc if e is not None else 0.0) - f0 + real + vwk; mpath")
    e = rep(e, "            if len(hit):\n                k = int(hit[0]); adj", "            vadd = (vday - vfc + min(rday, 0.0)) if len(hit) else (vclose + rday)\n            if len(hit) and (vday != 0.0 or rday != 0.0): st[\"xfire\"] = st.get(\"xfire\", 0) + int(float((metric - vday - min(rday, 0.0))[int(hit[0])]) > -g)\n            if len(hit) and VW > 0 and TID[did] >= 0: dead = int(TID[did])\n            if len(hit):\n                k = int(hit[0]); adj")
    e = rep(e, "elif not fired_wk: peakv = max(peakv, float(np.max(mpath + gcum)))", "elif not fired_wk: peakv = max(peakv, float(np.max(mpath + gcum)), float(np.ravel(mpath + gcum)[-1]) + vadd)")
    e = rep(e, "            prev = pc[w, a + 23]\n", "            vwk += vadd; prev = pc[w, a + 23]\n")
    e = rep(e, "x = mon_val + (fend - f0 + real); st[\"weeks\"] += 1", "x = mon_val + (fend - f0 + real) + vwk; st[\"weeks\"] += 1")
    return src[:a] + e + src[b:]
def load(H):
    base.fetch = day_file; P = os.path.join(HERE, "q310_tsmom_gold_added_to_eval_accounts.py"); src = open(P, encoding="utf-8").read(); g = 'pd.read_csv("data_live/XAUUSD_rf.csv")'
    assert src.count(g) == 1 and src.count("s + 52") == 4 and src.count("s + 51") == 1 and src.count("return 0, 52") == 2
    src = patch_ep(src).replace(g, 'pd.read_csv("data_dukascopy/XAUUSD_day.csv").query("volume > 0")').replace("s + 52", f"s + {H}").replace("s + 51", f"s + {H - 1}").replace("return 0, 52", f"return 0, {H}")
    M = {"__name__": "q310mod", "__file__": P, "VW": 0.0, "RW": 0.0}; sys.argv = [P]; exec(compile(src, P, "exec"), M); MONS, W = M["MONS"], M["W"]; T, ref = ledger(); M["TID"], M["FIRST"], M["VF"], M["VC"], M["VL"] = v4_arrays(T, MONS, W)
    RD = M["n3"]["RD"]; M["RDA"] = np.array([0.0 if pd.Timestamp(d) in NOMON else RD.get(pd.Timestamp(d) + pd.Timedelta(days=i), 0.0) for d in MONS for i in range(5)]); return M, T, ref
if PART == "chk":
    M, T, ref = load(52); tot = sum(sum(t["pnl"]) for t in T); MONS, W = M["MONS"], M["W"]; RD = M["n3"]["RD"]
    print(f"照合 (b) 台帳 {len(T)} 本の合計 {tot:.6f} / v4_cell {ref.sum():.6f}({T[0]['dates'][0].date()}〜{T[-1]['dates'][-1].date()})")
    inref = sum(r for t in T for d, r in zip(t["dates"], t["pnl"]) if base.W_ALL0 <= d <= base.W_ALL1); print(f"   v4_cell の窓({base.W_ALL0.date()}〜{base.W_ALL1.date()})だけの台帳の合計 {inref:.6f}"); assert abs(inref - ref.sum()) < 1e-9
    got = M["RDA"].reshape(W, 5).sum(axis=1) * ROLL_X; keep = np.array([pd.Timestamp(d) not in NOMON for d in MONS]); wk = np.array([sum(RD.get(pd.Timestamp(d) + pd.Timedelta(days=j), 0.0) for j in range(1, 7)) for d in MONS]) * ROLL_X
    print(f"照合 (c) ロールの週平均 {got[keep].mean() * 1e4:.2f} bps・最悪の週 {got.min() * 100:.2f}%・0 でない週 {int((got != 0).sum())} / {int(keep.sum())}(Q307: 7.9・−1.74・280 / 507)。除いた週を戻すと {wk.mean() * 1e4:.2f} bps(除いた週のロール {wk[~keep].sum() * 100:+.2f}%)"); assert round(got[keep].mean() * 1e4, 1) == 7.9 and round(got.min() * 100, 2) == -1.74 and int((got != 0).sum()) == 280 and int(keep.sum()) == 507
    PM = M["PM"]
    for wn, sel in (("① 2021-08〜", np.array([d >= PM for d in MONS])), ("② 〜2021-07", np.array([d < PM for d in MONS]))):
        v = M["VC"].reshape(W, 5).sum(axis=1)[sel]; print(f"{wn}: 週 {int(sel.sum())}・逆張り 1 倍の合計 {v.sum() * 100:+.2f}%・週平均 {v.mean() * 1e4:+.2f} bps・取引の初日 {int(M['FIRST'].reshape(W, 5)[sel].sum())}・1 日の最悪 {M['VL'].reshape(W, 5)[sel].min() * 100:.2f}%・ロール {ROLL_X} 倍の合計 {got[sel].sum() * 100:+.2f}%")
elif PART == "v4":                                                            # 参考: 逆張りだけを、取引ごとにガード(2.4%)と並べる
    T, _ = ledger(); rows = []
    for wn, a, b in (("① 2021-08〜", "2021-08-01", "2026-07-31"), ("② 2016-11〜2021-07", "2016-11-01", "2021-07-31")):
        S = [t for t in T if pd.Timestamp(a) <= t["dates"][0] <= pd.Timestamp(b)]
        for m, g in ((2.432, 0.024), (3.648, 0.024), (1.824, 0.024), (2.736, 0.024)):
            full = np.array([sum(t["pnl"]) * m for t in S]); cut = []; nf = 0
            for t in S:
                c = 0.0; res = None
                for x, w in zip(t["pnl"], t["worst"]):
                    if (c + w) * m <= -g: res = -1.1 * g; nf += 1; break
                    c += x
                cut.append(c * m if res is None else res)
            cut = np.array(cut); rows.append(dict(window=wn, mult=m, trades=len(S), per_year=round(len(S) / (4.99 if wn[0] == "①" else 4.75), 1), guard_hits=nf, hit_pct=round(nf / len(S) * 100), sum_no_guard_pct=round(full.sum() * 100, 1), sum_with_guard_pct=round(cut.sum() * 100, 1), win_pct_no_guard=round((full > 0).mean() * 100), win_pct_with_guard=round((cut > 0).mean() * 100), worst_trade_no_guard_pct=round(full.min() * 100, 1)))
    V = pd.DataFrame(rows); V.to_csv(f"results/q386_v4_trades_vs_guard{'' if V4SRC == 'yahoo' else '_v4duka'}.csv", index=False); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 20); print(V.to_string(index=False))
    Y = pd.Series({t["dates"][0]: sum(t["pnl"]) for t in T}); print("年別(1 倍・取引の初日の年・%):", (Y.groupby(Y.index.year).sum() * 100).round(2).to_dict())
elif PART == "p":
    nm, H = _ARGV[2], int(_ARGV[3]); key, now, gd, mm, fi, v4, nk = ACC[nm]; M, _, _ = load(H); _, _, mm0, skew, tilt, smin, mode, fi0, s0, tg, pad, sw = [s for s in M["SC"] if s[1] == key][0]; assert (mm0, fi0) == (mm, fi); ns = None
    if nk:
        P9 = os.path.join(HERE, "q379_night_index_off_or_half_7058_fn6201.py"); sys.argv = [P9, "head"]; ns = {"__file__": P9, "__name__": "q379_head"}; exec(compile(open(P9, encoding="utf-8").read().split('if PART == "chk":')[0], "q379_head", "exec"), ns); ns["install_night"](M)
    norm_items, make_fac, mon_levels, MODE, LV = (M[k] for k in ("norm_items", "make_fac", "mon_levels", "MODE", "LV")); TOP = len(LV) - 1; C = {}
    def scene(f, four):                                                       # q310 の scene と同じ。4 本の形は円クロスの重みだけを替える
        if (f, four) not in C:
            it = norm_items(key)[0]; it = [(s, i, (w * fi / f if i else w)) for s, i, w in it]                  # 指数の枠は大きさを変えない
            if four: it = [(s, False, w) for s, w in WF.items()] + [x for x in it if x[1]]
            ex = ns["night_items"](mm * f, nk) if nk else []; MODE["k"] = mode; ML = mon_levels(it + list(ex), None, make_fac(it, skew, 0.5 if tilt else None), mm * f, list(range(len(LV)))); MODE["k"] = None; C[(f, four)] = {li: ML[li] for li in range(len(LV))}
        return C[(f, four)]
    def row(form, f, vx, four, rw, cells, note=""):
        M["VW"], M["RW"] = v4 * vx, rw; r = M["evalrow"](scene(f, four), gd, now, tg, pad, smin, 0.0, sw); M["VW"] = M["RW"] = 0.0; return dict(acct=nm, form=form, H=H, cells=cells, note=note, v4=round(v4 * vx, 3), roll=rw, **{k: r[k] for k in (*K6, "fires_W1", "fires_W2")})
    rows = [row("照合: 基準・月曜だけ", 1.0, 0.0, False, 0.0, 0, "照合"), row("照合: × 0.75・月曜だけ", 0.75, 0.0, False, 0.0, 0, "照合")]
    if nk: R = pd.read_csv("results/q383_part_p_%d.csv" % H); ref = [R[R.form == x].iloc[0] for x in ("基準(いま)", "L 月曜 × 0.75(夜は 1.39)")]
    else: R = pd.read_csv("results/q385_part_%d.csv" % H); R = R[R.acct == nm]; ref = [R[R.form == x].iloc[0] for x in ("基準(いま)", "L 月曜 × 0.75")]
    if HALT == 2:
        for a, b in zip(rows, ref): assert all(abs(a[k] - b[k]) < 0.05 for k in K6), ("照合 (a)", a, b.to_dict())
        print("照合 (a) OK", nm, H, flush=True)
    for form, (f, vx, four) in FORMS.items():
        if v4 == 0 and (form.startswith("LV") or four): continue
        rows.append(row(form, f, vx, four, ROLL_X, 0 if form.startswith("基準") else 1)); print({k: rows[-1][k] for k in ("form", "H", *K6, "fires_W1", "fires_W2")}, flush=True)
    for form, vx, rw in (("参考: 基準 + ロールだけ", 0.0, ROLL_X), ("参考: 基準 + 逆張りだけ", 1.0, 0.0)):
        if v4 == 0: continue
        rows.append(row(form, 1.0, vx, False, rw, 0, "参考"))
    pd.DataFrame(rows).to_csv(f"results/q386_part_{key}_{H}{'' if HALT == 2 else '_halt3'}{'' if V4SRC == 'yahoo' else '_v4duka'}.csv", index=False)
else:
    cum = int(_ARGV[2]); B = pd.concat([pd.read_csv(f"results/q386_part_{v[0]}_{h}.csv") for v in ACC.values() for h in (52, 104)], ignore_index=True); rows = []
    for nm in ACC:
        g = lambda fm, h: B[(B.acct == nm) & (B.form == fm) & (B.H == h)].iloc[0]; b = g("基準(いま)", 104)
        for fm in B[(B.acct == nm) & (B.H == 104)].form:
            r, r5 = g(fm, 104), g(fm, 52); j = bool(r.cells); c1 = all(r[f"fail_{w}"] <= b[f"fail_{w}"] for w in ("W1", "W2")); c3 = all(r[f"reach_{w}"] >= b[f"reach_{w}"] - 3 for w in ("W1", "W2"))
            rows.append(dict(acct=nm, form=fm, cells=int(r.cells), v4=r.v4, roll=r.roll, **{f"{k}_104": r[k] for k in K6}, **{f"{k}_52": r5[k] for k in K6}, fires_W1=r.fires_W1, fires_W2=r.fires_W2, fail_sum=round(r.fail_W1 + r.fail_W2, 1), c1=bool(c1) if j else None, c3=bool(c3) if j else None))
    Q = pd.DataFrame(rows); Q.to_csv("results/q386_q387_fintokei_all_legs.csv", index=False); pd.set_option("display.width", 330); pd.set_option("display.max_columns", 40); print(Q.to_string(index=False)); print("累積", cum, "→", cum + int(Q.cells.sum()))

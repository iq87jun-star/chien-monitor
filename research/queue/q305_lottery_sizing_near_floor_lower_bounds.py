# -*- coding: utf-8 -*-
"""[Q305 は下の説明を参照。以下は Q286 と同じ前半]
docs/244 Q286(2026-11-25 登録・ユーザー「各口座最適ガードを考案してください」・セル 63): 口座ごとのガードの最適な組み合わせ(Fintokei 3 口座・FTMO 50k 2 口座)。
組み合わせ(8): SKEW の見送り × 200 日線の上 0.5 倍 × 損失枠の縮小(下限 0.5)。場面(9): 5 口座のいまの段階と次の段階。「いま」の開始残高は 2026-11-25 06:22 JST。
倍率・決済の型・日次ガードは Q263b の場面のまま。夜の指数は配備・予定どおり(FTMO 7058 いま・パール いま・FTMO 50k 次・トパーズ 次・パール 次)。
判定: 各セル = Q233 の ev_ok(その場面のいまの組み合わせに対して)。その場面の最適 = ev_ok の中で(① 到達 − 失格)+(② 到達 − 失格)が最大。無ければ「いまの組み合わせが最適」。
使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q286_guard_combo_per_account_eval.py <累積セル数>   出力: results/q286_guard_combo_eval.csv"""
import os, sys, itertools
_ARGV = list(sys.argv)
HERE = os.path.dirname(os.path.abspath(__file__)); _s = open(os.path.join(HERE, "q263b_monday_night_index_account_model.py"), encoding="utf-8").read()
n = {"__name__": "q263b_head", "__file__": os.path.join(HERE, "q263b_monday_night_index_account_model.py")}; exec(compile(_s.split("\nrows = []\n")[0], "q263b_head", "exec"), n)
np, pd = n["np"], n["pd"]; n3 = n["n3"]; norm_items, make_fac, build_full, sim_eval, MODE, PM, table_x, paths_fac, ev_ok = (n[k] for k in ("norm_items", "make_fac", "build_full", "sim_eval", "MODE", "PM", "table_x", "paths_fac", "ev_ok")); VIX = n3["VIX"]; _hot0 = n["hot"]; _C = {}
def _v(d): x = VIX.reindex([pd.Timestamp(d) - pd.Timedelta(days=3)], method="ffill").values[0]; return x if x == x else 0.0
HOTF = {"L": lambda d: 25 < _v(d) <= 30, "H": lambda d: _v(d) > 30}
def band_table(sym, band):                                                  # Q269b と同じ
    k = (sym, band)
    if k not in _C: n["hot"] = HOTF[band]; n["_N"].pop(sym, None); _C[k] = n["night_table"](sym); n["_N"].pop(sym, None); n["hot"] = _hot0
    return _C[k]
paths_fac.__globals__["table"] = lambda sym, idx: band_table(sym[:-2], sym[-1]) if sym[-2:] in ("@L", "@H") else table_x(sym, idx)
IDX = ("NAS100", "US500", "US30", "JP225", "UK100"); NIGHT = [(s + "@L", True, 0.05) for s in IDX] + [(s + "@H", True, 0.10) for s in IDX]
# ---------------- Q305 ----------------
# docs/244 Q305(2026-12-01 登録・毎朝の改良検証・台帳 I-16・セル 7): 宝くじ(FTMO 100k・第 1 段階)— いまの残高(91,717 = −8.28%・全停止まで 1.2%)から、月曜の倍率と縮小の下限。
# 枠組みは Q300 と同じ。型: 倍率 {8.0, 10.0} × 縮小の下限 {0.5, 0.3, 0.2, 0.1}。基準 = 8.0 × 0.5。判定 = ev_ok / 悪化 / 影響なし。選び方 = 改善の型をすべて挙げ score 最大。無ければいまのまま。
# 照合: (1) Q263b の行 (2) 開始 −7.25% で Q300 の 4 行と一致。
# 使い方: cd research && PYTHONPATH=queue python3 -W ignore queue/q305_lottery_sizing_near_floor_lower_bounds.py <累積セル数>   出力: results/q305_lottery_near_floor.csv
KEY = "531343523"; START = 91717 / 1e5 - 1; START300 = 92749 / 1e5 - 1; TARGET = 0.10; PAD = 0.005; G = 0.04; MULTS = (8.0, 10.0); SMINS = ((0.5, "下限 0.5"), (0.3, "下限 0.3"), (0.2, "下限 0.2"), (0.1, "下限 0.1"))
def worse(b, v): return bool(any(v[f"reach_{w}"] < b[f"reach_{w}"] - 1.0 or v[f"fail_{w}"] > b[f"fail_{w}"] + 1.0 for w in ("W1", "W2")))
def run(T, dates, start, smin, weeks=52):
    r = {}
    for wn, sel in (("W1", np.array([d >= PM for d in dates])), ("W2", np.array([d < PM for d in dates]))):
        cols = np.arange(len(dates))[sel]; rr = [sim_eval(T[tag], cols, start, TARGET, 0.10, PAD, smin, False, weeks=weeks) for tag in ("lo", "cl")]; r[f"reach_{wn}"] = round(min(x[0] for x in rr), 1); r[f"fail_{wn}"] = round(max(x[1] for x in rr), 1); r[f"weeks_{wn}"] = max((x[2] or 0) for x in rr)
    return r
def stop8(T, dates, start, smin):                                            # 8 週以内の全停止(併記)
    out = []
    for sel in (np.array([d >= PM for d in dates]), np.array([d < PM for d in dates])):
        cols = np.arange(len(dates))[sel]; out.append(round(max(sim_eval(T[tag], cols, start, TARGET, 0.10, PAD, smin, False, weeks=8)[1] for tag in ("lo", "cl")), 1))
    return out
if __name__ == "__main__":
    cum = int(_ARGV[1]); N = 7; rows = []; items, _, g0 = norm_items(KEY); assert abs(g0 - G) < 1e-12
    MODE["k"] = "E1"; T, dates = build_full(list(items), None, G, make_fac(items, True, None), 8.0); MODE["k"] = None; c = run(T, dates, 97354 / 1e5 - 1, 0.5); print("照合 1(Q263b 宝くじ いま・現行 = 79.9 / 5.2 / 20・44.3 / 22.5 / 24):", c, flush=True)
    assert (c["reach_W1"], c["fail_W1"], c["weeks_W1"], c["reach_W2"], c["fail_W2"], c["weeks_W2"]) == (79.9, 5.2, 20, 44.3, 22.5, 24), c
    fac = make_fac(items, True, 0.5); res = {}; r300 = pd.read_csv("results/q300_lottery_sizing.csv"); CK = ("reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2")
    for mm in MULTS:
        its = list(items) + [(s_, i, w * 0.25 * 8.0 / mm) for s_, i, w in NIGHT]; MODE["k"] = "E1"; T, dates = build_full(its, None, G, fac, mm); MODE["k"] = None; gr = round(float(max((T[t][1][-1] > 0).mean() for t in ("lo", "cl"))) * 100, 1)
        for smin, sn in SMINS:
            if smin in (0.5, 0.3):                                           # 照合 2
                c2 = run(T, dates, START300, smin); y = r300[(abs(r300["mult"] - mm) < 1e-9) & (r300["shrink"] == sn)].iloc[0]; assert all(abs(c2[k] - y[k]) < 0.05 for k in CK), (mm, sn, c2, y.to_dict())
            r = run(T, dates, START, smin); r2 = run(T, dates, START, smin, weeks=104); r["score"] = round(r["reach_W1"] - r["fail_W1"] + r["reach_W2"] - r["fail_W2"], 1)
            r.update({f"reach104_{w}": r2[f"reach_{w}"] for w in ("W1", "W2")}); r.update({f"fail104_{w}": r2[f"fail_{w}"] for w in ("W1", "W2")}); s8 = stop8(T, dates, START, smin); r["stop8_W1"], r["stop8_W2"] = s8; r["guard_rate_full"] = gr; res[(mm, sn)] = r
        print("done mult", mm, "(照合 2 OK)", flush=True)
    b = res[(8.0, "下限 0.5")]
    for (mm, sn), r in res.items():
        isb = (mm == 8.0 and sn == "下限 0.5"); v = "基準" if isb else ("改善" if ev_ok(b, r) else ("悪化" if worse(b, r) else "影響なし"))
        tag = [] if isb else ((["勝負型"] if all(r[f"reach_{w}"] >= b[f"reach_{w}"] + 2.0 for w in ("W1", "W2")) else []) + (["延命型"] if all(r[f"fail_{w}"] <= b[f"fail_{w}"] - 10.0 for w in ("W1", "W2")) else []))
        rows.append(dict(mult=mm, shrink=sn, cells=0 if isb else 1, verdict=v, ref_tag="・".join(tag), **r))
    D = pd.DataFrame(rows); D.to_csv("results/q305_lottery_near_floor.csv", index=False); assert int(D.cells.sum()) == N
    pd.set_option("display.width", 330); pd.set_option("display.max_rows", 200)
    print(f"\n== Q305(累積セル {cum} + {N} = {cum + N}・宝くじ いま 開始 {START * 100:+.2f}%・到達 % / 失格(全停止)% / 中央の週数・W1 = 2021-08〜・W2 = 〜2021-07) =="); print(D[["mult", "shrink", "guard_rate_full", "reach_W1", "fail_W1", "weeks_W1", "reach_W2", "fail_W2", "weeks_W2", "score", "verdict", "ref_tag", "stop8_W1", "stop8_W2", "reach104_W1", "fail104_W1", "reach104_W2", "fail104_W2"]].to_string(index=False))
    ok = D[(D.cells == 1) & (D.verdict == "改善")].sort_values("score", ascending=False)
    print("\n選び方: 改善の型 =", [(r.mult, r.shrink, r.score) for r in ok.itertuples()] if len(ok) else "なし → いまのまま(8.0 倍 × 下限 0.5)", "/ 基準 score", float(D[D.cells == 0].score.iloc[0]))
    print("併記: 勝負型 =", [(r.mult, r.shrink) for r in D[D.ref_tag.str.contains("勝負型")].itertuples()], "・延命型 =", [(r.mult, r.shrink) for r in D[D.ref_tag.str.contains("延命型")].itertuples()])
    print(f"セルの判定: 改善 {int((D.verdict == '改善').sum())}・影響なし {int((D.verdict == '影響なし').sum())}・悪化 {int((D.verdict == '悪化').sum())} / {N}")

# -*- coding: utf-8 -*-
"""docs/244 Q328(セル 6・2026-12-16 登録): Instant(本口座)を GBPJPY だけにした場合に出せる倍率。
使い方: cd research && python3 -W ignore queue/q328_instant_gbpjpy_only_mult.py <all|gbp> <F>   (1 行を出力。まとめは results/q328_instant_gbpjpy_only_mult.csv)"""
import os, sys
_MODE = sys.argv[1]; _F = float(sys.argv[2])
HERE = "/home/user/chien-monitor/research/queue"; sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
_src = open(os.path.join(HERE, "q234_apply_all_summary.py"), encoding="utf-8").read().split("\nV = [(")[0]; n4 = {"__name__": "q234_head", "__file__": os.path.join(HERE, "q234_apply_all_summary.py")}; exec(compile(_src, "q234_head", "exec"), n4)
np, pd = n4["np"], n4["pd"]; fxs, ixs, tot, MM, cap, g, SWAP, fac_state, build, paths_fac, EXIT, P0, P1, PM, LV, mdd, ARM = (n4[k] for k in ("fxs", "ixs", "tot", "MM", "cap", "g", "SWAP", "fac_state", "build", "paths_fac", "EXIT", "P0", "P1", "PM", "LV", "mdd", "ARM"))
F = _F
it = [(s, False, w / tot * MM * F) for s, w in fxs] + [(SWAP[s], True, w / tot * MM * F) for s, w in ixs]
if _MODE == "gbp": it = [x for x in it if x[0] == "GBPJPY"]
fac = {(s, False): fac_state(s, False, 0.5) for s, w in fxs}; fac.update({(s, True): fac_state(s, True, 0.5) for s, i, w in [(SWAP[s], True, w) for s, w in ixs]})
EXIT["fx"] = "E1"; EXIT["idx"] = True; T, dates = build(lambda lv: paths_fac([(sy, ix, w * lv) for sy, ix, w in it], cap, fac, P0, P1), g, None); EXIT["fx"] = EXIT["idx"] = False; dates = pd.DatetimeIndex(dates)
START = 20042.68 / 2e4 - 1; TGT = 0.10; HWM0 = 20338.37 / 2e4 - 1   # 最高残高(Q234 の開始時の記録)
def run(Tt, cols, weeks=520, n_paths=20000, seed=187):
    pnl, fired = Tt[0][:, cols], Tt[1][:, cols]; n = pnl.shape[1]; rng = np.random.default_rng(seed)
    c = np.full(n_paths, START); hwm = np.full(n_paths, max(HWM0, START)); alive = np.ones(n_paths, bool); fires = np.zeros(n_paths, int); hitw = np.full(n_paths, -1); dead = np.zeros(n_paths, bool)
    for w in range(weeks):
        if w % 4 == 0: fires[:] = 0
        floor = np.minimum(hwm - mdd, 0.0); idx = rng.integers(0, n, n_paths); s = np.clip((c - floor) / mdd, 0.5, 1.0); gi = np.abs(LV[None, :] - s[:, None]).argmin(axis=1)
        act = alive & (fires < 2); c = c + np.where(act, pnl[gi, idx], 0.0); fires += np.where(act, fired[gi, idx], 0)
        d = alive & (c <= floor + ARM); dead |= d; alive &= ~d; hwm = np.maximum(hwm, c)
        h = alive & (c >= TGT); hitw[h] = w + 1; alive &= ~h
    return hitw, dead
call = np.arange(len(dates)); sets = {"2021-08 以降の相場": call[dates >= PM], "それ以前": call[dates < PM]}
for nm, cols in sets.items():
    for tag in ("cl",):
        hw, dead = run(T[tag], cols); ok = hw > 0
        q = lambda p: int(np.percentile(hw[ok], p)) if ok.any() else None
        print(f"ROW\t{_MODE}\t{F}\t{nm}\t{ok.mean()*100:.1f}\t{dead.mean()*100:.1f}\t{q(50)}\t{(ok & (hw<=52)).mean()*100:.1f}\t{(ok & (hw<=104)).mean()*100:.1f}"); print(f"F={F} {nm}: 届く割合(10 年以内) {ok.mean()*100:.1f}%・先に止まる {dead.mean()*100:.1f}%・週数 中央 {q(50)}・早い 25% {q(25)}・遅い 25% {q(75)}・半年以内 {(ok & (hw<=26)).mean()*100:.1f}%・1 年以内 {(ok & (hw<=52)).mean()*100:.1f}%・2 年以内 {(ok & (hw<=104)).mean()*100:.1f}%")
print(f"{_MODE} F={F} 週の平均 % (cl, 満額):", round(float(T['cl'][0][-1].mean())*100, 3), "・週数", len(dates))

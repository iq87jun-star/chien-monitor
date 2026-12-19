#!/usr/bin/env python3
"""FXCM の 1 分足(fetch_fxcm.py で取った週ごとの csv.gz)から、15 分きざみの中値と幅の配列を通貨ごとに作る(numpy の .npz)。
格子は 2012-01-02 00:00 UTC から 15 分ごと。値の無い所は NaN。20:59 UTC の値(06:00 JST 判定の予備)も別の配列に入れる。
使い方: python3 -I build_q15_cache.py <FXCM(2016〜)> <FXCM(2012〜2016)> <出力先のフォルダ> PAIR [PAIR...]
"""
import sys, os, csv, gzip, glob, datetime as dt, numpy as np, concurrent.futures as cf
F1, F0, OUT = sys.argv[1:4]; PAIRS = sys.argv[4:]; T0 = dt.datetime(2012, 1, 2); T1 = dt.datetime(2026, 12, 5); N = int((T1 - T0).total_seconds() // 900); ND = N // 96 + 1
def build(p):
    bid = np.full(N, np.nan); ask = np.full(N, np.nan); b59 = np.full(ND, np.nan); a59 = np.full(ND, np.nan); files = glob.glob(f"{F1}/{p}_*.csv.gz") + glob.glob(f"{F0}/{p}_*.csv.gz")
    for fn in files:
        try:
            for r in csv.reader(gzip.open(fn, "rt")):
                if not r or not r[0][:2].isdigit(): continue
                s = r[0]; mm = s[14:16]
                if mm in ("00", "15", "30", "45"):
                    i = int((dt.datetime(int(s[6:10]), int(s[0:2]), int(s[3:5]), int(s[11:13]), int(mm)) - T0).total_seconds() // 900)
                    if 0 <= i < N and np.isnan(bid[i]): bid[i] = float(r[1]); ask[i] = float(r[5])
                elif mm == "59" and s[11:13] == "20":
                    d = (dt.datetime(int(s[6:10]), int(s[0:2]), int(s[3:5])) - T0).days
                    if 0 <= d < ND: b59[d] = float(r[1]); a59[d] = float(r[5])
        except Exception as e: print(p, fn, repr(e)[:80])
    np.savez_compressed(os.path.join(OUT, p + ".npz"), bid=bid, ask=ask, b59=b59, a59=a59); return p, len(files), int(np.isfinite(bid).sum())
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    with cf.ProcessPoolExecutor(max_workers=4) as ex:
        for r in ex.map(build, [p for p in PAIRS if not os.path.exists(os.path.join(OUT, p + ".npz"))]): print(*r, flush=True)

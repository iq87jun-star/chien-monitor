#!/usr/bin/env python3
"""Q295: HistData.com の無料の公開データから金(XAUUSD)のティック(買値・売値)を 1 か月ずつ取り、1 分ごとの最後の買値・売値だけを残して元の zip を消す(消すのは自分が取ったファイルだけ)。勝ち負けは計算しない。出力はリポジトリに入れない。
使い方: python3 -I -B q295_fetch_gold.py <zip の一時置き場> <出力の置き場> <間隔 秒> 年月-年月 …(例 201601-202611 200903-201512)
出力 <年月>.npz: t0(1970 年からの UTC の分)、b・a(0.001 ドル = 1 の整数、気配の無い分は −1)、days・off(日ごとの、ファイルの時計から UTC への足し分)。時計は q264_fetch_ticks.rule(2018 年まではニューヨーク、2019 年からはロンドンの夏時間の間が 240 分、ほかは 300 分。金の毎日の休みの始まりで確かめた)"""
import sys, os, zipfile, time
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, q264_fetch_ticks as F
tmp, out, gap = sys.argv[1], sys.argv[2], float(sys.argv[3]); bad = 0; T = time.time()
for spec in sys.argv[4:]:
    a, b = spec.split('-'); y, m = int(a[:4]), int(a[4:]); step = 1 if a <= b else -1
    while (y * 100 + m) * step <= int(b) * step:
        f, z = '%s/%d%02d.npz' % (out, y, m), '%s/T_XAUUSD_%d%02d.zip' % (tmp, y, m)
        if not os.path.exists(f):
            try: r = F.fetch(z, 'XAUUSD', y, m)
            except Exception as e: r = repr(e)[:160]
            if r != 'ok':
                bad += 1; print(y, m, r, flush=True)
                if bad >= 3: print('3 回つづけて取れないので止める', flush=True); sys.exit(1)
                time.sleep(30); continue
            bad = 0; w = zipfile.ZipFile(z); size = os.path.getsize(z)
            with w.open([x for x in w.namelist() if x.endswith('.csv')][0]) as h: q = pd.read_csv(h, header=None, names=['t', 'b', 'a', 'v'], usecols=[0, 1, 2], dtype={'t': str, 'b': float, 'a': float})
            w.close(); s = q['t'].str; day = pd.to_datetime(s.slice(0, 8), format='%Y%m%d').to_numpy().astype('datetime64[D]').astype(np.int64); sec = (s.slice(9, 11).astype(int) * 3600 + s.slice(11, 13).astype(int) * 60 + s.slice(13, 15).astype(int)).to_numpy() * 1000 + s.slice(15, 18).astype(int).to_numpy(); ud, iv = np.unique(day, return_inverse=True); off = np.array([F.rule(x) for x in ud]); ms = day * 86400000 + sec + off[iv] * 60000
            o = np.argsort(ms, kind='stable'); mi = ms[o] // 60000; e = np.r_[mi[1:] != mi[:-1], True]; t0 = int(mi[0]); n = int(mi[-1]) - t0 + 1; B, A = np.full(n, -1, np.int32), np.full(n, -1, np.int32); B[mi[e] - t0] = np.rint(q['b'].to_numpy()[o][e] * 1000); A[mi[e] - t0] = np.rint(q['a'].to_numpy()[o][e] * 1000)
            np.savez_compressed(f, t0=t0, b=B, a=A, off=off, days=ud); os.remove(z); print(y, m, '%.1f MB' % (size / 1e6), '回数', len(q), '分', int(e.sum()), '時計', sorted(set(off.tolist())), '%.0f 秒' % (time.time() - T), flush=True); del q, s, day, sec, iv, ms, o, mi, e, B, A; time.sleep(gap)
        m += step
        if m == 13: y, m = y + 1, 1
        if m == 0: y, m = y - 1, 12
print('終わり', flush=True)

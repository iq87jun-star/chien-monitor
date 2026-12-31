#!/usr/bin/env python3
"""Q238 の値の表: HistData の指数の 1 分足(買値)の zip から、UTC の分ごとの始値・終値(× 1000 の整数、無い分は −1)の表を作る。
使い方: python3 -I -B q238_build_table.py <zip の置き場> <出力フォルダー> [記号 …]
時計: 表示時刻 + ずれ = UTC。ずれは表示の日付ごとに、2018-12-31 までは米国の夏時間の日 4 時間・それ以外 5 時間、2019-01-01 からは 3 月最終日曜〜10 月最終日曜の前日 4 時間・それ以外 5 時間。
"""
import sys, os, zipfile, datetime as dt, hashlib
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
D = dt.date; T0 = D(2011, 1, 1); T1 = D(2026, 12, 1); N = (T1 - T0).days * 1440
def nth_sun(y, m, n): d = D(y, m, 1); return d + dt.timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))
def last_sun(y, m): d = D(y, m, 31); return d - dt.timedelta(days=(d.weekday() + 1) % 7)
def offset(d):
    if d.year <= 2018: return 240 if nth_sun(d.year, 3, 2) <= d < nth_sun(d.year, 11, 1) else 300
    return 240 if last_sun(d.year, 3) <= d < last_sun(d.year, 10) else 300
def one(a):
    raw, out, p = a; o = np.full(N, -1, np.int32); c = np.full(N, -1, np.int32); rows = dup = 0; files = sorted(f for f in os.listdir(raw) if f.startswith(p + '_')); base = {}; sha = []
    for f in files:
        b = open(os.path.join(raw, f), 'rb').read(); sha.append((f, hashlib.sha256(b).hexdigest())); z = zipfile.ZipFile(os.path.join(raw, f)); n = [x for x in z.namelist() if x.endswith('.csv')]; assert len(n) == 1, f
        for l in z.read(n[0]).decode('ascii').split('\n'):
            if len(l) < 20: continue
            s = l.split(';'); k = l[:8]
            if k not in base: d = D(int(k[:4]), int(k[4:6]), int(k[6:8])); base[k] = (d - T0).days * 1440 + offset(d)
            i = base[k] + int(l[9:11]) * 60 + int(l[11:13]); rows += 1
            if not 0 <= i < N: continue
            if o[i] >= 0: dup += 1; continue                                                            # 同じ表示時刻の 2 行目・時計の重なりは、先の行を使う
            o[i] = round(float(s[1]) * 1000); c[i] = round(float(s[4]) * 1000)
    np.savez(os.path.join(out, p + '.npz'), o=o, c=c); return p, len(files), rows, dup, int((o >= 0).sum()), sha
if __name__ == '__main__':
    raw, out = sys.argv[1:3]; P = sys.argv[3:] or ['SPXUSD', 'NSXUSD', 'JPXJPY', 'GRXEUR', 'ETXEUR', 'FRXEUR', 'UKXGBP', 'HKXHKD', 'AUXAUD']; S = []
    with Pool(2) as q:
        for p, nf, rows, dup, have, sha in q.imap(one, [(raw, out, p) for p in P]): print(p, 'ファイル', nf, '行', rows, '重なり', dup, '足のある分', have, flush=True); S += sha
    open(os.path.join(out, 'histdata_sha256.txt'), 'w').write(''.join('%s  %s\n' % (h, f) for f, h in S))

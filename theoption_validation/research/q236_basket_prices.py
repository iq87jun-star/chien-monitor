"""Q236・Q237 の共通の部品: 5 つのドルの組の分足の表(q236_build_usd5.py の npz)から、通貨の値・バスケットの値・値幅の決まりを作る。"""
import numpy as np, datetime as dt
P = ('EURUSD', 'GBPUSD', 'USDJPY', 'AUDUSD', 'USDCAD'); U = dt.timezone.utc; EPS = 1e-6
class Prices:
    def __init__(s, npz):
        Z = np.load(npz); s.t0 = int(Z['t0']); s.N = len(Z['EURUSD_o']); s.L = {}; wide = np.zeros(s.N, bool); idx = np.arange(s.N)
        for p in P:
            o, c, w = Z[p + '_o'], Z[p + '_c'], Z[p + '_w']; has = ~np.isnan(o)
            last = np.maximum.accumulate(np.where(has, idx, -10**9)); prev = np.r_[-10**9, last[:-1]]                         # t より前に始まった最後の足
            v = o.copy(); m = ~has & (idx - prev <= 10); v[m] = c[prev[m]]
            wi = np.rint(np.nan_to_num(w, nan=0.0) * 1e6).astype(np.int64); med = float(np.rint(np.nanmedian(w[(idx + s.t0) % 60 == 0]) * 1e6)); wide |= wi > 3 * med; s.L[p] = np.log(v)       # 整数で比べる(ちょうど 3 倍は残す)
            print('  %s 足 %d、毎正時の幅の中央値 %.6f' % (p, has.sum(), med / 1e6))
        s.wide = wide; L = s.L
        s.cur = {'USD': np.zeros(s.N), 'EUR': L['EURUSD'], 'GBP': L['GBPUSD'], 'AUD': L['AUDUSD'], 'JPY': -L['USDJPY'], 'CAD': -L['USDCAD']}
        tot = sum(s.cur.values()); s.bask = {'WLD' + k: s.cur[k] - (tot - s.cur[k]) / 5 for k in ('USD', 'EUR', 'GBP', 'AUD')}                 # 1 つでも欠ければ NaN
    def i(s, d, hh, mm=0): return int(dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=U).timestamp()) // 60 - s.t0
def z(w, n): return (w / n - 0.5) / np.sqrt(0.25 / n) if n else float('nan')

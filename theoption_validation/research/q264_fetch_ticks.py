#!/usr/bin/env python3
"""Q264: HistData.com の無料の公開データ(月ごとのティック、買値・売値)を、サイトの通常のダウンロードの形で 1 つずつ取り、使う時間の窓だけを残して元の zip を消す。勝ち負けは計算しない。
窓(平日ぜんぶ): JST 9:40〜10:10・JST 8:50〜9:02・ロンドン 15:55〜16:12。ファイルの時計は「表示 + 240 分」か「+ 300 分」が UTC。日ごとに 1 分の表と比べて近い方を使う。表に値が無くて比べられない日は、切り替わりの決まり(2018 年までは NY、2019 年からはロンドンの夏時間の間が 240 分。2 つが食い違う週を 1 分の表と比べて、どの年も例外なし)を使う。
使い方: python3 -I -B q264_fetch_ticks.py <zip の一時置き場> <窓の置き場> <q239_build_table.py の npz> <間隔 秒> <通貨:年月-年月> …(例 USDJPY:201201-202512)
出力 = 窓の置き場/<通貨>_<年月>.npz(t = UTC のミリ秒、b・a = 買値・売値の整数〔円は × 1000、ほかは × 100000〕、off・err・days = 日ごとの時計の足し分と、1 分の表との差の真ん中〔pip〕)。1 か月 約 10 MB の取り込み。同じ月が置いてあれば飛ばす。3 回つづけて取れなければ止まる(断られたら、それ以上は取りに行かない)"""
import sys, os, re, time, zipfile, datetime as dt, urllib.request, urllib.parse, http.cookiejar
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
U = dt.timezone.utc; JST, LDN, NYC = ZoneInfo('Asia/Tokyo'), ZoneInfo('Europe/London'), ZoneInfo('America/New_York'); WINS = ((JST, (9, 40), (10, 10)), (JST, (8, 50), (9, 2)), (LDN, (15, 55), (16, 12)))
def rule(q):
    D = dt.date(1970, 1, 1) + dt.timedelta(days=int(q)); z = NYC if D.year < 2019 else LDN; return 240 if dt.datetime(D.year, D.month, D.day, 12, tzinfo=z).dst() else 300
def fetch(path, pair, year, month):
    if os.path.exists(path) and os.path.getsize(path) > 1000: return 'ok'
    page = 'https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/%s/%d/%d' % (pair.lower(), year, month); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    m = re.search(r'<form id="file_down".*?</form>', op.open(page, timeout=60).read().decode('utf-8', 'replace'), flags=re.S)
    if not m: return '入力欄が無い'
    time.sleep(2); body = op.open(urllib.request.Request('https://www.histdata.com/get.php', data=urllib.parse.urlencode(dict(re.findall(r'name="(\w+)" id="\w+" value="([^"]*)"', m.group(0)))).encode(), headers={'Referer': page}), timeout=240).read()
    if body[:2] != b'PK': return 'zip ではない(%d バイト)' % len(body)
    open(path, 'wb').write(body); return 'ok'
def cut(path, out, p, O, T0):
    z = zipfile.ZipFile(path)
    with z.open([x for x in z.namelist() if x.endswith('.csv')][0]) as h: d = pd.read_csv(h, header=None, names=['t', 'b', 'a', 'v'], dtype={'t': str, 'b': float, 'a': float, 'v': str})
    s = d['t'].str; day = pd.to_datetime(s.slice(0, 8), format='%Y%m%d').to_numpy().astype('datetime64[D]').astype(np.int64); ms = (s.slice(9, 11).astype(int) * 3600 + s.slice(11, 13).astype(int) * 60 + s.slice(13, 15).astype(int)).to_numpy() * 1000 + s.slice(15, 18).astype(int).to_numpy(); K = 1000 if p.endswith('JPY') else 100000
    B, A = np.rint(d['b'].to_numpy() * K).astype(np.int32), np.rint(d['a'].to_numpy() * K).astype(np.int32); loc = day * 86400000 + ms; off = np.zeros(len(loc), np.int64); note = []
    for q in np.unique(day):
        g = np.flatnonzero(day == q); mi = loc[g] // 60000; fst = g[np.r_[True, mi[1:] != mi[:-1]]]; e = []
        for o in (240, 300): k = loc[fst] // 60000 + o - T0; ok = (k >= 0) & (k < len(O)); w = O[k[ok]]; h = w >= 0; e.append(np.median(np.abs(w[h] - (B[fst][ok][h] + A[fst][ok][h]))) / 20 if h.sum() >= 30 else 9e9)
        o = rule(q) if min(e) > 1e9 else 240 if e[0] <= e[1] else 300; off[g] = o; note.append((o, min(e)))
    u = loc + off * 60000; keep = np.zeros(len(u), bool)
    for q in range(int(u.min() // 86400000), int(u.max() // 86400000) + 1):
        D = dt.date(1970, 1, 1) + dt.timedelta(days=q)
        if D.weekday() < 5:
            for tz, a, b in WINS: i, j = (int(np.searchsorted(u, int(dt.datetime(D.year, D.month, D.day, *h, tzinfo=tz).timestamp()) * 1000)) for h in (a, b)); keep[i:j] = True
    np.savez_compressed(out, t=u[keep], b=B[keep], a=A[keep], off=np.array([o for o, _ in note]), err=np.array([x for _, x in note]), days=np.unique(day)); return len(u), int(keep.sum()), sorted({o for o, _ in note}), float(np.median([x for _, x in note])), max(x for _, x in note), bool((np.diff(u) >= 0).all())
if __name__ == '__main__':
    if len(sys.argv) < 6: sys.exit(__doc__)
    tmp, out, tab, gap = sys.argv[1], sys.argv[2], np.load(sys.argv[3]), float(sys.argv[4]); T0 = int(tab['t0']); bad = 0
    for spec in sys.argv[5:]:
        p, r = spec.split(':'); a, b = r.split('-'); O = tab[p + '_o']; y, m = int(a[:4]), int(a[4:])
        while (y, m) <= (int(b[:4]), int(b[4:])):
            f, z = os.path.join(out, '%s_%d%02d.npz' % (p, y, m)), os.path.join(tmp, 'T_%s_%d%02d.zip' % (p, y, m))
            if not os.path.exists(f):
                try: msg = fetch(z, p, y, m)
                except Exception as e: msg = repr(e)[:160]
                if msg != 'ok':
                    bad += 1; print(p, y, m, msg, flush=True)
                    if bad >= 3: sys.exit('3 回つづけて取れないので止める')
                    time.sleep(30); continue
                bad = 0; n, k, o, e, w, srt = cut(z, f, p, O, T0); os.remove(z); print(p, y, m, '本数 %d・残した %d・時計 %s・1 分の表との差 %.2f pip(いちばん大きい日 %.2f)%s' % (n, k, o, e, w, '' if srt else '・並びが前後している'), flush=True); time.sleep(gap)
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)

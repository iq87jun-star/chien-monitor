"""FXCM の 1 分足(週ごとの csv.gz、UTC、bid と ask)を読み、分ごとの中値(終値)の配列にする。
at(pair, t) = t より前の最後の 1 分足の終値の中値(最大 max_age 分さかのぼる)。"""
import os, gzip, csv, array, pickle, datetime as dt
UTC = dt.timezone.utc; T0 = dt.datetime(2012, 1, 1, tzinfo=UTC); NMIN = 15 * 366 * 1440
_c = {}
def load(D, pair):
    if pair in _c: return _c[pair]
    pk = os.path.join(D, "_x12_%s.pkl" % pair)
    if os.path.exists(pk): _c[pair] = pickle.load(open(pk, "rb")); return _c[pair]
    a = array.array("f", [0.0]) * NMIN
    for f in sorted(os.listdir(D)):
        if not f.startswith(pair + "_") or not f.endswith(".csv.gz"): continue
        try:
            for r in csv.reader(gzip.open(os.path.join(D, f), "rt")):
                if not r or not r[0][:1].isdigit(): continue
                s = r[0]; t = dt.datetime(int(s[6:10]), int(s[0:2]), int(s[3:5]), int(s[11:13]), int(s[14:16]), tzinfo=UTC)
                i = int((t - T0).total_seconds() // 60)
                if 0 <= i < NMIN: a[i] = (float(r[4]) + float(r[8])) / 2
        except Exception as e: print("読めない", f, e)
    pickle.dump(a, open(pk, "wb")); _c[pair] = a; return a
def at(a, t, max_age=30):
    i = int((t.astimezone(UTC) - T0).total_seconds() // 60) - 1
    for k in range(max_age):
        if 0 <= i - k < NMIN and a[i - k] > 0: return a[i - k]
    return None

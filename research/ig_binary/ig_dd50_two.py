"""2 つに絞ってロット数の比を変えた場合(最大の落ち込みを 50 万円にそろえる、1 分足)。
使い方: python3 -I ig_dd50_two.py <FXCM の 1 分足のフォルダ>"""
import sys, os, collections, datetime as dt, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ig_dd50 as B
CUT = dt.date(2021, 7, 1); NM = {"U7": "USDJPY LOW", "G7": "GBPJPY LOW", "P7": "GBPUSD HIGH", "U5": "05:00 USDJPY HIGH"}
def stat(R, w, lo=None, hi=None):
    tot = collections.defaultdict(float)
    for l, x in w.items():
        for key, p in R[l].items():
            if (lo is None or key[0] >= lo) and (hi is None or key[0] < hi): tot[key] += p * x
    ks = sorted(tot); eq = pk = dd = 0.0; mon = collections.defaultdict(float)
    for key in ks:
        eq += tot[key]; pk = max(pk, eq); dd = max(dd, pk - eq); mon[(key[0].year, key[0].month)] += tot[key]
    return eq / ((ks[-1][0] - ks[0][0]).days / 30.44), dd, mon
for Hh in (6.7, 10.0):
    for k in (0, 2):
        R = B.run(k, Hh); print("\n値段の差の片側 %.1f pt、%s" % (Hh, "開始ちょうど" if k == 0 else "2 分後に入る"))
        print(" (a) 2 つの組み合わせ(同じロット数)")
        for a, b in itertools.combinations(("U7", "G7", "P7", "U5"), 2):
            m, dd, mon = stat(R, {a: 1, b: 1}); s = 500 / dd
            print("   %s + %s: 各 %.2f ロット 月 %+.1f 万円(赤字の月 %d/%d)" % (NM[a], NM[b], s, m * s / 10, sum(v < 0 for v in mon.values()), len(mon)))
        print(" (b) GBPJPY と GBPUSD の比を変える(全期間で 50 万円に合わせる / 前半で合わせたロット数を後半に当てる)")
        for wg in (1.0, 0.75, 0.6, 0.5, 0.4, 0.25, 0.0):
            w = {"G7": wg, "P7": 1 - wg}; m, dd, mon = stat(R, w); s = 500 / dd
            m1_, d1, _ = stat(R, w, hi=CUT); s1 = 500 / d1; m2, d2, _ = stat(R, w, lo=CUT)
            print("   GBPJPY %.2f / GBPUSD %.2f ロット: 月 %+.1f 万円(赤字の月 %d/%d、最悪 %.1f 万円)| 前半で合わせると %.2f / %.2f → 後半 月 %+.1f 万円・落ち込み %.0f 万円"
                  % (wg * s, (1 - wg) * s, m * s / 10, sum(v < 0 for v in mon.values()), len(mon), min(mon.values()) * s / 10, wg * s1, (1 - wg) * s1, m2 * s1 / 10, d2 * s1 / 10))

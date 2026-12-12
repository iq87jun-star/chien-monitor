"""落ち込み 50 万円の下で月の利益が一番大きいロット数の比を、4 候補の全部の組み合わせから探す(1 分足)。
比は 0〜1 を 0.1 刻み。結果を見て選ぶ形なので、前半で選んだ比を後半に当てた数字も出す。
使い方: python3 -I ig_dd50_best.py <FXCM の 1 分足のフォルダ>"""
import sys, os, collections, datetime as dt, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ig_dd50 as B
CUT = dt.date(2021, 7, 1); LAB = ("U7", "G7", "P7", "U5"); NM = {"U7": "USDJPY LOW", "G7": "GBPJPY LOW", "P7": "GBPUSD HIGH", "U5": "05:00 USDJPY HIGH"}
def series(R, w, lo=None, hi=None):
    tot = collections.defaultdict(float)
    for l, x in zip(LAB, w):
        if x:
            for key, p in R[l].items():
                if (lo is None or key[0] >= lo) and (hi is None or key[0] < hi): tot[key] += p * x
    return tot
def stat(tot):
    ks = sorted(tot); eq = pk = dd = 0.0
    for key in ks: eq += tot[key]; pk = max(pk, eq); dd = max(dd, pk - eq)
    return eq / ((ks[-1][0] - ks[0][0]).days / 30.44), dd
G = [w for w in itertools.product(range(11), repeat=4) if sum(w) == 10]
def best(R, lo=None, hi=None):
    out = []
    for w in G:
        m, dd = stat(series(R, w, lo, hi)); out.append((m * 500 / dd / 10, w, 500 / dd))
    return sorted(out, reverse=True)
def detail(R, w, s, title):
    tot = series(R, w); m, dd = stat(tot); mon = collections.defaultdict(float); yr = collections.defaultdict(float)
    for key, p in tot.items(): mon[(key[0].year, key[0].month)] += p * s / 10; yr[key[0].year] += p * s / 10
    n = sum(len(R[l]) for l, x in zip(LAB, w) if x); win = sum(sum(p > 0 for p in R[l].values()) for l, x in zip(LAB, w) if x)
    print("  %s: %s" % (title, "・".join("%s %.2f ロット" % (NM[l], x * s) for l, x in zip(LAB, w) if x)))
    print("    月 %+.1f 万円(年 %+.0f 万円)、落ち込み %.0f 万円、取引 %d 回(月 %.1f 回)、勝率 %.1f%%、赤字の月 %d/%d、最悪の月 %.1f 万円、最良の月 %+.1f 万円"
          % (m * s / 10, m * s * 1.2, dd * s / 10, n, n / len(mon), 100 * win / n, sum(v < 0 for v in mon.values()), len(mon), min(mon.values()), max(mon.values())))
    print("    年ごと(万円): " + " ".join("%d:%+.0f" % (y, yr[y]) for y in sorted(yr)))
if __name__ == "__main__":
  for Hh in (6.7, 10.0):
      for k in (0, 2):
          R = B.run(k, Hh); print("\n■ 値段の差の片側 %.1f pt、%s" % (Hh, "開始ちょうど" if k == 0 else "2 分後に入る"))
          b = best(R); detail(R, b[0][1], b[0][2], "全期間で一番")
          f = best(R, hi=CUT)[0]; m2, d2 = stat(series(R, f[1], lo=CUT))
          print("  前半 5 年で一番の比: %s → 後半に当てると 月 %+.1f 万円・落ち込み %.0f 万円" % ("・".join("%s %.2f" % (NM[l], x * f[2]) for l, x in zip(LAB, f[1]) if x), m2 * f[2] / 10, d2 * f[2] / 10))
          e = (0, 5, 5, 0); m, dd = stat(series(R, e)); detail(R, e, 500 / dd, "比較: GBPJPY と GBPUSD を同じ")

"""Q128: 採用中の脚を 15 年(2012-01〜2026-08)で合否判定する。q125_legs_15y.py の集計を再利用。
基準(これまでと同じ): 勝率が合格線(損益分岐 + 3 ポイント: 23H 54.28 / 1H 55.63 / 15M 57.05)を 15 年と 3 つの期間(2012〜16 / 2016〜21 / 2021〜26)のすべてで超え、日単位 z 3.0 以上。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,io,contextlib
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q125_legs_15y.py"),encoding="utf-8").read(); exec(src[:src.index('print("脚 | 損益分岐')])
def wz(rows,BE):
    if not rows: return None,0,0
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; sd=statistics.pstdev(dm) or 1; return 100*sum(w for _,w in rows)/len(rows),(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm))),len(rows)
print("脚 | 合格線 | 15 年(本数、z)| 2012〜16 | 2016〜21 | 2021〜26 | 判定")
for k in sorted(R):
    BE=BEs.get(k[:2],1/1.95); line=100*BE+3; r=R[k]; t=wz(r,BE); ps=[wz([x for x in r if a<=x[0]<b],BE)[0] for a,b in (("0","2016-12"),("2016-12","2021-12"),("2021-12","9"))]
    ok=all(p is not None and p>=line for p in ps+[t[0]]) and t[1]>=3; near=all(p is not None and p>=100*BE for p in ps) and t[1]>=3
    print("%s | %.2f | %.1f%%(%d、z %.2f)| %s | %s"%(k[3:],line,t[0],t[2],t[1]," | ".join("%.1f"%p for p in ps),"合格" if ok else "損益分岐は全期間で上(合格線は未達)" if near else "不合格"))

"""Q145: お試し口座で追跡中の候補を 2012-01〜2016-11 で答え合わせ。q125_legs_15y.py の前半(読み込みと関数)を再利用。
 (a) 水曜 07:00 JST HIGH × 06:00 → 07:00 に下げた(円クロス 6 通貨。建て = 火曜 22:00 UTC、基準 = 火曜 20:59 UTC、判定 = 水曜 20:59 UTC)
 (b) EURJPY 02:00 HIGH × 直前 4 時間に下げた(火〜金)、(c) USDCHF 05:00 HIGH × 直前 4 時間に下げた(火〜金)、(d) 仲値の AUDJPY LOW(条件 1 つ以上)
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q125_legs_15y.py"),encoding="utf-8").read(); exec(src[:src.index("R=collections.defaultdict(list)")])
R=collections.defaultdict(list); T=lambda d,h,m=0: dt.datetime(d.year,d.month,d.day,h,m); d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    wd=d.weekday(); ds=str(d)
    if wd<5:
        if wd==2:
            tue=d-dt.timedelta(days=1)
            for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY","CHFJPY","CADJPY"):
                q,b,c=last(p,tue),at(p,T(tue,22),6),last(p,d)
                if q and b and c and b<q: R["(a) 水曜 07:00 × 朝の下げ(6 通貨)"].append((ds,hi(p,b,c)))
                if q and b and c and b>=q: R["    (参考)水曜 07:00 × 下げていない"].append((ds,hi(p,b,c)))
        if wd<4:
            for nm,p,h_ in (("(b) EURJPY 02:00 × 下げた日","EURJPY",17),("(c) USDCHF 05:00 × 下げた日","USDCHF",20)):
                b,q,c=at(p,T(d,h_)),at(p,T(d,h_-4)),last(p,d)
                if b and q and c and b<q: R[nm].append((ds,hi(p,b,c)))
        if L.is_gotobi(d):
            s=spx_up(d); b,c,q=at("AUDJPY",T(d,0,55)),at("AUDJPY",T(d,1,5)),at("AUDJPY",T(d,0,30))
            if b and c and q and s is not None and int(b>q)+int(s)>=1: R["(d) 仲値の AUDJPY(条件 1 つ以上)"].append((ds,lo("AUDJPY",b,c)))
    d+=dt.timedelta(days=1)
def st(rows,BE):
    if not rows: return "-"
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; sd=statistics.pstdev(dm) or 1
    return "%.1f%%(%d 本・%d 日、z %.2f)"%(100*sum(w for _,w in rows)/len(rows),len(rows),len(dm),(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm))))
print("候補 | 合格線 | 2012-01〜2016-11 | 2016-12〜2026-08 | 15 年")
for k in sorted(R):
    BE=1/1.85 if "仲値" in k else 1/1.95; a=[r for r in R[k] if r[0]<"2016-12"]; b=[r for r in R[k] if r[0]>="2016-12"]
    print("%s | %.2f | %s | %s | %s"%(k,100*BE+3,st(a,BE),st(b,BE),st(R[k],BE)))
    ys=collections.defaultdict(list)
    for d_,w in a: ys[d_[:4]].append(w)
    print("      年別: "+" ".join("%s %.0f%%(%d)"%(y,100*sum(v)/len(v),len(v)) for y,v in sorted(ys.items())))

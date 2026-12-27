"""Q213: USDCAD は受け渡しが T+1 なので 3 日分の付け替えは木曜。ロールの形を曜日ごとに数える。
使い方: python3 -I q213_usdcad_thursday_roll.py <q208 キャッシュ> <policy_rates.json> <policy_rates_chf_nzd_cad.json>
"""
import sys,json,math,datetime as dt
from zoneinfo import ZoneInfo
C=json.load(open(sys.argv[1]))["USDCAD"]; R=json.load(open(sys.argv[2])); R.update(json.load(open(sys.argv[3])))
R["USD"]=sorted([["2008-12-17",0.25]]+[x for x in R["USD"] if x[0]>"2008-12-17"])
def at(t):
    for i in range(3):
        v=C.get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def rate(c,d):
    v=None
    for ds,x in R[c]:
        if ds<d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc; T=[]; d=dt.date(2012,1,2)
while d<dt.date(2026,12,19):
    if d.weekday()<4:
        a,b=rate("USD",d),rate("CAD",d)
        if a is not None and b is not None and abs(a-b)>=0.5:
            put=a>b; t0=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)-dt.timedelta(minutes=70); e=at(t0); x=at(t0+dt.timedelta(minutes=240))
            if e and x and e[1]>e[0] and x[1]>x[0]:
                T.append((d,d.weekday(),(round(x[1],5)<round(e[0],5)) if put else (round(x[0],5)>round(e[1],5)),abs(round(a-b,3))))
    d+=dt.timedelta(days=1)
f=lambda v:"%.1f%%(n%d)"%(100*sum(v)/len(v),len(v)) if v else "—"
for lo,hi,nm in ((0.5,1.5,"0.5〜1.5 未満"),(1.5,99,"1.5 以上"),(0.5,99,"全部")):
    g=[t for t in T if lo<=t[3]<hi]; th=[t[2] for t in g if t[1]==3]; o=[t[2] for t in g if t[1]<3]
    q=sum(th)/len(th) if th else 0; z=(q-0.56)/math.sqrt(0.56*0.44/len(th)) if th else 0
    print("金利差 %s: "%nm+" / ".join("%s %s"%("月火水木"[w],f([t[2] for t in g if t[1]==w])) for w in range(4))+" / 木 − 月火水 %+.1fpt、木の z %+.1f"%(100*(q-sum(o)/max(len(o),1)),z))
g=[t for t in T if t[1]==3]; print("木曜の年ごと:"," ".join("%d:%s"%(y,f([t[2] for t in g if t[0].year==y])) for y in range(2012,2027) if [1 for t in g if t[0].year==y]))

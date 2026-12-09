import csv,gzip,datetime as dt,math,collections,calendar
from zoneinfo import ZoneInfo
NY=ZoneInfo("America/New_York");UTC=dt.timezone.utc;JST=ZoneInfo("Asia/Tokyo");BE=.53
def rd(f,col):
    m={}
    for r in csv.DictReader(gzip.open(f,"rt")):
        if float(r["volume"])>0: m[r["timestamp"][:13]]=float(r[col])
    return m
p="USDJPY"
bo=rd(f"duka/{p}_hour.csv.gz","open");ao=rd(f"duka/{p}_hour_ask.csv.gz","open");bc=rd(f"duka/{p}_hour.csv.gz","close");ac=rd(f"duka/{p}_hour_ask.csv.gz","close")
def mid(t,o=True):
    k=t.astimezone(UTC).strftime("%Y-%m-%d %H");B,A=(bo,ao) if o else (bc,ac)
    return (B[k]+A[k])/2 if k in B and k in A else None
def gotobi(d):
    last=calendar.monthrange(d.year,d.month)[1];s=set()
    for t in (5,10,15,20,25,last):
        x=dt.date(d.year,d.month,t)
        while x.weekday()>=5: x-=dt.timedelta(days=1)
        s.add(x)
    return d in s
rows=[]
d=dt.date(2016,1,4)
while d<dt.date(2026,8,28):
    if d.weekday()<4:
        s=dt.datetime(d.year,d.month,d.day,17,tzinfo=NY)
        q=mid(s-dt.timedelta(hours=4));a=mid(s);b=mid(s+dt.timedelta(hours=2))
        s5=s-dt.timedelta(hours=2);q5=mid(s5-dt.timedelta(hours=4));a5=mid(s5)
        jd=s.astimezone(JST).date()
        if q and a and b:
            rows.append(dict(d=str(jd),up=a>q,win=b<a,go=gotobi(jd),wd=jd.weekday(),mv=(a-q),r5=(a5 and q5 and a5<q5),w5=(a5 and a>a5),pip=(a-b)*100))
        d+=dt.timedelta(days=1)
    else: d+=dt.timedelta(days=1)
def st(v):
    if not v: return "-"
    r=sum(v)/len(v);return "%.1f%% n%d z%.1f"%(100*r,len(v),(r-BE)/math.sqrt(BE*(1-BE)/len(v)))
C=[x for x in rows if x["up"]]
print("C 上げ→LOW 全体",st([x["win"] for x in C]))
print("  ゴトー日",st([x["win"] for x in C if x["go"]]),"| ゴトー日以外",st([x["win"] for x in C if not x["go"]]))
print("  年別:"," ".join("%s %.0f(n%d)"%(y,100*sum(v)/len(v),len(v)) for y,v in sorted(collections.defaultdict(list,{}).items())) )
yr=collections.defaultdict(list)
for x in C:
    if not x["go"]: yr[x["d"][:4]].append(x["win"])
print("  ゴトー日以外 年別:"," ".join("%s %.0f(n%d)"%(y,100*sum(v)/len(v),len(v)) for y,v in sorted(yr.items())))
print("  直近 12 か月(2025-09〜)ゴトー以外",st([x["win"] for x in C if not x["go"] and x["d"]>="2025-09"]))
print("  曜日(JST 火〜金)",{["月","火","水","木","金"][w]:st([x["win"] for x in C if not x["go"] and x["wd"]==w]) for w in range(1,5)})
mv=sorted(x["mv"] for x in C);t1,t2=mv[len(mv)//3],mv[2*len(mv)//3]
print("  上げ幅の三分位(ゴトー以外):",[st([x["win"] for x in C if not x["go"] and lo<=x["mv"]<hi]) for lo,hi in ((0,t1),(t1,t2),(t2,99))])
print("  平均の値幅(勝ち負け込み、pip):%.1f"%(sum(x["pip"] for x in C if not x["go"])/len([x for x in C if not x["go"]])))
# 05:00 の回との関係
both=[x for x in C if x["r5"]]
print("05:00 の回(下げ→HIGH)を買った日にも 07:00 LOW の条件が出た日:",len(both),"/ 05:00 の条件の日",sum(1 for x in rows if x["r5"]))
print("  その日の 07:00 LOW",st([x["win"] for x in both]),"| 05:00 が勝った日(上げて終わった)の 07:00 LOW",st([x["win"] for x in both if x["w5"]]),"| 05:00 が負けた日",st([x["win"] for x in both if not x["w5"]]))

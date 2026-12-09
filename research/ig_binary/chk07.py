import csv,gzip,datetime as dt,math,collections,sys
from zoneinfo import ZoneInfo
NY=ZoneInfo("America/New_York");UTC=dt.timezone.utc;JST=ZoneInfo("Asia/Tokyo");H="2021-12";BE=.53
def rd(f,col):
    m={}
    for r in csv.DictReader(gzip.open(f,"rt")):
        if float(r["volume"])>0: m[r["timestamp"][:13]]=float(r[col])
    return m
def st(v):
    w=[x for _,x in v];a=[x for d,x in v if d<H];b=[x for d,x in v if d>=H];r=sum(w)/len(w)
    return "%.1f%% (%.1f/%.1f) z%.1f n%d"%(100*r,100*sum(a)/len(a),100*sum(b)/len(b),(r-BE)/math.sqrt(BE*(1-BE)/len(w)),len(w))
for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY"):
    bo=rd(f"duka/{p}_hour.csv.gz","open");ao=rd(f"duka/{p}_hour_ask.csv.gz","open")
    bc=rd(f"duka/{p}_hour.csv.gz","close");ac=rd(f"duka/{p}_hour_ask.csv.gz","close")
    def mid(t,o=True):
        k=t.astimezone(UTC).strftime("%Y-%m-%d %H")
        B,A=(bo,ao) if o else (bc,ac)
        return (B[k]+A[k])/2 if k in B and k in A else None
    def spr(t):
        k=t.astimezone(UTC).strftime("%Y-%m-%d %H");return (ao[k]-bo[k]) if k in ao and k in bo else None
    res=collections.defaultdict(list);sp=collections.defaultdict(list)
    d=dt.date(2016,1,4)
    while d<dt.date(2026,8,28):
        if d.weekday()<4:  # NY 月〜木 17:00 開始(JST 火〜金 07:00 冬)
            s=dt.datetime(d.year,d.month,d.day,17,tzinfo=NY);e=s+dt.timedelta(hours=2)
            q=mid(s-dt.timedelta(hours=4));a=mid(s);b=mid(e)
            a16c=mid(s-dt.timedelta(hours=1),o=False)  # 16 時台の終値 = 終値の直前
            a1=mid(s+dt.timedelta(hours=1));q1=mid(s-dt.timedelta(hours=3))
            for t in (s-dt.timedelta(hours=1),s,s+dt.timedelta(hours=1)):
                x=spr(t)
                if x is not None: sp[t.astimezone(NY).hour].append(x)
            ds=str(d)
            if a and b:
                res["A LOW 開始=17時の始値"].append((ds,b<a))
                if q and a>q: res["C 上げ→LOW 開始=17時の始値"].append((ds,b<a))
            if a16c and b:
                res["A LOW 開始=16時台の終値(ロールオーバー前)"].append((ds,b<a16c))
                if q and a16c>q: res["C 上げ→LOW 開始=16時台の終値"].append((ds,b<a16c))
            if a1 and b:
                res["A LOW 1時間後に建て(18時)"].append((ds,b<a1))
                if q1 and a1>q1: res["C 上げ→LOW 1時間後(条件も1時間ずらす)"].append((ds,b<a1))
        d+=dt.timedelta(days=1)
    print("==",p)
    for k,v in res.items(): print("  ",k,st(v))
    print("   平均スプレッド(始値時点): NY16時 %.4f / 17時 %.4f / 18時 %.4f"%tuple(sum(sp[h])/len(sp[h]) for h in (16,17,18)))

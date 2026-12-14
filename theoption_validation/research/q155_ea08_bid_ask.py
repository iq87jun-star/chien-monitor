"""Q155: EURAUD 08:00 LOW の勝率が、冬の 08:00(NY 18:00)の中値のゆがみによる見かけでないかを確かめる。FXCM 1 分足の買値・売値、同値は負け。
使い方: python3 -I q155_ea08_bid_ask.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,statistics
from zoneinfo import ZoneInfo
F1,F0,CACHE=sys.argv[1:4]; P=("EURUSD","AUDUSD")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    h,m=r[0][11:13],r[0][14:16]
                    if (h in ("19","23") and m in ("00","01","02","03","04")) or (h=="20" and m>="55"): X[p][r[0][:16]]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def q(p,t,n=3):
    for i in range(n):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def ea(t,side):   # side: mid / bid(EURAUD の買値 = EURUSD 買値 ÷ AUDUSD 売値)
    e,a=q("EURUSD",t),q("AUDUSD",t)
    if not e or not a: return None
    return ((e[0]+e[1])/2)/((a[0]+a[1])/2) if side=="mid" else e[0]/a[1]
def au(t,side):
    a=q("AUDUSD",t); return None if not a else ((a[0]+a[1])/2 if side=="mid" else a[0])
def last(d):
    for m in (59,58,57,56,55):
        t=dt.datetime(d.year,d.month,d.day,20,m); e,a=X["EURUSD"].get(t.strftime("%m/%d/%Y %H:%M")),X["AUDUSD"].get(t.strftime("%m/%d/%Y %H:%M"))
        if e and a: return ((e[0]+e[1])/2)/((a[0]+a[1])/2)
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc
def f(v):
    if not v: return "  -  "
    n=len(v); w=sum(v)/n; return "%.1f%%(n%d,z%+.1f)"%(100*w,n,(w-0.5)/math.sqrt(0.25/n))
for lab,cs,es,eoff in (("(a) 中値(条件も建ても)","mid","mid",0),("(b) 買値側(条件も建ても)","bid","bid",0),("(b2) 条件は中値・建ては買値側","mid","bid",0),("(c) 条件は中値・建ては 08:02 の中値","mid","mid",2),("(c2) 条件も建ても 08:02 の中値","mid2","mid",2)):
    R={"冬":[],"夏":[]}; sp=[]
    d=dt.date(2012,1,2)
    while d<=dt.date(2026,8,28):
        # d = 建ての日(JST)。建ては前日 23:00 UTC。火〜木(JST)= UTC の月〜水
        u=d-dt.timedelta(days=1)
        if d.weekday() in (1,2,3):
            t0=dt.datetime(u.year,u.month,u.day,19,0); t1=dt.datetime(u.year,u.month,u.day,23,0)
            winter=dt.datetime(u.year,u.month,u.day,17,0,tzinfo=NY).astimezone(U).hour==22
            c_side="mid" if cs.startswith("mid") else "bid"; tc=t1+dt.timedelta(minutes=2 if cs=="mid2" else 0)
            e0,e1,a0,a1=ea(t0,"mid"),ea(tc,c_side),au(t0,"mid"),au(tc,"mid" if c_side=="mid" else "bid")
            ent=ea(t1+dt.timedelta(minutes=eoff),es); x=last(d)
            if None not in (e0,e1,a0,a1,ent,x) and e1>e0 and a1<a0: R["冬" if winter else "夏"].append(round(x,5)<round(ent,5))
        d+=dt.timedelta(days=1)
    print(lab,"| 全体",f(R["冬"]+R["夏"]),"| 冬",f(R["冬"]),"| 夏",f(R["夏"]))
w=[];s=[]
for k,v in X["AUDUSD"].items():
    if k[11:]=="23:00":
        d=dt.datetime.strptime(k[:10],"%m/%d/%Y"); (w if dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).hour==22 else s).append((v[1]-v[0])*1e4)
print("AUDUSD の 23:00 UTC の幅(pip)中央値: 冬 %.1f / 夏 %.1f"%(statistics.median(w),statistics.median(s)))

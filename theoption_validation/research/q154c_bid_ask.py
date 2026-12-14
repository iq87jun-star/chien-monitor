"""Q154c: Q154b の 08:00 の数字を買値・売値に分けて確かめる(幅が閉じる動きを中値の値下がりと見誤っていないか)。引数は q154b と同じ。"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections,statistics
from zoneinfo import ZoneInfo
F1,F0,RD,CACHE=sys.argv[1:5]; sys.path.insert(0,RD); import rates_tbl as R, rates_old as RO
P=("USDJPY","GBPJPY","EURJPY")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:13] in ("21","22","23") and r[0][14:16] in ("00","01","02","05","10","15","16","17","30","45","59"): X[p][r[0][:16]]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(p,t,side):
    for i in range(3):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v[side] if side<2 else (v[0]+v[1])/2
def rate(c,d):
    tb=sorted(list(getattr(RO,"RATES_OLD",{}).get(c,[]))+list(R.RATES[c])); v=None
    for ds,x in tb:
        if ds<=d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc
def f(v):
    if not v: return "  -  "
    n=len(v); q=sum(v)/n; return "%.1f%%(n%d)"%(100*q,n)
for p in P:
    for lab,offs in (("日替わり+60分→+75分",(60,75)),("+62→+77",(62,77)),("+65→+80",(65,80)),("+60→+70",(60,70)),("+45→+60",(45,60)),("+30→+45",(30,45))):
        o=[]
        for side,sn in ((2,"中値"),(0,"買値(bid)"),(1,"売値(ask)")):
            for season in ("冬","夏"):
                g=[];sp=[];mv=[]
                d=dt.date(2012,1,2)
                while d<=dt.date(2026,8,28):
                    if d.weekday()==2:
                        roll=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)
                        if (roll.hour==22)==(season=="冬"):
                            a,b=rate(p[:3],d),rate("JPY",d)
                            if a is not None and b is not None and a-b>=2.0:
                                e=at(p,roll+dt.timedelta(minutes=offs[0]),side); x=at(p,roll+dt.timedelta(minutes=offs[1]),side)
                                if e and x:
                                    g.append(round(x,3)<round(e,3)); mv.append((x-e)*100)
                                    v=X[p].get((roll+dt.timedelta(minutes=offs[0])).strftime("%m/%d/%Y %H:%M"))
                                    if v: sp.append((v[1]-v[0])*100)
                    d+=dt.timedelta(days=1)
                o.append("%s%s %s 動き中央値%+.1fpip 開始時の幅%.1fpip"%(season,sn,f(g),statistics.median(mv) if mv else 0,statistics.median(sp) if sp else 0))
        print(p,lab); [print("    ",x) for x in o]

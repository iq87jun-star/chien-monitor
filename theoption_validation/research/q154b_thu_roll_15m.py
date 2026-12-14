"""Q154b: 木曜ロールを theoption の 15 分の形(08:00 JST から。分岐 54.05%)で見る。FXCM 1 分足の中値、同値は負け。
使い方: python3 -I q154b_thu_roll_15m.py <FXCM(2016〜)> <FXCM(2012〜2016)> <rates_tbl.py・rates_old.py のある場所> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
from zoneinfo import ZoneInfo
F1,F0,RD,CACHE=sys.argv[1:5]; sys.path.insert(0,RD); import rates_tbl as R, rates_old as RO
P=("USDJPY","EURJPY","GBPJPY","AUDUSD")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:13] in ("23","00"): X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def raw(p,k):
    if p=="AUDJPY":
        x,y=X["AUDUSD"].get(k),X["USDJPY"].get(k); return x*y if x and y else None
    return X[p].get(k)
def at(p,t):
    for i in range(3):
        v=raw(p,(t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def rate(c,d):
    tb=sorted(list(getattr(RO,"RATES_OLD",{}).get(c,[]))+list(R.RATES[c])); v=None
    for ds,x in tb:
        if ds<=d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc
def f(v):
    if not v: return "   -   "
    n=len(v); q=sum(v)/n; return "%.1f%%(n%d,z%+.1f)"%(100*q,n,(q-0.5)/math.sqrt(0.25/n))
for season in ("冬(日替わりの 1 時間後)","夏(日替わりの 2 時間後)","通年"):
    print("==",season,"木曜 JST の開始 → 15 分後 LOW。分岐 54.05%")
    for p in ("USDJPY","GBPJPY","AUDJPY","EURJPY"):
        out=[]
        for off,lab in ((0,"08:00"),(15,"08:15"),(30,"08:30"),(45,"08:45")):
            g=[];ng=[];ot=[];yr=collections.defaultdict(list)
            d=dt.date(2012,1,2)
            while d<=dt.date(2026,8,28):
                if d.weekday()<4:
                    winter=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).hour==22
                    if season[0]=="通" or (season[0]=="冬")==winter:
                        t=dt.datetime(d.year,d.month,d.day,23,0)+dt.timedelta(minutes=off); e=at(p,t); x=at(p,t+dt.timedelta(minutes=15))
                        if e and x:
                            a,b=rate(p[:3],d),rate("JPY",d); w=round(x,3)<round(e,3)
                            if d.weekday()==2:
                                if a is not None and b is not None and a-b>=2.0: g.append(w); yr[d.year].append(w)
                                else: ng.append(w)
                            else: ot.append(w)
                d+=dt.timedelta(days=1)
            out.append("  %s %s: 金利差あり %s | なし %s | 他の曜日 %s"%(p,lab,f(g),f(ng),f(ot))+("" if off else "\n       年別: "+" ".join("%d:%.0f(%d)"%(y,100*sum(v)/len(v),len(v)) for y,v in sorted(yr.items()))))
        print("\n".join(out))

"""Q156: 木曜ロール(金利差 2pp 以上の水曜、NY 17:00 の日替わり)の 5 分後 → 65 分後に USDJPY が下がるか。買値で数える。Deriv の 1 時間(分岐 55.0%)向け。
使い方: python3 -I q156_roll_deriv_1h.py <q154c のキャッシュ json(買値・売値)> <rates_tbl.py・rates_old.py のある場所>
"""
import json,sys,math,datetime as dt,collections
from zoneinfo import ZoneInfo
sys.path.insert(0,sys.argv[2]); import rates_tbl as R, rates_old as RO
X=json.load(open(sys.argv[1]))
def at(p,t,side):
    for i in range(3):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v[side] if side<2 else (v[0]+v[1])/2
def rate(c,d):
    tb=sorted(list(RO.RATES_OLD.get(c,[]))+list(R.RATES[c])); v=None
    for ds,x in tb:
        if ds<=d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc
def f(v): n=len(v); q=sum(v)/n if n else float("nan"); return "%.1f%%(n%d,z%+.1f)"%(100*q,n,(q-0.5)/math.sqrt(0.25/n)) if n else "-"
for p in ("USDJPY",):
    for a_,b_ in ((5,65),(5,60),(10,60),(2,60)):
        for side,sn in ((0,"買値"),(2,"中値")):
            g=[];
            d=dt.date(2012,1,2)
            while d<=dt.date(2026,8,28):
                if d.weekday()==2:
                    roll=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)
                    a,b=rate(p[:3],d),rate("JPY",d)
                    if a is not None and b is not None and a-b>=2.0:
                        e=at(p,roll+dt.timedelta(minutes=a_),side); x=at(p,roll+dt.timedelta(minutes=b_),side)
                        if e and x: g.append((d,round(x,3)<round(e,3)))
                d+=dt.timedelta(days=1)
            w=[x for _,x in g]; h=len(g)//2; yr=collections.defaultdict(list)
            for dd,x in g: yr[dd.year].append(x)
            last=[x for dd,x in g if dd>=dt.date(2025,8,29)]
            print(p,"+%d→+%d"%(a_,b_),sn,"全体",f(w),"| 前半",f(w[:h]),"後半",f(w[h:]),"| 直近12か月",f(last),"| 年",{y:"%d(%d)"%(round(100*sum(v)/len(v)),len(v)) for y,v in sorted(yr.items())},"| 55%%超の年 %d/%d"%(sum(1 for v in yr.values() if sum(v)/len(v)>0.55),len(yr)))

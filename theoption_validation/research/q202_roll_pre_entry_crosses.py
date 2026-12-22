"""Q202: Q201(日替わりの 70 分前に下を建ててまたぐ形)を GBPJPY・AUDJPY・EURJPY に広げる。USDJPY も同じ表で出す。
使い方: python3 -I q202_roll_pre_entry_crosses.py <FXCM(2016〜)> <FXCM(2012〜2016)> <policy_rates.json> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
from zoneinfo import ZoneInfo
F1,F0,RT,CACHE=sys.argv[1:5]; RATES=json.load(open(RT)); P=("USDJPY","GBPJPY","AUDJPY","EURJPY")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:13] in ("19","20","21","22","23","00") and r[0][14:16] in ("50","51","52","05","06","07"): X[p][r[0][:16]]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(p,t,side):
    for i in range(3):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v[side]
def rate(c,d):
    v=None
    for ds,x in sorted(RATES[c]):
        if ds<=d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc
def run(p,wd,ex):
    g=[]; d=dt.date(2012,1,2)
    while d<=dt.date(2026,12,18):
        if d.weekday()==wd:
            a,b=rate(p[:3],d),rate("JPY",d)
            if a is not None and b is not None and a-b>=2.0:
                t0=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)-dt.timedelta(minutes=70); e=at(p,t0,0); x=at(p,t0+dt.timedelta(minutes=ex),1)
                if e and x: g.append((d,round(x,3)<round(e,3),a-b,(x-e)*100))
        d+=dt.timedelta(days=1)
    return g
f=lambda v:"%.1f%%(n%d)"%(100*sum(v)/len(v),len(v)) if v else "—"
for p in P:
    for nm,ex,be in (("(a) 65 分後",135,0.589),("(b) 4 時間後",240,0.550)):
        g=run(p,2,ex); w=[x for _,x,_,_ in g]
        if not w: print(p,nm,"該当なし"); continue
        q=sum(w)/len(w); z=(q-be)/math.sqrt(be*(1-be)/len(w)); oth=[x for wd in (0,1,3) for _,x,_,_ in run(p,wd,ex)]
        era=[[x for d,x,_,_ in g if d.year<=2019],[x for d,x,_,_ in g if d.year==2022],[x for d,x,_,_ in g if d.year>=2023]]; last=[x for d,x,_,_ in g if d>=dt.date(2025,12,19)]
        band=[[x for _,x,s,_ in g if s<2.5],[x for _,x,s,_ in g if 2.5<=s<3.5],[x for _,x,s,_ in g if s>=3.5]]
        ok=z>=2.5 and len(w)>=100 and all(sum(e)/len(e)>be for e in era if len(e)>=30) and last and sum(last)/len(last)>be and q-sum(oth)/len(oth)>=0.10
        print("%s %s(分岐 %.1f%%): 全体 %s z%+.1f | 〜2019 %s / 2022 %s / 2023〜 %s | 直近 12 か月 %s | 金利差 2.0〜2.5 %s / 2.5〜3.5 %s / 3.5〜 %s | 月火木 %s | 平均 %+.1f pip %s"%(p,nm,100*be,f(w),z,f(era[0]),f(era[1]),f(era[2]),f(last),f(band[0]),f(band[1]),f(band[2]),f(oth),sum(x[3] for x in g)/len(g),"← 合格" if ok else ""))

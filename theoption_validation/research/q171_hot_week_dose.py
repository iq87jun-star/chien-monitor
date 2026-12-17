"""Q171: 前の金曜の VIX 終値の段ごとに、月曜 20:00 UTC の円の組み合わせの HIGH(1 時間 / 4 時間)を数える。週単位(4 通貨の勝ちの平均)。
使い方: python3 -I q171_hot_week_dose.py <q163 のキャッシュ> <VIXCLS の csv>
"""
import sys,json,csv,math,datetime as dt,statistics
X=json.load(open(sys.argv[1])); VIX={}
for r in csv.reader(open(sys.argv[2])):
    try: VIX[r[0]]=float(r[1])
    except Exception: pass
def at(p,t):
    for i in (0,1,2):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
def back(p,t):
    for i in (0,-1,-2):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
mid=lambda v:(v[0]+v[1])/2
MED={p:statistics.median([v[1]-v[0] for k,v in X[p].items() if k[-2:]=="00"]) for p in X}
def px(sym,t,exit21=False):
    g=(lambda p: back(p,t)) if exit21 else (lambda p: at(p,t))
    if sym=="AUDJPY":
        a,u=g("AUDUSD"),g("USDJPY")
        if not a or not u or (not exit21 and (a[1]-a[0]>3*MED["AUDUSD"] or u[1]-u[0]>3*MED["USDJPY"])): return None
        return mid(a)*mid(u)
    v=g(sym)
    if not v or (not exit21 and v[1]-v[0]>3*MED[sym]): return None
    return mid(v)
def band(v): return 0 if v<15 else 1 if v<20 else 2 if v<=25 else 3
NAMES=["15 未満","15〜20","20〜25","25 超"]; SY=("USDJPY","EURJPY","GBPJPY","AUDJPY")
W={1:[],4:[]}   # (date, band, {sym:win})
d=dt.date(2012,1,2)
while d<dt.date(2026,12,5):
    if d.weekday()==0:
        v=None
        for k in (3,4,5,6):
            v=VIX.get((d-dt.timedelta(days=k)).isoformat())
            if v is not None: break
        if v is not None:
            t=dt.datetime(d.year,d.month,d.day,20)
            for hz,te,e21 in ((1,dt.datetime(d.year,d.month,d.day,21),True),(4,t+dt.timedelta(hours=4),False)):
                r={}
                for s in SY:
                    a,b=px(s,t),px(s,te,e21)
                    if a and b: r[s]=round(b,3)>round(a,3)
                if r: W[hz].append((d,band(v),r))
    d+=dt.timedelta(days=1)
def wk(rows): return [sum(r.values())/len(r) for _,_,r in rows]
def zs(v): n=len(v); s=statistics.pstdev(v) if n>1 else 0; return (sum(v)/n-0.5)/(s/math.sqrt(n)) if n and s else 0
D1=dt.date(2020,1,1)
for hz in (1,4):
    print("== 形 %s(月曜 20:00 UTC → %s)"%("1: 1 時間","21:00") if hz==1 else "== 形 2: 4 時間(月曜 20:00 UTC → 火曜 00:00)")
    for b in range(4):
        rows=[x for x in W[hz] if x[1]==b]; v=wk(rows)
        print("  VIX",NAMES[b],"週 %d"%len(v),"週単位 %.1f%%(z%+.1f)"%(100*sum(v)/len(v),zs(v)),"| 通貨別"," ".join("%s %.0f%%"%(s,100*sum(r[s] for _,_,r in rows if s in r)/max(1,sum(1 for _,_,r in rows if s in r))) for s in SY))
    hot=[x for x in W[hz] if x[1]>=2]; cold=[x for x in W[hz] if x[1]<2]
    for nm,sel in (("全期間",lambda x:True),("2012〜2019",lambda x:x[0]<D1),("2020〜2026",lambda x:x[0]>=D1)):
        h=wk([x for x in hot if sel(x)]); c=wk([x for x in cold if sel(x)])
        print("  VIX 20 超",nm,"週 %d 週単位 %.1f%%(z%+.1f)"%(len(h),100*sum(h)/len(h),zs(h)),"/ 20 未満 週 %d %.1f%%"%(len(c),100*sum(c)/len(c)))
    yr={}
    for dd,b,r in hot: yr.setdefault(dd.year,[]).append(sum(r.values())/len(r))
    print("  VIX 20 超の年別(週数)"," ".join("%s:%d(%d)"%(str(y)[2:],round(100*sum(v)/len(v)),len(v)) for y,v in sorted(yr.items())))

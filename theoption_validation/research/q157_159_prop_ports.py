"""Q157〜Q159: プロップ側で値幅・費用のために却下された形を、満期の方向だけで決まる形に移して数える。FXCM 1 分足(UTC)の買値・売値、同値は負け。
Q157 月曜 07:00 UTC → 21:00 UTC HIGH(USDJPY・EURJPY・GBPJPY)/ Q158 木曜 16:00 UTC → 21:00・20:00 UTC USDCHF LOW / Q159 前の金曜 VIX>25 の週の月曜 20:00 → 火曜 00:00 UTC HIGH
使い方: python3 -I q157_159_prop_ports.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ json> <VIX の csv(FRED VIXCLS)>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F1,F0,CACHE,VIXF=sys.argv[1:5]; P=("USDJPY","EURJPY","GBPJPY","USDCHF"); HRS={"00","07","11","16","20","21"}
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    h,m=r[0][11:13],r[0][14:16]
                    if (h in HRS and m<="04") or (h in ("19","20") and m>="55"): X[p][r[0][:16]]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def q(p,t,back=False):
    """t の分の始値(買値, 売値)。無ければ後ろへ 3 分(back なら前へ 5 分 = 満期の直前の値)。"""
    for i in range(6 if back else 4):
        v=X[p].get((t+dt.timedelta(minutes=(-i if back else i))).strftime("%m/%d/%Y %H:%M"))
        if v: return v
VIX={}
for r in csv.reader(open(VIXF)):
    try: VIX[r[0]]=float(r[1])
    except Exception: pass
def f(v): n=len(v); s=sum(v); return "%.1f%%(n%d,z%+.1f)"%(100*s/n,n,(s/n-0.5)/math.sqrt(0.25/n)) if n else "-"
def us_summer(d):
    def ns(y,m,n): a=dt.date(y,m,1); return a+dt.timedelta(days=(6-a.weekday())%7+7*(n-1))
    return ns(d.year,3,2)<=d<ns(d.year,11,1)
def run(name,p,wd,h0,h1,up,cond=None,days=0):
    out={}
    for side,sn in ((0,"買値"),(1,"売値"),(2,"中値")):
        g=[]; d=dt.date(2012,1,2)
        while d<=dt.date(2026,12,4):
            if d.weekday()==wd and (cond is None or cond(p,d)):
                t0=dt.datetime(d.year,d.month,d.day,h0); t1=dt.datetime(d.year,d.month,d.day,h1)+dt.timedelta(days=days)
                a=q(p,t0); b=q(p,t1,back=(h1==21))
                if a and b:
                    e=(a[0]+a[1])/2 if side==2 else a[side]; x=(b[0]+b[1])/2 if side==2 else b[side]; dg=3 if "JPY" in p else 5
                    g.append((d,(round(x,dg)>round(e,dg)) if up else (round(x,dg)<round(e,dg))))
            d+=dt.timedelta(days=1)
        w=[x for _,x in g]; h=len(w)//2; yr=collections.defaultdict(list)
        for dd,x in g: yr[dd.year].append(x)
        out[sn]=(f(w),"前半 "+f(w[:h]),"後半 "+f(w[h:]),"直近3年 "+f([x for dd,x in g if dd>=dt.date(2023,12,5)]),"夏 "+f([x for dd,x in g if us_summer(dd)]),"冬 "+f([x for dd,x in g if not us_summer(dd)]),
                 "年 "+" ".join("%s:%d"%(str(y)[2:],round(100*sum(v)/len(v))) for y,v in sorted(yr.items())))
    for sn,v in out.items(): print(name,p,sn," | ".join(v))
def tokyo_down(p,d):
    a=q(p,dt.datetime(d.year,d.month,d.day,0)); b=q(p,dt.datetime(d.year,d.month,d.day,7)); return bool(a and b and b[0]<a[0])
def hot(p,d):
    for k in (3,4,5,6):   # 前の金曜(祝日なら更に前)
        v=VIX.get((d-dt.timedelta(days=k)).isoformat())
        if v is not None: return v>25
    return False
print("== Q157 主: 月曜 07:00→21:00 UTC HIGH(theoption 23H、分岐 51.28%)")
for p in ("USDJPY","EURJPY","GBPJPY"): run("Q157",p,0,7,21,True)
print("== Q157 副: 東京の時間に下げた週だけ / Deriv 4 時間(07→11)")
for p in ("USDJPY","EURJPY","GBPJPY"): run("Q157 東京下げ",p,0,7,21,True,tokyo_down); run("Q157 4h",p,0,7,11,True)
print("== Q158: 木曜 16:00 UTC USDCHF LOW(主 21:00 判定 / 副 20:00 判定)。LOW は売値どうしが控えめな数え方")
run("Q158 主",'USDCHF',3,16,21,False); run("Q158 4h",'USDCHF',3,16,20,False)
print("== Q159: 前の金曜 VIX>25 の週、月曜 20:00 → 火曜 00:00 UTC HIGH(Deriv 4 時間、分岐 55%)")
for p in ("GBPJPY","USDJPY"): run("Q159",p,0,20,0,True,hot,days=1); run("Q159 静かな週",p,0,20,0,True,lambda p,d: not hot(p,d),days=1)

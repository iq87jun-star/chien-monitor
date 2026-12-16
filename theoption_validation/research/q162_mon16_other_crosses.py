"""Q162: 月曜 16:00 JST HIGH → 火曜 06:00 判定(Q157)を、合成した AUDJPY・CHFJPY・CADJPY で。副: EURJPY の建てる時刻の並び。買値、同値は負け、日本の祝日の月曜は除く。
使い方: python3 -I q162_mon16_other_crosses.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ json> <to_live.py のある場所>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F1,F0,CACHE,TL=sys.argv[1:5]; sys.path.insert(0,TL); import to_live as L
P=("USDJPY","EURJPY","AUDUSD","USDCHF","USDCAD","GBPJPY"); HRS={"%02d"%h for h in range(3,12)}|{"21"}
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    h,m=r[0][11:13],r[0][14:16]
                    if (h in HRS and m<="03") or (h=="20" and m>="55"): X[p][r[0][:16]]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def q(p,t,back=False):
    for i in range(6 if back else 4):
        v=X[p].get((t+dt.timedelta(minutes=(-i if back else i))).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def bid(sym,t,back=False):
    u=q("USDJPY",t,back)
    if sym in ("USDJPY","EURJPY","GBPJPY"): v=q(sym,t,back); return v and v[0]
    if not u: return None
    if sym=="AUDJPY": a=q("AUDUSD",t,back); return a and a[0]*u[0]
    if sym=="CHFJPY": a=q("USDCHF",t,back); return a and u[0]/a[1]
    if sym=="CADJPY": a=q("USDCAD",t,back); return a and u[0]/a[1]
def f(v): n=len(v); s=sum(v); return "%.1f%%(n%d,z%+.1f)"%(100*s/n,n,(s/n-0.5)/math.sqrt(0.25/n)) if n else "-"
def run(sym,h0,wd=0,hol=True):
    g=[]; d=dt.date(2012,1,2)
    while d<=dt.date(2026,12,4):
        if d.weekday()==wd and not (hol and L.is_jp_holiday(d)):
            a=bid(sym,dt.datetime(d.year,d.month,d.day,h0)); b=bid(sym,dt.datetime(d.year,d.month,d.day,21),True)
            if a and b: g.append((d,round(b,3)>round(a,3)))
        d+=dt.timedelta(days=1)
    return g
def show(name,g):
    w=[x for _,x in g]; h=len(w)//2; yr=collections.defaultdict(list)
    for d,x in g: yr[d.year].append(x)
    print(name,f(w),"| 前半",f(w[:h]),"後半",f(w[h:]),"| 直近3年",f([x for d,x in g if d>=dt.date(2023,12,5)]),"| 55%%以上の年 %d/%d"%(sum(1 for v in yr.values() if sum(v)/len(v)>=0.55),len(yr)),"|"," ".join("%s:%d"%(str(y)[2:],round(100*sum(v)/len(v))) for y,v in sorted(yr.items())))
print("== 主: 月曜 07:00 UTC → 21:00 UTC HIGH(日本の祝日を除く)")
for s in ("AUDJPY","CHFJPY","CADJPY","EURJPY","USDJPY","GBPJPY"): show(s,run(s,7))
print("== 対照: 同じ形の火〜金(合成 3 通貨)")
for s in ("AUDJPY","CHFJPY","CADJPY"):
    print(s," ".join("%s %s"%("月火水木金"[wd],f([x for _,x in run(s,7,wd,False)])) for wd in range(1,5)))
print("== 副: EURJPY の建てる時刻(JST)ごと")
for h in range(3,12): show("EURJPY %02d:00 JST"%(h+9),run("EURJPY",h))

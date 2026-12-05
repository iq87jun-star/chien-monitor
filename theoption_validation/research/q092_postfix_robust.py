"""Q092: 月末のロンドン 16:00 の値決め直後の戻り(Q091)の確かさ。建てる時刻のずらし・USDCHF・直前の脚との関係。FXCM 1 分足の中値、同値は負け。
使い方: python3 -I q092_postfix_robust.py <FXCM の置き場> <gspc.json> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,calendar,datetime as dt,collections,statistics
F,SPX,CACHE=sys.argv[1:4]; h="2021-12"; BE=1/1.9; P=("EURUSD","GBPUSD","AUDUSD","USDCHF")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    want={"%02d:%02d"%(hh,mm) for hh in (14,15,16,17) for mm in range(0,13)}; X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(p,t,k=3): return next((X[p][(t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M")] for i in range(k+1) if (t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M") in X[p]),None)
def rep(lab,rows):
    if len(rows)<10: print("  ",lab,"本数不足",len(rows)); return
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; n=len(rows); sd=statistics.pstdev(dm) or 1; z=(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm)))
    a=[w for d_,w in rows if d_<h]; b=[w for d_,w in rows if d_>=h]; yrs=collections.defaultdict(list)
    for d_,w in rows: yrs[d_[:4]].append(w)
    print("  %s %.1f%%(前半 %.1f / 後半 %.1f)本 %d 日 %d z %.2f 年 %d/10"%(lab.ljust(24),100*sum(w for _,w in rows)/n,100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),n,len(dm),z,sum(sum(v)/len(v)>BE for k,v in yrs.items() if "2017"<=k<="2026")))
j=json.load(open(SPX)); j=j["chart"]["result"][0] if "chart" in j else j
spx={dt.datetime.utcfromtimestamp(t).date():c for t,c in zip(j["timestamp"],j["indicators"]["quote"][0]["close"]) if c}; sd_=sorted(spx)
def bst(d):
    ls=lambda mm: max(dt.date(d.year,mm,x) for x in range(25,32) if dt.date(d.year,mm,x).weekday()==6); return ls(3)<=d<ls(10)
ME=[]; y,m=2016,12
while (y,m)<=(2026,10):
    last=dt.date(y,m,calendar.monthrange(y,m)[1])
    while last.weekday()>=5: last-=dt.timedelta(days=1)
    prev=[x for x in sd_ if x<last and (x.year,x.month)==(y,m)]; pm=[x for x in sd_ if x<dt.date(y,m,1)]
    if prev and pm: ME.append((last,spx[prev[-1]]/spx[pm[-1]]-1,dt.datetime(last.year,last.month,last.day,15 if bst(last) else 16)))
    m+=1
    if m==13: y,m=y+1,1
print("(1) 建てる時刻のずらし(株高の月、EURUSD・GBPUSD・AUDUSD を LOW、判定 17:00)")
for o in (0,1,2,3,5,10):
    R=[]
    for last,mtd,fix in ME:
        if mtd>0:
            for p in P[:3]:
                b,c=at(p,fix+dt.timedelta(minutes=o),0),at(p,fix+dt.timedelta(hours=1))
                if b and c: R.append((str(last),round(c,5)<round(b,5)))
    rep("+%d 分"%o,R)
print("(1') 通貨別(+0 分)")
for p in P[:3]:
    R=[(str(last),round(at(p,fix+dt.timedelta(hours=1)),5)<round(at(p,fix),5)) for last,mtd,fix in ME if mtd>0 and at(p,fix) and at(p,fix+dt.timedelta(hours=1))]; rep(p,R)
print("(2) USDCHF(株高の月は HIGH、株安の月は LOW)")
U=[];Dn=[]
for last,mtd,fix in ME:
    b,c=at("USDCHF",fix),at("USDCHF",fix+dt.timedelta(hours=1))
    if b and c and mtd!=0: (U if mtd>0 else Dn).append((str(last),(round(c,5)>round(b,5)) if mtd>0 else (round(c,5)<round(b,5))))
rep("株高の月 HIGH",U); rep("株安の月 LOW",Dn); rep("両方",U+Dn)
print("(3)(4) 直前の脚(15:00→16:00 HIGH)との関係(株高の月、3 通貨)")
G=collections.defaultdict(list); pair=[]
for last,mtd,fix in ME:
    if mtd>0:
        for p in P[:3]:
            a,b,c=at(p,fix-dt.timedelta(hours=1)),at(p,fix),at(p,fix+dt.timedelta(hours=1))
            if a and b and c:
                pre=round(b,5)>round(a,5); post=round(c,5)<round(b,5); G[pre].append((str(last),post)); pair.append((pre,post))
rep("直前の脚が勝ち(ドル安)",G[True]); rep("直前の脚が負け",G[False])
n=len(pair); print("   2 本とも勝ち %d / 直前だけ %d / 直後だけ %d / 2 本とも負け %d(全 %d)"%(sum(a and b for a,b in pair),sum(a and not b for a,b in pair),sum(b and not a for a,b in pair),sum(not a and not b for a,b in pair),n))

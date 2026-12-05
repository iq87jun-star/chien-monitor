"""Q090: 月初(第 1 営業日 / 第 1〜3 営業日)の 07:00 JST に円クロス 23H HIGH。Q091: 月末のロンドン 16:00 → 17:00 の 1H を月末脚の逆向きに。
FXCM の中値。同じ日の複数通貨は 1 件(日平均)で z を出す。
使い方: python3 -I q090_month_turn.py <q039 キャッシュ> <FXCM の置き場> <gspc.json> <Q091 用キャッシュ>
"""
import sys,os,csv,gzip,glob,json,math,calendar,datetime as dt,collections,statistics
RAW=json.load(open(sys.argv[1])); F,SPX,CACHE=sys.argv[2:5]; h="2021-12"
def rep(lab,rows,be):
    """rows = (日付, 勝ち)。日単位にまとめる"""
    if not rows: print("  ",lab,"なし"); return
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm={k:sum(v)/len(v) for k,v in D.items()}; n=len(rows); wr=sum(w for _,w in rows)/n
    sd=statistics.pstdev(dm.values()) or 1; z=(statistics.mean(dm.values())-be)/(sd/math.sqrt(len(dm)))
    a=[w for d_,w in rows if d_<h]; b=[w for d_,w in rows if d_>=h]; r12=[w for d_,w in rows if d_>="2025-12"]
    yrs=collections.defaultdict(list)
    for d_,w in rows: yrs[d_[:4]].append(w)
    yr=sum(sum(v)/len(v)>be for k,v in yrs.items() if "2017"<=k<="2026")
    print("  %s %.1f%%(前半 %.1f / 後半 %.1f)本 %d 日 %d 日 z %.2f 年 %d/10 直近 12 か月 %.1f(%d 本)"%(lab.ljust(20),100*wr,100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),n,len(dm),z,yr,100*sum(r12)/max(1,len(r12)),len(r12)))
def g(p,d_,hh,mins):
    ds=d_.strftime("%m/%d/%Y"); return next((RAW[p][ds+" %02d:%02d"%(hh,m)] for m in mins if ds+" %02d:%02d"%(hh,m) in RAW[p]),None)
def cross(name,d_,hh,mins):
    if name=="AUDJPY":
        a,u=g("AUDUSD",d_,hh,mins),g("USDJPY",d_,hh,mins); return a*u if a and u else None
    return g(name,d_,hh,mins)
print("== Q090 月初の円クロス 23H HIGH(損益分岐 51.28、基準 54.28)")
R={1:[],3:[]}; BYP=collections.defaultdict(list); y,m=2016,12
while (y,m)<=(2026,11):
    d=dt.date(y,m,1); k=0
    while k<3:
        if d.weekday()<5:
            k+=1
            for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY"):
                e=cross(p,d-dt.timedelta(days=1),22,(0,1,2,3,4,5)); j=cross(p,d,20,(59,58,57,56,55))
                if e and j:
                    w=round(j,3)>round(e,3); R[3].append((str(d),w))
                    if k==1: R[1].append((str(d),w)); BYP[p].append((str(d),w))
        d+=dt.timedelta(days=1)
    m+=1
    if m==13: y,m=y+1,1
rep("(a) 第 1 営業日",R[1],1/1.95); rep("(b) 第 1〜3 営業日",R[3],1/1.95)
for p,v in BYP.items(): rep("  第 1 営業日 "+p,v,1/1.95)
print("== Q091 月末のロンドン 16:00 → 17:00 の 1H(損益分岐 52.63、基準 55.63)")
P=("EURUSD","GBPUSD","AUDUSD")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    want={"%02d:%02d"%(hh,mm) for hh in (14,15,16,17) for mm in (0,1,2,3)}; X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(p,t): return next((X[p][(t+dt.timedelta(minutes=k)).strftime("%m/%d/%Y %H:%M")] for k in range(4) if (t+dt.timedelta(minutes=k)).strftime("%m/%d/%Y %H:%M") in X[p]),None)
j=json.load(open(SPX)); j=j["chart"]["result"][0] if "chart" in j else j
spx={dt.datetime.utcfromtimestamp(t).date():c for t,c in zip(j["timestamp"],j["indicators"]["quote"][0]["close"]) if c}; sd=sorted(spx)
def bst(d):
    ls=lambda mm: max(dt.date(d.year,mm,x) for x in range(25,32) if dt.date(d.year,mm,x).weekday()==6); return ls(3)<=d<ls(10)
UP=[];ALL=[];PRE=[]; y,m=2016,12
while (y,m)<=(2026,10):
    last=dt.date(y,m,calendar.monthrange(y,m)[1])
    while last.weekday()>=5: last-=dt.timedelta(days=1)
    prev=[x for x in sd if x<last and (x.year,x.month)==(y,m)]; pm=[x for x in sd if x<dt.date(y,m,1)]
    if prev and pm:
        mtd=spx[prev[-1]]/spx[pm[-1]]-1; fix=dt.datetime(last.year,last.month,last.day,15 if bst(last) else 16)
        for p in P:
            a,b,c=at(p,fix-dt.timedelta(hours=1)),at(p,fix),at(p,fix+dt.timedelta(hours=1))
            if b and c and mtd!=0:
                w=(round(c,5)<round(b,5)) if mtd>0 else (round(c,5)>round(b,5)); ALL.append((str(last),w))
                if mtd>0:
                    UP.append((str(last),w))
                    if a: PRE.append((str(last),round(b,5)>round(a,5)))
    m+=1
    if m==13: y,m=y+1,1
rep("(a) 株高の月・逆向き",UP,1/1.9); rep("(b) 全部の月・逆向き",ALL,1/1.9); rep("参考: 今の月末脚(直前)",PRE,1/1.9)

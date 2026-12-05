"""Q094〜Q097: 値決めの直前・直後の対の横展開。FXCM 1 分足の中値、同値は負け。日単位の z。
使い方: python3 -I q094_fix_pairs.py <FXCM の置き場> <gspc.json> <キャッシュ json> <q039 キャッシュ> <to_live.py のある場所>
"""
import sys,os,csv,gzip,glob,json,math,calendar,datetime as dt,collections,statistics
F,SPX,CACHE,RAWF,OPS=sys.argv[1:6]; h="2021-12"; USD=("EURUSD","GBPUSD","AUDUSD","USDCHF"); JPY=("USDJPY","EURJPY","GBPJPY")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    wu={"%02d:%02d"%(hh,mm) for hh in (14,15,16,17,18) for mm in (0,1,2,3,15,16,17)}; wj={"00:%02d"%mm for mm in (40,41,42,55,56,57)}; X={p:{} for p in USD+JPY}
    for p in USD+JPY:
        want=wu if p in USD else wj
        for fn in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
RAW=json.load(open(RAWF))
def at(p,t,k=2): return next((X[p][(t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M")] for i in range(k+1) if (t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M") in X[p]),None)
def close(p,d_):
    ds=d_.strftime("%m/%d/%Y"); return next((RAW[p][ds+" 20:%02d"%m] for m in (59,58,57,56,55) if ds+" 20:%02d"%m in RAW[p]),None)
def rep(lab,rows,be):
    if len(rows)<20: print("  ",lab,"本数不足",len(rows)); return None
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; n=len(rows); sd=statistics.pstdev(dm) or 1; z=(statistics.mean(dm)-be)/(sd/math.sqrt(len(dm)))
    a=[w for d_,w in rows if d_<h]; b=[w for d_,w in rows if d_>=h]; r12=[w for d_,w in rows if d_>="2025-12"]; yrs=collections.defaultdict(list)
    for d_,w in rows: yrs[d_[:4]].append(w)
    wr=100*sum(w for _,w in rows)/n
    print("  %s %.1f%%(前半 %.1f / 後半 %.1f)本 %d 日 %d z %.2f 年 %d/10 直近 12 か月 %.1f(%d)"%(lab.ljust(26),wr,100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),n,len(dm),z,sum(sum(v)/len(v)>be for k,v in yrs.items() if "2017"<=k<="2026"),100*sum(r12)/max(1,len(r12)),len(r12))); return wr
j=json.load(open(SPX)); j=j["chart"]["result"][0] if "chart" in j else j
spx={dt.datetime.utcfromtimestamp(t).date():c for t,c in zip(j["timestamp"],j["indicators"]["quote"][0]["close"]) if c}; sd_=sorted(spx)
def bst(d):
    ls=lambda mm: max(dt.date(d.year,mm,x) for x in range(25,32) if dt.date(d.year,mm,x).weekday()==6); return ls(3)<=d<ls(10)
def fixt(d): return dt.datetime(d.year,d.month,d.day,15 if bst(d) else 16)
def won(p,b,c,low=True):
    """ドル買い戻しの向き: EURUSD など LOW、USDCHF HIGH。low=False で逆(ドル売りの向き)"""
    up=round(c,5)>round(b,5); dn=round(c,5)<round(b,5); usd_up=up if p=="USDCHF" else dn; usd_dn=dn if p=="USDCHF" else up
    return usd_up if low else usd_dn
ME=[]; y,m=2016,12
while (y,m)<=(2026,10):
    last=dt.date(y,m,calendar.monthrange(y,m)[1])
    while last.weekday()>=5: last-=dt.timedelta(days=1)
    prev=[x for x in sd_ if x<last and (x.year,x.month)==(y,m)]; pm=[x for x in sd_ if x<dt.date(y,m,1)]
    if prev and pm: ME.append((last,spx[prev[-1]]/spx[pm[-1]]-1))
    m+=1
    if m==13: y,m=y+1,1
UPM=[(d,x) for d,x in ME if x>0]
print("== Q094 月末・株高の月・値決めの時刻に建てる(4 通貨、ドル買い戻しの向き)")
A=[];B=[];C=[];H1=[]
for d,_ in UPM:
    fx=fixt(d)
    for p in USD:
        b=at(p,fx,0)
        if not b: continue
        c15,c60,c120,c17=at(p,fx+dt.timedelta(minutes=15)),at(p,fx+dt.timedelta(hours=1)),at(p,fx+dt.timedelta(hours=2)),at(p,fx+dt.timedelta(hours=1),0); cl=close(p,d)
        if c60: H1.append((str(d),won(p,b,c60)))
        if c15: A.append((str(d),won(p,b,c15)))
        if cl: B.append((str(d),won(p,b,cl)))
        if c17 and c120: C.append((str(d),won(p,c17,c120)))
rep("基準: 1H(Q091+USDCHF)",H1,1/1.9); rep("(a) 15M 16:00→16:15",A,1/1.85); rep("(b) 23H(判定 06:00 JST)",B,1/1.95); rep("(c) 2 時間目 17:00→18:00",C,1/1.9)
print("== Q095 量で分ける(1H・4 通貨)")
G={("m",True):[],("m",False):[],("p",True):[],("p",False):[]}; hm=[]; hp=collections.defaultdict(list)
for d,x in UPM:
    fx=fixt(d); big=None if len(hm)<10 else x>statistics.median(hm); hm.append(x)
    for p in USD:
        a,b,c=at(p,fx-dt.timedelta(hours=1)),at(p,fx,0),at(p,fx+dt.timedelta(hours=1))
        if b and c:
            w=won(p,b,c)
            if big is not None: G[("m",big)].append((str(d),w))
            if a:
                mv=math.log(b/a)*(-1 if p=="USDCHF" else 1)   # 正 = 直前にドル安
                bp=None if len(hp[p])<10 else mv>statistics.median(hp[p]); hp[p].append(mv)
                if bp is not None: G[("p",bp)].append((str(d),w))
rep("(a) 月間上昇が大",G[("m",True)],1/1.9); rep("(a) 月間上昇が小",G[("m",False)],1/1.9); rep("(b) 直前のドル安が大",G[("p",True)],1/1.9); rep("(b) 直前のドル安が小",G[("p",False)],1/1.9)
print("== Q096 仲値の直前: ゴトー日 09:40 → 09:55 の 15M HIGH")
sys.path.insert(0,OPS); import to_live as L
R=[]; BYP=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<5 and L.is_gotobi(d):
        for p in JPY:
            a,b=at(p,dt.datetime(d.year,d.month,d.day,0,40)),at(p,dt.datetime(d.year,d.month,d.day,0,55))
            if a and b: w=round(b,3)>round(a,3); R.append((str(d),w)); BYP[p].append((str(d),w))
    d+=dt.timedelta(days=1)
rep("3 通貨 HIGH",R,1/1.85)
for p in JPY: rep("  "+p,BYP[p],1/1.85)
print("== Q097 金曜の値決め(月末最終営業日を除く、S&P の週間騰落がプラスの週)")
mes={d for d,_ in ME}; PRE=[];POST=[];PRE_D=[];POST_D=[]; d=dt.date(2016,12,2)
while d<=dt.date(2026,11,20):
    if d not in mes:
        thu=[x for x in sd_ if x<d]; pf=[x for x in sd_ if x<=d-dt.timedelta(days=7)]
        if thu and pf and (d-thu[-1]).days<=3:
            wtd=spx[thu[-1]]/spx[pf[-1]]-1; fx=fixt(d)
            for p in USD[:3]:
                a,b,c=at(p,fx-dt.timedelta(hours=1)),at(p,fx,0),at(p,fx+dt.timedelta(hours=1))
                if a and b and wtd>0: PRE.append((str(d),won(p,a,b,low=False)))
                if b and c and wtd>0: POST.append((str(d),won(p,b,c)))
                if a and b and wtd<0: PRE_D.append((str(d),won(p,a,b,low=True)))
                if b and c and wtd<0: POST_D.append((str(d),won(p,b,c,low=False)))
    d+=dt.timedelta(days=7)
rep("(a) 直前 HIGH(株高の週)",PRE,1/1.9); rep("(b) 直後 LOW(株高の週)",POST,1/1.9); rep("参考: 株安の週 直前 LOW",PRE_D,1/1.9); rep("参考: 株安の週 直後 HIGH",POST_D,1/1.9)

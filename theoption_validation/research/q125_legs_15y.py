"""Q125: 採用中の脚(と候補 Q115)を、検証に使っていない前の期間(2012-01〜2016-11)で答え合わせする。FXCM 1 分足の中値、同値は負け。
同じ計算を 2016-12〜2026-08 にも掛け、これまでの数字(追補241)を再現できるかを先に確かめる。NZDJPY は元データが無いので月曜は EURJPY・AUDJPY の 2 通貨。
合成: AUDJPY = AUDUSD × USDJPY、CHFJPY = USDJPY ÷ USDCHF、CADJPY = USDJPY ÷ USDCAD、EURGBP = EURUSD ÷ GBPUSD、EURAUD = EURUSD ÷ AUDUSD。
判定(06:00 JST)は 20:59 UTC から遡って最初にある値。月曜の強弱(金曜の騰落)は本番の記録と定義が違う可能性があるので条件なしだけを見る。
使い方: python3 -I q125_legs_15y.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ json> <gspc.json> <gspc_old.json> <to_live.py のある場所>
"""
import sys,os,csv,gzip,glob,json,math,calendar,datetime as dt,collections,statistics
F1,F0,CACHE,SPX1,SPX0,OPS=sys.argv[1:7]; P=("USDJPY","EURJPY","GBPJPY","AUDUSD","EURUSD","GBPUSD","USDCHF","USDCAD")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    want={"%02d:%02d"%(hh,mm) for hh in range(24) for mm in (0,1,2)}|{"00:%02d"%m for m in (30,31,32,55,56,57)}|{"01:%02d"%m for m in (5,6,7)}|{"20:%02d"%m for m in (55,56,57,58,59)}; X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
sys.path.insert(0,OPS); import to_live as L
spx={}
for f in (SPX0,SPX1):
    j=json.load(open(f))["chart"]["result"][0]
    for t,c in zip(j["timestamp"],j["indicators"]["quote"][0]["close"]):
        if c: spx[dt.datetime.fromtimestamp(t,dt.timezone.utc).date()]=c
sd_=sorted(spx)
def spx_up(d):
    prev=[x for x in sd_ if x<d][-2:]; return None if len(prev)<2 else spx[prev[1]]>spx[prev[0]]
SYN={"AUDJPY":("AUDUSD","USDJPY",1),"CHFJPY":("USDJPY","USDCHF",-1),"CADJPY":("USDJPY","USDCAD",-1),"EURGBP":("EURUSD","GBPUSD",-1),"EURAUD":("EURUSD","AUDUSD",-1)}
def raw(p,k):
    if p in SYN:
        a,b,s=SYN[p]; x,y=X[a].get(k),X[b].get(k); return (x*y if s>0 else x/y) if x and y else None
    return X[p].get(k)
def at(p,t,n=3):
    for i in range(n):
        v=raw(p,(t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def last(p,d):
    for m in (59,58,57,56,55):
        v=raw(p,d.strftime("%m/%d/%Y")+" 20:%02d"%m)
        if v: return v
def dg(p): return 3 if p.endswith("JPY") else 5
def hi(p,b,c): return round(c,dg(p))>round(b,dg(p))
def lo(p,b,c): return round(c,dg(p))<round(b,dg(p))
def driver(t0,t1):
    v=[[at(b,t) for b in P[:4]] for t in (t0,t1)]
    if None in v[0] or None in v[1]: return None
    u,e,g,a=[math.log(y/x) for x,y in zip(v[0],v[1])]; return -(e+g+a+u)/3 > ((e-u)+(g-u)+a)/3,u>0 and (e+g+a+u)/3 > -((e-u)+(g-u)+a)/3
def bst(d):
    ls=lambda mm: max(dt.date(d.year,mm,x) for x in range(25,32) if dt.date(d.year,mm,x).weekday()==6); return ls(3)<=d<ls(10)
def fixt(d): return dt.datetime(d.year,d.month,d.day,15 if bst(d) else 16)
R=collections.defaultdict(list); T=lambda d,h,m=0: dt.datetime(d.year,d.month,d.day,h,m)
d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    wd=d.weekday(); ds=str(d)
    if wd<5:
        if L.is_gotobi(d):
            s=spx_up(d)
            for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
                b,c,q=at(p,T(d,0,55)),at(p,T(d,1,5)),at(p,T(d,0,30))
                if b and c and q and s is not None:
                    n=int(b>q)+int(s); w=lo(p,b,c)
                    if n: R["01 仲値 5 通貨(条件 1 つ以上)"].append((ds,w))
                    R["02   仲値: 条件 %d つ"%n].append((ds,w))
        if wd==0:
            for p in ("EURJPY","AUDJPY"):
                b,c=at(p,T(d,0)-dt.timedelta(hours=2),6),last(p,d)
                if b and c: R["03 月曜 EURJPY・AUDJPY"].append((ds,hi(p,b,c)))
        if wd in (0,1,2,4) and d.month in (1,4,5,7,8,9,10,11):
            b,c=at("EURGBP",T(d,14)),last("EURGBP",d)
            if b and c: R["04 EURGBP 夜"].append((ds,lo("EURGBP",b,c)))
        if wd<4:
            b,c,q=at("AUDJPY",T(d,17)),last("AUDJPY",d),at("AUDJPY",T(d,13))
            if b and c:
                R["05 AUDJPY 02:00"].append((ds,hi("AUDJPY",b,c)))
                if q: R["06   AUDJPY 02:00: 下げた日" if b<q else "07   AUDJPY 02:00: それ以外"].append((ds,hi("AUDJPY",b,c)))
            c=last("USDJPY",d)
            for h_,nm,k in ((15,"00:00","08"),(17,"02:00","09"),(20,"05:00","10")):
                b,q=at("USDJPY",T(d,h_)),at("USDJPY",T(d,h_-4))
                if b and q and c and b<q:
                    R["%s USDJPY %s(下げた日)"%(k,nm)].append((ds,hi("USDJPY",b,c))); dr=driver(T(d,h_-4),T(d,h_))
                    if dr: R["11   USDJPY 3 本: 円高が主因" if dr[0] else "12   USDJPY 3 本: ドル安が主因"].append((ds,hi("USDJPY",b,c)))
                if h_==15 and b and q and c and b>q:
                    dr=driver(T(d,11),T(d,15))
                    if dr: R["20 (候補 Q115)USDJPY 00:00 上げた日 × 円安が主因" if dr[1] else "21   (参考)USDJPY 00:00 上げた日 × ドル高が主因"].append((ds,hi("USDJPY",b,c)))
        if wd in (1,2,3):
            t1=T(d,21)-dt.timedelta(hours=22); t0=t1-dt.timedelta(hours=4); p_,q_,j=at("EURAUD",t1),at("EURAUD",t0),last("EURAUD",d); a1,a0=at("AUDUSD",t1),at("AUDUSD",t0)
            if p_ and q_ and j and a1 and a0 and p_>q_ and a1<a0: R["13 EURAUD 08:00"].append((ds,lo("EURAUD",p_,j)))
        lastd=dt.date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
        while lastd.weekday()>=5: lastd-=dt.timedelta(days=1)
        if d==lastd:
            prev=[x for x in sd_ if x<d and (x.year,x.month)==(d.year,d.month)]; pm=[x for x in sd_ if x<dt.date(d.year,d.month,1)]
            if prev and pm:
                x=spx[prev[-1]]/spx[pm[-1]]-1; fx=fixt(d)
                for p in ("EURUSD","GBPUSD","AUDUSD"):
                    b,c,e=at(p,fx-dt.timedelta(hours=1)),at(p,fx),at(p,fx+dt.timedelta(hours=1))
                    if b and c and x>0: R["14 月末の直前 3 通貨(株高の月)"].append((ds,hi(p,b,c)))
                    if c and e and x>0.025: R["16 月末の直後 4 通貨(株高 2.5% 超)"].append((ds,lo(p,c,e)))
                b,c,e=at("USDCHF",fx-dt.timedelta(hours=1)),at("USDCHF",fx),at("USDCHF",fx+dt.timedelta(hours=1))
                if b and c and x!=0: R["15 月末の直前 USDCHF"].append((ds,lo("USDCHF",b,c) if x>0 else hi("USDCHF",b,c)))
                if c and e and x>0.025: R["16 月末の直後 4 通貨(株高 2.5% 超)"].append((ds,hi("USDCHF",c,e)))
                c,e=at("USDJPY",fx),at("USDJPY",fx+dt.timedelta(hours=1))
                if c and e and x>0.025: R["17 月末の直後 USDJPY"].append((ds,hi("USDJPY",c,e)))
    d+=dt.timedelta(days=1)
BEs={"01":1/1.85,"02":1/1.85,"14":1/1.9,"15":1/1.9,"16":1/1.9,"17":1/1.9}
def st(rows,BE):
    if not rows: return "  -"
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; sd=statistics.pstdev(dm) or 1; z=(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm)))
    return "%.1f%%(%d 本・%d 日、z %.2f)"%(100*sum(w for _,w in rows)/len(rows),len(rows),len(dm),z)
print("脚 | 損益分岐 | 2012-01〜2016-11(答え合わせ) | 2016-12〜2026-08(これまでの検証期間)")
for k in sorted(R):
    BE=BEs.get(k[:2],1/1.95); a=[r for r in R[k] if r[0]<"2016-12"]; b=[r for r in R[k] if r[0]>="2016-12"]
    print("%s | %.2f | %s | %s"%(k[3:],100*BE,st(a,BE),st(b,BE)))
    if k[:2] in ("01","03","04","05","08","09","10","13","20"):
        ys=collections.defaultdict(list)
        for d_,w in a: ys[d_[:4]].append(w)
        print("      年別: "+" ".join("%s %.0f%%(%d)"%(y,100*sum(v)/len(v),len(v)) for y,v in sorted(ys.items())))

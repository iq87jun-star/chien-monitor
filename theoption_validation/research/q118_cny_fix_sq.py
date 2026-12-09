"""Q118: 人民元の基準値(毎日 10:15 JST)の前後、Q119: 日経平均の SQ の日(第 2 金曜)の朝 09:00 JST。FXCM 1 分足の中値、同値は負け。
型(実行前に固定):
 Q118 15M(1.85 倍、基準 57.05): 10:15 → 10:30。(a) 直前 15 分(10:00 → 10:15)の逆、(b) 同じ向き、(c) 条件なしの HIGH。通貨 AUDUSD・AUDJPY(合成)・USDJPY・EURUSD。ゴトー日とそれ以外を分ける。
 Q119 SQ の日: 15M 09:00 → 09:15(直前 30 分の逆 / 同じ向き / HIGH)と 1H 09:00 → 10:00(1.90 倍、基準 55.63。直前 1 時間の逆 / 同じ向き / HIGH)。通貨 USDJPY・EURJPY・GBPJPY・AUDJPY(合成)。比較に SQ 以外の金曜。
 合格 = 全体・前半・後半とも基準以上、かつ日単位 z 3.0 以上。
使い方: python3 -I q118_cny_fix_sq.py <FXCM の置き場> <キャッシュ json> <to_live.py のある場所>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections,statistics
F,CACHE,OPS=sys.argv[1:4]; P=("USDJPY","EURJPY","GBPJPY","AUDUSD","EURUSD"); h="2021-12"
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    want={"%s:%02d"%(a,b+k) for a,b in (("23",0),("23",30),("00",0),("00",15),("01",0),("01",15),("01",30)) for k in range(3)}; X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
sys.path.insert(0,OPS); import to_live as L
def at(p,t):
    if p=="AUDJPY":
        a,u=at("AUDUSD",t),at("USDJPY",t); return a*u if a and u else None
    for k in range(3):
        v=X[p].get((t+dt.timedelta(minutes=k)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def rep(lab,rows,BE,line):
    if len(rows)<30: print("  %s 本数不足 %d"%(lab,len(rows))); return
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; n=len(rows); sd=statistics.pstdev(dm) or 1; z=(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm)))
    a=[w for d_,w in rows if d_<h]; b=[w for d_,w in rows if d_>=h]; yrs=collections.defaultdict(list)
    for d_,w in rows: yrs[d_[:4]].append(w)
    wr,wa,wb=100*sum(w for _,w in rows)/n,100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)); ok=min(wr,wa,wb)>=line and z>=3
    print("  %s %.1f%%(前半 %.1f / 後半 %.1f)本 %d 日 %d z %.2f 年 %d/10%s"%(lab.ljust(26),wr,wa,wb,n,len(dm),z,sum(sum(v)/len(v)>BE for k,v in yrs.items() if "2017"<=k<="2026")," ★合格" if ok else ""))
def trio(R,key,d,p,b,c,q,dig):
    b_,c_=round(b,dig),round(c,dig); R[key+" HIGH"].append((d,c_>b_)); R[key+" LOW"].append((d,c_<b_))
    if q and round(q,dig)!=b_:
        up=b_>round(q,dig); R[key+" 逆"].append((d,(c_<b_) if up else (c_>b_))); R[key+" 同じ向き"].append((d,(c_>b_) if up else (c_<b_)))
R=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,12,4):
    if d.weekday()<5:
        t0=dt.datetime(d.year,d.month,d.day); ds=str(d); go="ゴトー日" if L.is_gotobi(d) else "ゴトー日以外"
        for p in ("AUDUSD","AUDJPY","USDJPY","EURUSD"):
            q,b,c=at(p,t0+dt.timedelta(hours=1)),at(p,t0+dt.timedelta(hours=1,minutes=15)),at(p,t0+dt.timedelta(hours=1,minutes=30)); dig=3 if p.endswith("JPY") else 5
            if b and c:
                for g in ("全部の日",go): trio(R,"Q118 %s %s"%(g,p),ds,p,b,c,q,dig); trio(R,"Q118 %s 4 通貨"%g,ds,p,b,c,q,dig)
        if d.weekday()==4:
            sq="SQ" if 8<=d.day<=14 else "SQ 以外の金曜"; big=sq=="SQ" and d.month in (3,6,9,12)
            for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY"):
                b=at(p,t0); q30=at(p,t0-dt.timedelta(minutes=30)); q60=at(p,t0-dt.timedelta(hours=1)); c15=at(p,t0+dt.timedelta(minutes=15)); c60=at(p,t0+dt.timedelta(hours=1))
                for lab,c,q in (("15M",c15,q30),("1H",c60,q60)):
                    if b and c:
                        trio(R,"Q119 %s %s %s"%(sq,lab,p),ds,p,b,c,q,3); trio(R,"Q119 %s %s 4 通貨"%(sq,lab),ds,p,b,c,q,3)
                        if big: trio(R,"Q119 3・6・9・12 月の SQ %s 4 通貨"%lab,ds,p,b,c,q,3)
    d+=dt.timedelta(days=1)
print("== Q118 人民元の基準値 10:15 → 10:30(15M、損益分岐 54.05、基準 57.05)")
for k in sorted(R):
    if k.startswith("Q118"): rep(k[5:],R[k],1/1.85,57.05)
print("== Q119 SQ の日 09:00(15M: 基準 57.05 / 1H: 損益分岐 52.63、基準 55.63)")
for k in sorted(R):
    if k.startswith("Q119"): one="1H" in k; rep(k[5:],R[k],1/1.9 if one else 1/1.85,55.63 if one else 57.05)

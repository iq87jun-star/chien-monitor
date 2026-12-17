"""Q169: 15 分の商品 × 直前 1・2・5 分の向き(続き / 戻り)。見つける期間(2012〜2019)→ 答え合わせ(2020〜)。中値、同値は負け、幅の広い回は除く、夏冬に分ける。
使い方: python3 -I q169_short_pre_15m.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ(55・56 分)> <q163 のキャッシュ(58〜02 分)> <q166 のキャッシュ(15・16 分)>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections,statistics
F1,F0,CACHE,C163,C166=sys.argv[1:6]; P=("USDJPY","EURJPY","GBPJPY","EURUSD","GBPUSD","AUDUSD","USDCHF")
if os.path.exists(CACHE): X5=json.load(open(CACHE))
else:
    X5={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if not r or not r[0][:2].isdigit(): continue
                    m=r[0][14:16]
                    if m in ("55","56"): X5[p][r[0][6:10]+r[0][0:2]+r[0][3:5]+r[0][11:13]+m]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X5,open(CACHE,"w"))
A=json.load(open(C163)); B=json.load(open(C166))
def q(D,p,t,n=1):
    for i in range(n+1):
        v=D[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
def z(w): n=len(w); return (sum(w)/n-0.5)/math.sqrt(0.25/n) if n else 0
def pc(w): return 100*sum(w)/len(w) if w else float("nan")
def summer(d):
    def ns(y,m,n): a=dt.date(y,m,1); return a+dt.timedelta(days=(6-a.weekday())%7+7*(n-1))
    return ns(d.year,3,2)<=d<ns(d.year,11,1)
D0,D1,D2,LAST=dt.date(2012,1,2),dt.date(2020,1,1),dt.date(2026,12,5),dt.date(2023,12,5)
MED={p:statistics.median([v[1]-v[0] for k,v in A[p].items() if k[-2:]=="00"]) for p in P}
res={}
for p in P:
    dg=3 if "JPY" in p else 5; lim=3*MED[p]; d=D0; mid=lambda v:(v[0]+v[1])/2
    while d<D2:
        for h in range(24):
            t=dt.datetime(d.year,d.month,d.day,h)
            if t.weekday()==5 or (t.weekday()==6 and h<23) or (t.weekday()==4 and h>=21): continue
            a=A[p].get(t.strftime("%Y%m%d%H%M")); b=q(B,p,t+dt.timedelta(minutes=15))
            if not a or not b or a[1]-a[0]>lim or b[1]-b[0]>lim: continue
            up=round(mid(b),dg)>round(mid(a),dg); dn=round(mid(b),dg)<round(mid(a),dg); jh=(h+9)%24
            for lb,r in ((1,A[p].get((t-dt.timedelta(minutes=1)).strftime("%Y%m%d%H%M"))),(2,A[p].get((t-dt.timedelta(minutes=2)).strftime("%Y%m%d%H%M"))),(5,X5[p].get((t-dt.timedelta(minutes=5)).strftime("%Y%m%d%H%M")))):
                if not r or r[1]-r[0]>lim or round(mid(r),dg)==round(mid(a),dg): continue
                pre="上げ" if mid(a)>mid(r) else "下げ"
                res.setdefault((p,jh,lb,pre,"HIGH"),[]).append((d,up)); res.setdefault((p,jh,lb,pre,"LOW"),[]).append((d,dn))
        d+=dt.timedelta(days=1)
cand=[]; nc=0; nf=0
for k,g in res.items():
    w1=[x for d,x in g if d<D1]; w2=[x for d,x in g if d>=D1]; w3=[x for d,x in g if d>=LAST]
    if len(w1)<300 or len(w2)<300: continue
    nc+=1
    if pc(w1)>=59 and z(w1)>=3.0:
        nf+=1; s=[x for d,x in g if summer(d)]; w=[x for d,x in g if not summer(d)]
        cand.append((pc(w2)>=57 and z(w2)>=2.0 and pc(w3)>=55.5,k,pc(w1),len(w1),z(w1),pc(w2),len(w2),z(w2),pc(w3),pc(s),len(s),pc(w),len(w)))
print("セルの数",nc,"見つける期間を通った数",nf)
for ok,k,p1,n1,z1,p2,n2,z2,p3,ps,ns_,pw,nw in sorted(cand,key=lambda c:(not c[0],-c[5])):
    print("通過" if ok else "落ち",k[0],"%02d:00 JST"%k[1],"直前 %d 分 %s → %s"%(k[2],k[3],k[4]),"| 見つける %.1f%%(n%d,z%.1f) | 答え合わせ %.1f%%(n%d,z%.1f) | 直近3年 %.1f%% | 夏 %.1f%%(n%d) 冬 %.1f%%(n%d)"%(p1,n1,z1,p2,n2,z2,p3,ps,ns_,pw,nw))

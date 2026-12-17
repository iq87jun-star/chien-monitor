"""Q166: 15 分の商品(分岐 54.05%)の総当たりを、見つける期間(2012〜2019)と答え合わせの期間(2020〜)に分ける。
(1) 条件なし: 通貨 × 曜日 × 毎正時 × 向き。(2) 条件つき: 直前 15・60 分の向き → 続き / 戻り(曜日はまとめる)。中値どうし、同値は負け、幅の広い回は除く。
使い方: python3 -I q166_15m_grid_holdout.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections,statistics
F1,F0,CACHE=sys.argv[1:4]; P=("USDJPY","EURJPY","GBPJPY","EURUSD","GBPUSD","AUDUSD","USDCHF")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if not r or not r[0][:2].isdigit(): continue
                    m=r[0][14:16]
                    if m in ("00","01","15","16","45","46"): X[p][r[0][6:10]+r[0][0:2]+r[0][3:5]+r[0][11:13]+m]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(p,t):
    for i in (0,1):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
def z(w): n=len(w); return (sum(w)/n-0.5)/math.sqrt(0.25/n) if n else 0
def pc(w): return 100*sum(w)/len(w) if w else float("nan")
D0,D1,D2,LAST=dt.date(2012,1,2),dt.date(2020,1,1),dt.date(2026,12,5),dt.date(2023,12,5)
MED={p:statistics.median([v[1]-v[0] for k,v in X[p].items() if k[-2:]=="00"]) for p in P}
res={}
for p in P:
    dg=3 if "JPY" in p else 5; lim=3*MED[p]; d=D0
    while d<D2:
        for h in range(24):
            t=dt.datetime(d.year,d.month,d.day,h)
            if t.weekday()==5 or (t.weekday()==6 and h<22) or (t.weekday()==4 and h>=21): continue
            a=at(p,t); b=at(p,t+dt.timedelta(minutes=15))
            if not a or not b or a[1]-a[0]>lim or b[1]-b[0]>lim: continue
            ma,mb=(a[0]+a[1])/2,(b[0]+b[1])/2; up=round(mb,dg)>round(ma,dg); dn=round(mb,dg)<round(ma,dg); j=t+dt.timedelta(hours=9)
            res.setdefault(("無",p,j.weekday(),j.hour,"-","HIGH"),[]).append((d,up)); res.setdefault(("無",p,j.weekday(),j.hour,"-","LOW"),[]).append((d,dn))
            for lb in (15,60):
                r=at(p,t-dt.timedelta(minutes=lb))
                if not r or r[1]-r[0]>lim: continue
                mr=(r[0]+r[1])/2
                if round(ma,dg)==round(mr,dg): continue
                pre="上げ" if ma>mr else "下げ"
                res.setdefault(("条",p,lb,j.hour,pre,"HIGH"),[]).append((d,up)); res.setdefault(("条",p,lb,j.hour,pre,"LOW"),[]).append((d,dn))
        d+=dt.timedelta(days=1)
cand=[]; nf=collections.Counter(); nc=collections.Counter()
for k,g in res.items():
    w1=[x for d,x in g if d<D1]; w2=[x for d,x in g if d>=D1]; w3=[x for d,x in g if d>=LAST]
    if len(w1)<200 or len(w2)<200: continue
    nc[k[0]]+=1
    if pc(w1)>=59 and z(w1)>=3.0:
        nf[k[0]]+=1; cand.append((pc(w2)>=57 and z(w2)>=2.0 and pc(w3)>=55.5,k,pc(w1),len(w1),z(w1),pc(w2),len(w2),z(w2),pc(w3)))
print("セルの数",dict(nc),"見つける期間を通った数",dict(nf))
best=sorted(((pc([x for d,x in g if d<D1]),k) for k,g in res.items() if len(g)>500),reverse=True)[:8]
print("見つける期間の上位(参考):"," / ".join("%s %s %s %02d:00 %s %s %.1f%%"%(k[0],k[1],("月火水木金土日"[k[2]] if k[0]=="無" else "直前%d分"%k[2]),k[3],k[4],k[5],v) for v,k in best))
for ok,k,p1,n1,z1,p2,n2,z2,p3 in sorted(cand,key=lambda c:(not c[0],-c[5])):
    print("候補" if ok else "落ち",k,"| 見つける %.1f%%(n%d,z%.1f) | 答え合わせ %.1f%%(n%d,z%.1f) | 直近3年 %.1f%%"%(p1,n1,z1,p2,n2,z2,p3))

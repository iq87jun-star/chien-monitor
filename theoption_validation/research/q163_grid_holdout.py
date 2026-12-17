"""Q163: 曜日 × 時刻 × 通貨 × 向きの総当たりを、見つける期間(2012〜2019)と答え合わせの期間(2020〜)に分ける。
形 A = 23H(次の 21:00 UTC 判定)、形 B = 1H。HIGH は買値どうし、LOW は売値どうし、同値は負け。FXCM 1 分足(UTC)。
使い方: python3 -I q163_grid_holdout.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F1,F0,CACHE=sys.argv[1:4]; P=("USDJPY","EURJPY","GBPJPY","EURUSD","GBPUSD","AUDUSD","USDCHF")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if not r or not r[0][:2].isdigit(): continue   # 見出し行
                    m=r[0][14:16]
                    if m<="02" or m>="58":
                        k=r[0][6:10]+r[0][0:2]+r[0][3:5]+r[0][11:13]+m
                        X[p][k]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(p,t,back=False):
    for i in ((0,-1,-2) if back else (0,1,2)):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
def z(w): n=len(w); return (sum(w)/n-0.5)/math.sqrt(0.25/n) if n else 0
def pc(w): return 100*sum(w)/len(w) if w else float("nan")
D0,D1,D2,LAST=dt.date(2012,1,2),dt.date(2020,1,1),dt.date(2026,12,5),dt.date(2023,12,5)
res={}; SP={}   # (form,pair,wd_jst,hour_jst,dir) -> [(date,中値の勝ち,買値/売値の勝ち,幅)]
for p in P:
    dg=3 if "JPY" in p else 5; d=D0
    while d<D2:
        for h in range(24):
            t=dt.datetime(d.year,d.month,d.day,h); j=t+dt.timedelta(hours=9)
            if t.weekday()==5 or (t.weekday()==6 and h<22) or (t.weekday()==4 and h>=21): continue
            a=at(p,t)
            if not a: continue
            ex=dt.datetime(d.year,d.month,d.day,21) if h<21 else dt.datetime(d.year,d.month,d.day,21)+dt.timedelta(days=1)
            for form,te,back in (("A",ex,True),("B",t+dt.timedelta(hours=1),False)):
                if form=="A" and h==21: continue
                if form=="B" and (t.weekday()==4 and h>=20): continue
                b=at(p,te,back or (form=="B" and te.hour==21))
                if not b: continue
                # 追補322: 買値どうし・売値どうしは、建てる時刻の幅が広いと HIGH も LOW も勝ちに見える(07:00 JST の 1H が両方向で 60〜78%)。
                #   判定は中値どうしに直し、建てる時刻か判定の時刻の幅がその通貨の中央値の 3 倍を超える回は数えない。買値・売値の版は参考に残す。
                sa,sb=a[1]-a[0],b[1]-b[0]; SP.setdefault(p,[]).append(sa)
                ma,mb=(a[0]+a[1])/2,(b[0]+b[1])/2
                for dr,wm,wq in (("HIGH",round(mb,dg)>round(ma,dg),round(b[0],dg)>round(a[0],dg)),("LOW",round(mb,dg)<round(ma,dg),round(b[1],dg)<round(a[1],dg))):
                    res.setdefault((form,p,j.weekday(),j.hour,dr),[]).append((d,wm,wq,sa if form=="A" else max(sa,sb)))   # 形 A の判定(21:00 UTC)は夏に幅が開くので、建てる時刻の幅だけで除く(中値は幅の影響が小さい)
        d+=dt.timedelta(days=1)
TH={"A":(57,55,53),"B":(58,56,54)}; cand=[]; nfound=collections.Counter(); ncell=collections.Counter()
import statistics
MED={p:statistics.median(v) for p,v in SP.items()}; RAW=res; res={k:[(d,wm) for d,wm,wq,sp in g if sp<=3*MED[k[1]]] for k,g in RAW.items()}
for k,g in res.items():
    form=k[0]; w1=[x for d,x in g if d<D1]; w2=[x for d,x in g if d>=D1]; w3=[x for d,x in g if d>=LAST]
    if len(w1)<200 or len(w2)<200: continue
    ncell[form]+=1
    if pc(w1)>=TH[form][0] and z(w1)>=3.0:
        nfound[form]+=1
        ok=pc(w2)>=TH[form][1] and z(w2)>=2.0 and pc(w3)>=TH[form][2]
        cand.append((ok,k,pc(w1),len(w1),z(w1),pc(w2),len(w2),z(w2),pc(w3)))
print("セルの数",dict(ncell),"見つける期間を通った数",dict(nfound))
def nb(k):
    out=[]
    for dh in (-1,1):
        h=k[3]+dh; wd=k[2]
        if h<0: h+=24; wd=(wd-1)%7
        if h>23: h-=24; wd=(wd+1)%7
        g=res.get((k[0],k[1],wd,h,k[4]))
        out.append("%.0f"%pc([x for _,x in g]) if g else "-")
    return "/".join(out)
for ok,k,p1,n1,z1,p2,n2,z2,p3 in sorted(cand,key=lambda c:(not c[0],-c[5])):
    opp=res.get((k[0],k[1],k[2],k[3],"LOW" if k[4]=="HIGH" else "HIGH"),[]); kept=len(res[k])/max(1,len(RAW[k]))
    print("逆向き(全期間) %.0f%% 数えた割合 %.0f%% |"%(pc([x for _,x in opp]),100*kept),end=" ")
    print("候補" if ok else "落ち",k[0],k[1],"月火水木金土日"[k[2]],"%02d:00"%k[3],k[4],"| 見つける %.1f%%(n%d,z%.1f) | 答え合わせ %.1f%%(n%d,z%.1f) | 直近3年 %.1f%% | 隣の時刻(全期間) %s"%(p1,n1,z1,p2,n2,z2,p3,nb(k)))

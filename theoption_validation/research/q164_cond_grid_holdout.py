"""Q164: 条件つきの形(直前 1・4 時間の向き → 続き / 戻り)の総当たりを、見つける期間(2012〜2019)と答え合わせの期間(2020〜)に分ける。
形 A = 23H(次の 21:00 UTC 判定)、形 B = 1H。中値どうし、同値は負け、幅が中央値の 3 倍を超える回は除く。Q163 のキャッシュ(毎正時の前後の買値・売値)を使う。
使い方: python3 -I q164_cond_grid_holdout.py <q163 のキャッシュ json>
"""
import sys,json,math,datetime as dt,collections,statistics
X=json.load(open(sys.argv[1])); P=list(X)
def at(p,t,back=False):
    for i in ((0,-1,-2) if back else (0,1,2)):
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
            a=at(p,t)
            if not a or a[1]-a[0]>lim: continue
            ma=(a[0]+a[1])/2; ex=dt.datetime(d.year,d.month,d.day,21) if h<21 else dt.datetime(d.year,d.month,d.day,21)+dt.timedelta(days=1)
            outs={}
            if h!=21:
                b=at(p,ex,True)
                if b: outs["A"]=(b[0]+b[1])/2
            if not (t.weekday()==4 and h>=20):
                b=at(p,t+dt.timedelta(hours=1))
                if b and b[1]-b[0]<=lim: outs["B"]=(b[0]+b[1])/2
            if not outs: continue
            jh=(h+9)%24
            for lb in (1,4):
                r=at(p,t-dt.timedelta(hours=lb))
                if not r or r[1]-r[0]>lim: continue
                mr=(r[0]+r[1])/2
                if round(ma,dg)==round(mr,dg): continue
                pre="上げ" if ma>mr else "下げ"
                for form,mb in outs.items():
                    up=round(mb,dg)>round(ma,dg); dn=round(mb,dg)<round(ma,dg)
                    res.setdefault((form,p,jh,lb,pre,"HIGH"),[]).append((d,up)); res.setdefault((form,p,jh,lb,pre,"LOW"),[]).append((d,dn))
        d+=dt.timedelta(days=1)
TH={"A":(57,55,53),"B":(58,56,54)}; cand=[]; nf=collections.Counter(); nc=collections.Counter()
for k,g in res.items():
    f=k[0]; w1=[x for d,x in g if d<D1]; w2=[x for d,x in g if d>=D1]; w3=[x for d,x in g if d>=LAST]
    if len(w1)<300 or len(w2)<300: continue
    nc[f]+=1
    if pc(w1)>=TH[f][0] and z(w1)>=3.0:
        nf[f]+=1; ok=pc(w2)>=TH[f][1] and z(w2)>=2.0 and pc(w3)>=TH[f][2]
        cand.append((ok,k,pc(w1),len(w1),z(w1),pc(w2),len(w2),z(w2),pc(w3)))
print("セルの数",dict(nc),"見つける期間を通った数",dict(nf))
def nb(k):
    o=[]
    for dh in (-1,1):
        g=res.get((k[0],k[1],(k[2]+dh)%24,k[3],k[4],k[5])); o.append("%.0f"%pc([x for _,x in g]) if g else "-")
    return "/".join(o)
for ok,k,p1,n1,z1,p2,n2,z2,p3 in sorted(cand,key=lambda c:(not c[0],c[1][0],-c[5])):
    kind="戻り" if (k[4]=="下げ")==(k[5]=="HIGH") else "続き"
    other=res.get((k[0],k[1],k[2],k[3],"上げ" if k[4]=="下げ" else "下げ",k[5]),[])
    print("候補" if ok else "落ち",k[0],k[1],"%02d:00"%k[2],"直前%d時間 %s → %s(%s)"%(k[3],k[4],k[5],kind),"| 見つける %.1f%%(n%d,z%.1f) | 答え合わせ %.1f%%(n%d,z%.1f) | 直近3年 %.1f%% | 隣の時刻 %s | 条件の逆の日に同じ向き %.0f%%"%(p1,n1,z1,p2,n2,z2,p3,nb(k),pc([x for _,x in other])))

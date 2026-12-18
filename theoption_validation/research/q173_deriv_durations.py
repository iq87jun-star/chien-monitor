"""Q173: Deriv 向け — 2・3・4 時間の固定の長さの形を、見つける期間(2012〜2019)と答え合わせ(2020〜)に分ける。分岐 55%。中値、同値は負け、幅の広い回は除く。
使い方: python3 -I q173_deriv_durations.py <q163 のキャッシュ>
"""
import sys,json,math,datetime as dt,collections,statistics
X=json.load(open(sys.argv[1])); P=list(X)
def at(p,t):
    for i in (0,1,2):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
def z(w): n=len(w); return (sum(w)/n-0.5)/math.sqrt(0.25/n) if n else 0
def pc(w): return 100*sum(w)/len(w) if w else float("nan")
D0,D1,D2,LAST=dt.date(2012,1,2),dt.date(2020,1,1),dt.date(2026,12,5),dt.date(2023,12,5)
MED={p:statistics.median([v[1]-v[0] for k,v in X[p].items() if k[-2:]=="00"]) for p in P}; mid=lambda v:(v[0]+v[1])/2
res={}
for p in P:
    dg=3 if "JPY" in p else 5; lim=3*MED[p]; d=D0
    while d<D2:
        for h in range(24):
            if h==22: continue   # Deriv の休止の時間に建てる形は除く
            t=dt.datetime(d.year,d.month,d.day,h)
            if t.weekday()==5 or (t.weekday()==6 and h<23) or (t.weekday()==4 and h>=18): continue
            a=at(p,t)
            if not a or a[1]-a[0]>lim: continue
            ma=mid(a); j=t+dt.timedelta(hours=9); pres={}
            for lb in (1,4):
                r=at(p,t-dt.timedelta(hours=lb))
                if r and r[1]-r[0]<=lim and round(mid(r),dg)!=round(ma,dg): pres[lb]="上げ" if ma>mid(r) else "下げ"
            for L in (2,3,4):
                te=t+dt.timedelta(hours=L)
                if te.weekday()==4 and te.hour>=21: continue
                b=at(p,te)
                if not b or b[1]-b[0]>lim: continue
                up=round(mid(b),dg)>round(ma,dg); dn=round(mid(b),dg)<round(ma,dg)
                span=any((t+dt.timedelta(hours=k)).hour==22 for k in range(1,L))   # 休止(22 時台 UTC)をまたぐ
                for dr,w in (("HIGH",up),("LOW",dn)):
                    res.setdefault(("無",p,j.hour,L,"曜日 "+"月火水木金土日"[j.weekday()],dr,span),[]).append((d,w))
                    for lb,pre in pres.items(): res.setdefault(("条",p,j.hour,L,"直前%d時間 %s"%(lb,pre),dr,span),[]).append((d,w))
        d+=dt.timedelta(days=1)
cand=[]; nc=collections.Counter(); nf=collections.Counter()
for k,g in res.items():
    w1=[x for d,x in g if d<D1]; w2=[x for d,x in g if d>=D1]; w3=[x for d,x in g if d>=LAST]
    if len(w1)<200 or len(w2)<200: continue
    nc[k[0]]+=1
    if pc(w1)>=59 and z(w1)>=3.0:
        nf[k[0]]+=1; cand.append((pc(w2)>=58 and z(w2)>=2.0 and pc(w3)>=56,k,pc(w1),len(w1),z(w1),pc(w2),len(w2),z(w2),pc(w3)))
print("セルの数",dict(nc),"見つける期間を通った数",dict(nf),"答え合わせも通った数",sum(1 for c in cand if c[0]))
def known(k): return "JPY" in k[1] and k[5]=="HIGH" and (k[2]<=5 or k[2]>=21) and (k[0]=="無" or "下げ" in k[4])
for ok,k,p1,n1,z1,p2,n2,z2,p3 in sorted(cand,key=lambda c:(not c[0],known(c[1]),-c[5])):
    tag=("既知の系統" if known(k) else "★新しい系統") if ok else "落ち"
    print(tag,k[0],k[1],"%02d:00 JST"%k[2],"%d 時間"%k[3],k[4],"→",k[5],"(休止をまたぐ)" if k[6] else "","| 見つける %.1f%%(n%d,z%.1f) | 答え合わせ %.1f%%(n%d,z%.1f) | 直近3年 %.1f%%"%(p1,n1,z1,p2,n2,z2,p3))

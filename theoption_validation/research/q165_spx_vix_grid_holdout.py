"""Q165: 株と VIX の状態(直近の米国の取引日)を条件にした形の総当たりを、見つける期間(2012〜2019)と答え合わせの期間(2020〜)に分ける。
状態 8 つ: S&P500 の騰落の向き / ±1% 以上の向き / VIX 終値 20 以上・未満 / VIX の前日比の向き。形 A = 23H、形 B = 1H。中値、同値は負け、幅の広い回は除く。
使い方: python3 -I q165_spx_vix_grid_holdout.py <q163 のキャッシュ> <gspc.json(2016〜)> <gspc_old.json(2011〜2016)> <VIXCLS の csv>
"""
import sys,json,csv,math,datetime as dt,collections,statistics,bisect
X=json.load(open(sys.argv[1])); P=list(X)
spx={}
for fn in sys.argv[3],sys.argv[2]:
    r=json.load(open(fn))["chart"]["result"][0]
    for t,c in zip(r["timestamp"],r["indicators"]["quote"][0]["close"]):
        if c: spx[dt.datetime.utcfromtimestamp(t).date()]=c
vix={}
for r in csv.reader(open(sys.argv[4])):
    try: vix[dt.date.fromisoformat(r[0])]=float(r[1])
    except Exception: pass
days=sorted(d for d in spx if d in vix)
def states(t):
    """建てる時刻 t(UTC)より前に確定している直近の取引日の状態の一覧。"""
    lim=t.date() if t.hour>=22 else t.date()-dt.timedelta(days=1)
    i=bisect.bisect_right(days,lim)-1
    if i<1: return []
    d,pd=days[i],days[i-1]
    if (t.date()-d).days>5: return []
    r=spx[d]/spx[pd]-1; s=["S&P 上げ" if r>0 else "S&P 下げ","VIX 20 以上" if vix[d]>=20 else "VIX 20 未満","VIX 上げ" if vix[d]>vix[pd] else "VIX 下げ"]
    if r>=0.01: s.append("S&P +1% 以上")
    if r<=-0.01: s.append("S&P −1% 以下")
    return s
OPP={"S&P 上げ":"S&P 下げ","S&P 下げ":"S&P 上げ","VIX 20 以上":"VIX 20 未満","VIX 20 未満":"VIX 20 以上","VIX 上げ":"VIX 下げ","VIX 下げ":"VIX 上げ","S&P +1% 以上":"S&P −1% 以下","S&P −1% 以下":"S&P +1% 以上"}
def at(p,t,back=False):
    for i in ((0,-1,-2) if back else (0,1,2)):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
def z(w): n=len(w); return (sum(w)/n-0.5)/math.sqrt(0.25/n) if n else 0
def pc(w): return 100*sum(w)/len(w) if w else float("nan")
D0,D1,D2,LAST=dt.date(2012,1,2),dt.date(2020,1,1),dt.date(2026,12,1),dt.date(2023,12,1)
MED={p:statistics.median([v[1]-v[0] for k,v in X[p].items() if k[-2:]=="00"]) for p in P}
res={}; allr={}
for p in P:
    dg=3 if "JPY" in p else 5; lim=3*MED[p]; d=D0
    while d<D2:
        for h in range(24):
            t=dt.datetime(d.year,d.month,d.day,h)
            if t.weekday()==5 or (t.weekday()==6 and h<22) or (t.weekday()==4 and h>=21): continue
            a=at(p,t)
            if not a or a[1]-a[0]>lim: continue
            st=states(t)
            if not st: continue
            ma=(a[0]+a[1])/2; outs={}
            if h!=21:
                ex=dt.datetime(d.year,d.month,d.day,21) if h<21 else dt.datetime(d.year,d.month,d.day,21)+dt.timedelta(days=1); b=at(p,ex,True)
                if b: outs["A"]=(b[0]+b[1])/2
            if not (t.weekday()==4 and h>=20):
                b=at(p,t+dt.timedelta(hours=1))
                if b and b[1]-b[0]<=lim: outs["B"]=(b[0]+b[1])/2
            jh=(h+9)%24
            for f,mb in outs.items():
                up=round(mb,dg)>round(ma,dg); dn=round(mb,dg)<round(ma,dg)
                for s in st:
                    res.setdefault((f,p,jh,s,"HIGH"),[]).append((d,up)); res.setdefault((f,p,jh,s,"LOW"),[]).append((d,dn))
        d+=dt.timedelta(days=1)
TH={"A":(57,55,53),"B":(58,56,54)}; cand=[]; nf=collections.Counter(); nc=collections.Counter()
for k,g in res.items():
    f=k[0]; w1=[x for d,x in g if d<D1]; w2=[x for d,x in g if d>=D1]; w3=[x for d,x in g if d>=LAST]
    if len(w1)<300 or len(w2)<200: continue
    nc[f]+=1
    if pc(w1)>=TH[f][0] and z(w1)>=3.0:
        nf[f]+=1; o=res.get((k[0],k[1],k[2],OPP[k[3]],k[4]),[]); diff=pc([x for _,x in g])-pc([x for _,x in o]) if o else float("nan")
        ok=pc(w2)>=TH[f][1] and z(w2)>=2.0 and pc(w3)>=TH[f][2]
        cand.append((ok,diff,k,pc(w1),len(w1),z(w1),pc(w2),len(w2),z(w2),pc(w3)))
print("セルの数",dict(nc),"見つける期間を通った数",dict(nf))
for ok,diff,k,p1,n1,z1,p2,n2,z2,p3 in sorted(cand,key=lambda c:(not c[0],-(c[1] if c[1]==c[1] else -99))):
    tag=("候補" if diff>=4 else "通過(条件の差が小さい = 既知の言い換え)") if ok else "落ち"
    print(tag,k[0],k[1],"%02d:00"%k[2],k[3],"→",k[4],"| 見つける %.1f%%(n%d,z%.1f) | 答え合わせ %.1f%%(n%d,z%.1f) | 直近3年 %.1f%% | 逆の状態との差 %+.1f"%(p1,n1,z1,p2,n2,z2,p3,diff))

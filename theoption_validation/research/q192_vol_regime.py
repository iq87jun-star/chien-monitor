"""Q192: 相場の状態(USDJPY の値動きの荒さ)で、今の脚の勝率が変わるか。q126_15y_portfolio.py の前半(読み込みと関数)を再利用。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q125_legs_15y.py"),encoding="utf-8").read(); exec(src[:src.index("R=collections.defaultdict(list)")])
import numpy as np
T=lambda d,h,m=0: dt.datetime(d.year,d.month,d.day,h,m); COST={"USDJPY":0.3,"EURUSD":0.3,"AUDUSD":0.5,"EURJPY":0.6,"AUDJPY":0.7,"GBPUSD":0.8,"EURGBP":0.8,"GBPJPY":1.0,"USDCHF":1.0,"CHFJPY":1.5,"CADJPY":1.5,"EURAUD":1.5}
G=collections.defaultdict(list); PAIRS_={}
def add(g,d,p,b,c,long_):
    pip=0.01 if p.endswith("JPY") else 0.0001; G[g].append((d,((c-b) if long_ else (b-c))/pip,COST[p])); PAIRS_.setdefault(g,[]).append(p)
d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    wd=d.weekday()
    if wd<5:
        if L.is_gotobi(d):
            s=spx_up(d)
            for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
                b,c,q=at(p,T(d,0,55)),at(p,T(d,1,5)),at(p,T(d,0,30))
                if b and c and q and s is not None and (int(b>q)+int(s)): add("仲値(10 分、売り)",d,p,b,c,False)
        if wd==0:
            for p in ("EURJPY","AUDJPY"):
                b,c=at(p,T(d,0)-dt.timedelta(hours=2),6),last(p,d)
                if b and c: add("月曜 07:00 の円クロス(23 時間、買い)",d,p,b,c,True)
        if wd in (0,1,2,4) and d.month in (1,4,5,7,8,9,10,11):
            b,c=at("EURGBP",T(d,14)),last("EURGBP",d)
            if b and c: add("EURGBP 23:00(7 時間、売り)",d,"EURGBP",b,c,False)
        if wd<4:
            b,c,q=at("AUDJPY",T(d,17)),last("AUDJPY",d),at("AUDJPY",T(d,13))
            if b and c and q and b<q: add("AUDJPY 02:00 下げた日(4 時間、買い)",d,"AUDJPY",b,c,True)
            c=last("USDJPY",d)
            for h_,nm in ((15,"00:00(6 時間)"),(17,"02:00(4 時間)"),(20,"05:00(1 時間)")):
                b,q=at("USDJPY",T(d,h_)),at("USDJPY",T(d,h_-4))
                if b and q and c and b<q: add("USDJPY "+nm+" 下げた日、買い",d,"USDJPY",b,c,True)
        if wd in (1,2,3):
            t1=T(d,21)-dt.timedelta(hours=22); t0=t1-dt.timedelta(hours=4); p_,q_,j=at("EURAUD",t1),at("EURAUD",t0),last("EURAUD",d); a1,a0=at("AUDUSD",t1),at("AUDUSD",t0)
            if p_ and q_ and j and a1 and a0 and p_>q_ and a1<a0: add("EURAUD 08:00(22 時間、売り)",d,"EURAUD",p_,j,False)
        lastd=dt.date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
        while lastd.weekday()>=5: lastd-=dt.timedelta(days=1)
        if d==lastd:
            prev=[x for x in sd_ if x<d and (x.year,x.month)==(d.year,d.month)]; pm=[x for x in sd_ if x<dt.date(d.year,d.month,1)]
            if prev and pm:
                x=spx[prev[-1]]/spx[pm[-1]]-1; fx=fixt(d)
                for p in ("EURUSD","GBPUSD","AUDUSD"):
                    b,c,e=at(p,fx-dt.timedelta(hours=1)),at(p,fx),at(p,fx+dt.timedelta(hours=1))
                    if b and c and x>0: add("月末の直前 3 通貨(1 時間、買い)",d,p,b,c,True)
                    if c and e and x>0.025: add("月末の直後(1 時間)",d,p,c,e,False)
                b,c,e=at("USDCHF",fx-dt.timedelta(hours=1)),at("USDCHF",fx),at("USDCHF",fx+dt.timedelta(hours=1))
                if b and c and x!=0: add("月末 USDCHF(1 時間)",d,"USDCHF",b,c,x<0)
                if c and e and x>0.025: add("月末の直後(1 時間)",d,"USDCHF",c,e,True)
                c,e=at("USDJPY",fx),at("USDJPY",fx+dt.timedelta(hours=1))
                if c and e and x>0.025: add("月末の直後(1 時間)",d,"USDJPY",c,e,True)
    d+=dt.timedelta(days=1)

d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        for p,hs in (("EURJPY",(15,17)),("GBPJPY",(15,17)),("AUDJPY",(15,))):
            c=last(p,d)
            for h_ in hs:
                b,q=at(p,T(d,h_)),at(p,T(d,h_-4))
                if b and q and c and b<q: add("夜の %s %02d:00"%(p,(h_+9)%24),d,p,b,c,True)
    d+=dt.timedelta(days=1)

import math
cl=[]; d=dt.date(2011,12,1)
d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<5:
        c=last("USDJPY",d)
        if c: cl.append((d,c))
    d+=dt.timedelta(days=1)
dates=[x for x,_ in cl]; ar=[0.0]+[abs(math.log(cl[i][1]/cl[i-1][1])) for i in range(1,len(cl))]
import bisect
def state(day):
    """day より前の日足だけで (20 日の荒さの順位, 前日の動きの順位) を 0・1・2 で返す。"""
    i=bisect.bisect_left(dates,day)          # dates[i-1] が直前の営業日
    if i<140: return None
    v20=[sum(ar[k-19:k+1])/20 for k in range(max(20,i-500),i)]; cur=v20[-1]; r1=sum(x<=cur for x in v20)/len(v20)
    pv=ar[max(1,i-500):i]; r2=sum(x<=pv[-1] for x in pv)/len(pv)
    t=lambda r:0 if r<1/3 else 2 if r>2/3 else 1
    return t(r1),t(r2)
GR={"仲値の売り":(["仲値(10 分、売り)"],0.5405),"夜の USDJPY 3 本":([g for g in G if g.startswith("USDJPY ")],0.5128),"AUDJPY 02:00":(["AUDJPY 02:00 下げた日(4 時間、買い)"],0.5128),
    "夜の EURJPY・GBPJPY":([g for g in G if g.startswith("夜の EURJPY") or g.startswith("夜の GBPJPY")],0.5128),"EURAUD 08:00":(["EURAUD 08:00(22 時間、売り)"],0.5128),"月曜 07:00 の円クロス":(["月曜 07:00 の円クロス(23 時間、買い)"],0.5128)}
NM=("小","中","大")
for gi,(gn,(gs,be)) in enumerate(GR.items()):
    T_=[(day,pips>0) for g in gs for (day,pips,cost) in G[g]]; S_=[(day,w,state(day)) for day,w in T_]; S_=[x for x in S_ if x[2]]
    print("== %s(損益分岐 %.1f%%、全体 %.1f%%、%d 回)"%(gn,100*be,100*sum(w for _,w,_ in S_)/len(S_),len(S_)))
    for vi,vn in ((0,"20 日の荒さ"),(1,"前日の動き")):
        for k in range(3):
            a=[(day,w) for day,w,st in S_ if st[vi]==k]; b=[(day,w) for day,w,st in S_ if st[vi]!=k]
            h1=[w for day,w in a if day.year<2020]; h2=[w for day,w in a if day.year>=2020]; pa=sum(w for _,w in a)/len(a); pb=sum(w for _,w in b)/len(b); pp=(sum(w for _,w in a)+sum(w for _,w in b))/(len(a)+len(b))
            z=(pa-pb)/math.sqrt(pp*(1-pp)*(1/len(a)+1/len(b))); r1,r2=sum(h1)/max(1,len(h1)),sum(h2)/max(1,len(h2)); hit=r1<be and r2<be and z<=-2.5
            print("  %s %s: %.1f%%(前半 %.1f%% n%d / 後半 %.1f%% n%d)| それ以外 %.1f%% | 差の z %+.1f %s"%(vn,NM[k],100*pa,100*r1,len(h1),100*r2,len(h2),100*pb,z,"← 見送りの基準を通過" if hit else ""))

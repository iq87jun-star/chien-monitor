"""Q190 の続き: 通常の FX で成り立つ脚をまとめて持ち、15 年の最大の落ち込みを 50 万円にそろえたときの年の利益。q126_15y_portfolio.py の前半(読み込みと関数)を再利用。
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
YEN=lambda p:100.0 if p.endswith("JPY") else 150.0      # 1 万通貨で 1 pip の円(対ドルの通貨は 1 ドル 150 円で換算)
def series(groups):
    dd=collections.defaultdict(float)
    for g in groups:
        for (day,pips,cost),p in zip(G[g],PAIR[g]): dd[day]+=(pips-cost)*YEN(p)
    return dd
PAIR=PAIRS_

NIGHT=[g for g in G if g.startswith("夜の ")]+["USDJPY 00:00(6 時間) 下げた日、買い","USDJPY 02:00(4 時間) 下げた日、買い","AUDJPY 02:00 下げた日(4 時間、買い)"]
NK=["仲値(10 分、売り)"]; ME=["月末の直前 3 通貨(1 時間、買い)","月末の直後(1 時間)"]
def rep(nm,groups,mult=None):
    dd=collections.defaultdict(float)
    for g in groups:
        k=(mult or {}).get(g,1.0)
        for (day,pips,cost),p in zip(G[g],PAIR[g]): dd[day]+=k*(pips-cost)*YEN(p)
    ds=sorted(dd); x=np.array([dd[d] for d in ds]); c=np.cumsum(x); mdd=float((np.maximum.accumulate(np.maximum(c,0))-c).max()); yrs=14.65; h=np.array([d.year<2020 for d in ds])
    mon=collections.defaultdict(float)
    for d_,v in zip(ds,x): mon[(d_.year,d_.month)]+=v
    k=50e4/mdd
    print("%-34s 1 万通貨ずつ: 年 %+6.1f 万円(前半 %+5.1f / 後半 %+5.1f)、最大 DD %5.1f 万円 | DD 50 万円にそろえる: 1 本 %.1f 万通貨、年 %+6.0f 万円(前半 %+5.0f / 後半 %+5.0f)、最悪の月 %+5.0f 万円、負けの月 %2.0f%%"%(nm,x.sum()/yrs/1e4,x[h].sum()/8/1e4,x[~h].sum()/6.65/1e4,mdd/1e4,k,k*x.sum()/yrs/1e4,k*x[h].sum()/8/1e4,k*x[~h].sum()/6.65/1e4,k*min(mon.values())/1e4,100*sum(v<0 for v in mon.values())/len(mon)))
rep("A 夜の円 8 本",NIGHT); rep("B 仲値 5 本だけ",NK); rep("C 月末(直前 3 + 直後 5)だけ",ME); rep("D 夜の円 + 仲値",NIGHT+NK); rep("E 夜の円 + 仲値 + 月末",NIGHT+NK+ME)
rep("F 夜の円 + 仲値 ×2 + 月末 ×2",NIGHT+NK+ME,{NK[0]:2.0,ME[0]:2.0,ME[1]:2.0}); rep("G 仲値の費用を 2 倍に見た E",NIGHT+NK+ME,{})
# G: 仲値の費用を 2 倍(pips から費用をもう 1 回引く)
dd=collections.defaultdict(float)
for g in NIGHT+NK+ME:
    for (day,pips,cost),p in zip(G[g],PAIR[g]): dd[day]+=(pips-cost*(2 if g in NK else 1))*YEN(p)
ds=sorted(dd); x=np.array([dd[d] for d in ds]); c=np.cumsum(x); mdd=float((np.maximum.accumulate(np.maximum(c,0))-c).max()); k=50e4/mdd
print("G(仲値の費用 2 倍): 年 %+.1f 万円 / 最大 DD %.1f 万円 → DD 50 万円で 年 %+.0f 万円(1 本 %.1f 万通貨)"%(x.sum()/14.65/1e4,mdd/1e4,k*x.sum()/14.65/1e4,k))

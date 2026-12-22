"""Q190: theoption の本番・お試しの脚を、同じ条件・同じ時刻で「値幅(pip)」として数える(通常の FX で成り立つか)。q126_15y_portfolio.py の前半(読み込みと関数)を再利用。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q125_legs_15y.py"),encoding="utf-8").read(); exec(src[:src.index("R=collections.defaultdict(list)")])
import numpy as np
T=lambda d,h,m=0: dt.datetime(d.year,d.month,d.day,h,m); COST={"USDJPY":0.3,"EURUSD":0.3,"AUDUSD":0.5,"EURJPY":0.6,"AUDJPY":0.7,"GBPUSD":0.8,"EURGBP":0.8,"GBPJPY":1.0,"USDCHF":1.0,"CHFJPY":1.5,"CADJPY":1.5,"EURAUD":1.5}
G=collections.defaultdict(list)
def add(g,d,p,b,c,long_):
    pip=0.01 if p.endswith("JPY") else 0.0001; G[g].append((d,((c-b) if long_ else (b-c))/pip,COST[p]))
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
print("脚の群 | 回数(年)| 勝率 | 平均の値幅 pip(前半 / 後半)| 費用を引いた平均(前半 / 後半)| 全期間 t(日ごと)| 勝ち / 負けの平均 pip | 判定")
for g,R in G.items():
    x=np.array([r[1] for r in R]); n_=np.array([r[1]-r[2] for r in R]); y=np.array([r[0].year for r in R]); h=y<2020
    dd=collections.defaultdict(float)
    for r in R: dd[r[0]]+=r[1]-r[2]
    v=np.array(list(dd.values())); t=v.mean()/(v.std()/np.sqrt(len(v))) if len(v)>5 else 0
    a,b=n_[h].mean(),n_[~h].mean(); verdict="通常の FX でも成り立つ" if a>0 and b>0 and t>=3.0 else "二択でしか成り立たない" if n_.mean()<=0 else "不確か"
    print("%s | %d(%.0f)| %.1f%% | %+.2f(%+.2f / %+.2f)| %+.2f(%+.2f / %+.2f)| %.1f | %+.1f / %+.1f | %s"%(g,len(x),len(x)/14.65,100*(x>0).mean(),x.mean(),x[h].mean(),x[~h].mean(),n_.mean(),a,b,t,x[x>0].mean(),x[x<=0].mean(),verdict))

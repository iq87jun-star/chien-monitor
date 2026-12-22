"""Q188: 夜の円の戻り(直前 4 時間に下げた → 買い)を、二択ではなく通常の FX(値幅が損益)で持った場合の期待値。
本物の値(15 分きざみ、買値・売値つき)。建て = JST 00:00・02:00・05:00、決済 = 05:45 JST(NY の引けの 15 分前)。火〜金。
出すもの: 中値どうしの平均の値幅(pip)、勝率、売買の費用(往復)を 0.3・0.6・1.0 pip と置いた場合の平均と t 値、配信元の実際の買値・売値で計算した場合。
使い方: python3 -I q188_spot_fx_expectancy.py <15 分きざみのフォルダ>
"""
import sys,os,datetime as dt,numpy as np
Q=sys.argv[1]; T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900)
def load(p):
    z=np.load(os.path.join(Q,p+".npz")); sp=z["ask"]-z["bid"]; lim=3*np.nanmedian(sp[np.arange(N)%4==0]); ok=sp<=lim
    return np.where(ok,z["bid"],np.nan),np.where(ok,z["ask"],np.nan)
def stats(x): x=np.array(x); return (x.mean(),x.mean()/(x.std()/np.sqrt(len(x))),len(x)) if len(x)>30 else (float("nan"),float("nan"),len(x))
print("通貨 建て | 回数 | 勝率 | 中値の平均 pip(前半 / 後半)| 費用 0.3 / 0.6 / 1.0 pip を引いた平均(t 値)| 実際の買値・売値で(前半 / 後半、t 値)| 勝ちの平均 / 負けの平均 pip")
tot={}
for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY"):
    bid,ask=load(p); mid=(bid+ask)/2
    for h,uh in ((0,15),(2,17),(5,20)):
        R=[]
        for d in range(1,N//96-1):
            day=(T0+dt.timedelta(days=d)).date()
            if (day+dt.timedelta(days=1)).weekday() not in (1,2,3,4): continue
            i=d*96+uh*4; x=d*96+20*4+3                                   # 決済 = 20:45 UTC
            if x<=i or any(np.isnan(v) for v in (mid[i],mid[i-16],mid[x])) or not mid[i]<mid[i-16]: continue
            R.append((day,100*(mid[x]-mid[i]),100*(bid[x]-ask[i])))
        g=np.array([r[1] for r in R]); a=np.array([r[2] for r in R]); y=np.array([r[0].year for r in R]); h1=y<2020
        m1,_,_=stats(g[h1]); m2,_,_=stats(g[~h1]); c=[stats(g-k) for k in (0.3,0.6,1.0)]; a1=stats(a[h1]); a2=stats(a[~h1]); aa=stats(a)
        print("%s %02d:00 | %d | %.1f%% | %+.2f(%+.2f / %+.2f)| %s | %+.2f / %+.2f(全体 %+.2f、t %.1f)| %+.1f / %+.1f"%(p,h,len(g),100*(g>0).mean(),g.mean(),m1,m2," ".join("%+.2f(t %.1f)"%(v[0],v[1]) for v in c),a1[0],a2[0],aa[0],aa[1],g[g>0].mean(),g[g<=0].mean()))
        tot[(p,h)]=R
print("== まとめて持った場合(1 本 = 1 万通貨、1 pip = 100 円。費用 0.6 pip)")
days={}
for (p,h),R in tot.items():
    for day,gm,ga in R: days[day]=days.get(day,0)+(gm-0.6)*100
ds=sorted(days); x=np.array([days[d] for d in ds]); yr=(ds[-1]-ds[0]).days/365.25; c=np.cumsum(x); dd=(np.maximum.accumulate(np.maximum(c,0))-c).max()
for nm,m in (("前半",np.array([d.year<2020 for d in ds])),("後半",np.array([d.year>=2020 for d in ds]))):
    cc=np.cumsum(x[m]); print(nm,"年の損益 %+.0f 円、最大の落ち込み %.0f 円、夜の数 %d"%(x[m].sum()/(8 if nm=="前半" else 6.93),(np.maximum.accumulate(np.maximum(cc,0))-cc).max(),m.sum()))
print("15 年 年の損益 %+.0f 円、最大の落ち込み %.0f 円、利益÷落ち込み %.2f"%(x.sum()/yr,dd,x.sum()/yr/dd))

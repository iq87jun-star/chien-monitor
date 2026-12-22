"""Q196: 30 年債の入札の日の 12:30 → 15:00 JST の買いが、ほかの通貨でも同じ向きに出るか(隣の確認)。
使い方: python3 -I q196_jgb30_other_pairs.py <15 分きざみのフォルダ> <calendars のフォルダ>
"""
import sys,os,json,datetime as dt,numpy as np
Q,C=sys.argv[1],sys.argv[2]; T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900); ND=N//96
days=[(T0+dt.timedelta(days=i)).date() for i in range(ND)]; DI={d:i for i,d in enumerate(days)}; wk=[d for d in days if d.weekday()<5]
J=json.load(open(os.path.join(C,"jgb_auction_dates.json"),encoding="utf-8")); D=lambda xs:{dt.date.fromisoformat(x) for x in xs}
a30=D(J["30年債"]); sl=D(J["20年債"])|D(J["30年債"])|D(J["40年債"]); allauc=set().union(*[D(v) for v in J.values()]); none=[d for d in wk if d not in allauc]
print("通貨 | 30 年債の日: 前半 → 後半(回数、値幅 pip)| 超長期まとめ | 入札の無い平日 | 30 年債の日 − 無い日(前半 / 後半)")
for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY","NZDJPY","CADJPY","CHFJPY","EURUSD","GBPUSD","AUDUSD"):
    f=os.path.join(Q,p+".npz")
    if not os.path.exists(f): print(p,"値が無い"); continue
    z=np.load(f); sp=z["ask"]-z["bid"]; lim=3*np.nanmedian(sp[np.arange(N)%4==0]); m=np.where(sp<=lim,(z["bid"]+z["ask"])/2,np.nan); dg=3 if p.endswith("JPY") else 5; pip=0.01 if p.endswith("JPY") else 0.0001
    def st(ds):
        o=[]
        for h in (0,1):
            w=[];v=[]
            for d in ds:
                if d not in DI or int(d.year>=2020)!=h: continue
                s=DI[d]*96+14; x=DI[d]*96+24
                if np.isnan(m[s]) or np.isnan(m[x]): continue
                w.append(round(m[x],dg)>round(m[s],dg)); v.append((m[x]-m[s])/pip)
            o.append((100*np.mean(w),len(w),np.mean(v)))
        return o
    a,b,c=st(sorted(a30)),st(sorted(sl)),st(none)
    print("%s | %.1f%% → %.1f%%(%d / %d、%+.1f / %+.1f)| %.1f%% → %.1f%% | %.1f%% → %.1f%% | %+.1f / %+.1f"%(p,a[0][0],a[1][0],a[0][1],a[1][1],a[0][2],a[1][2],b[0][0],b[1][0],c[0][0],c[1][0],a[0][0]-c[0][0],a[1][0]-c[1][0]))

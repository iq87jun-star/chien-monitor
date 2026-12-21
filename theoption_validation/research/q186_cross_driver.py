"""Q186: 夜の EURJPY・GBPJPY の「下げの主因」(円高か、相手の通貨安か)で勝率が違うか。
使い方: python3 -I q186_cross_driver.py <15 分きざみのフォルダ(build_q15_cache.py の出力)>
"""
import sys,os,datetime as dt,collections,numpy as np
Q=sys.argv[1]; T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900)
def load(p):
    z_=np.load(os.path.join(Q,p+".npz")); sp=z_["ask"]-z_["bid"]; m=(z_["ask"]+z_["bid"])/2; lim=3*np.nanmedian(sp[np.arange(N)%4==0]); m=m.copy(); m[sp>lim]=np.nan
    j=m[84::96].copy(); m59=(z_["a59"]+z_["b59"])/2; n=min(len(j),len(m59)); j[:n]=np.where(np.isnan(j[:n]),m59[:n],j[:n]); return np.round(m,3),np.round(j,3)
U,_=load("USDJPY"); rows=[]
for p in ("EURJPY","GBPJPY"):
    r,j=load(p)
    for d in range(1,len(j)-1):
        day=(T0+dt.timedelta(days=d)).date()
        if (day+dt.timedelta(days=1)).weekday() not in (1,2,3,4): continue          # 建てる JST の日が火〜金(00:00〜05:00 JST = UTC の前日 15〜20 時)
        for h,uh in ((0,15),(2,17),(5,20)):
            i=d*96+uh*4
            if np.isnan(r[i]) or np.isnan(r[i-16]) or np.isnan(j[d]) or not r[i]<r[i-16] or np.isnan(U[i]) or np.isnan(U[i-16]): continue
            rows.append((p,h,day,bool(U[i]<U[i-16]),bool(j[d]>r[i])))
def f(w): return "%.1f%%(n%d)"%(100*np.mean(w),len(w)) if len(w) else "-"
def show(nm,R):
    o=[]
    for lo,hi in ((2012,2020),(2020,2027)):
        a=[x[4] for x in R if lo<=x[2].year<hi and x[3]]; b=[x[4] for x in R if lo<=x[2].year<hi and not x[3]]; o.append((a,b))
    da=collections.defaultdict(list); db=collections.defaultdict(list)
    for x in R: (da if x[3] else db)[x[2]].append(x[4])
    A=[np.mean(v) for v in da.values()]; B=[np.mean(v) for v in db.values()]; zz=(np.mean(A)-np.mean(B))/np.sqrt(np.var(A)/len(A)+np.var(B)/len(B))
    d1=100*(np.mean(o[0][0])-np.mean(o[0][1])); d2=100*(np.mean(o[1][0])-np.mean(o[1][1]))
    print("%-18s 円高が主因 %s → %s | 通貨安が主因 %s → %s | 差 %+.1f → %+.1f pt | 日単位の z %.2f"%(nm,f(o[0][0]),f(o[1][0]),f(o[0][1]),f(o[1][1]),d1,d2,zz)); return d1,d2,zz
d1,d2,zz=show("2 通貨 × 3 時刻",rows)
print("判定:","強弱の候補" if ((d1>=4 and d2>=4) or (d1<=-4 and d2<=-4)) and abs(zz)>=2.5 else "同額のまま")
for p in ("EURJPY","GBPJPY"): show(p,[x for x in rows if x[0]==p])
for h in (0,2,5): show("%02d:00"%h,[x for x in rows if x[1]==h])

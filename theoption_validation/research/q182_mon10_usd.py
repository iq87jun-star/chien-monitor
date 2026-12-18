"""Q182: 月曜 10:00 JST は「ドル安」か(USDJPY・EURUSD・GBPUSD・USDCHF の 90 分)。
使い方: python3 -I q181_mon10_aud.py <to_live.py のある場所> <キャッシュ json(q174 と同じ)>
"""
import sys,json,datetime as dt,numpy as np
X=json.load(open(sys.argv[1])); T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900)
def arr(p):
    m=np.full(N,np.nan); sp=np.full(N,np.nan)
    for k,v in X[p].items():
        if k[-2:] not in ("00","15","30","45"): continue
        i=int((dt.datetime.strptime(k,"%Y%m%d%H%M")-T0).total_seconds()//900)
        if 0<=i<N: m[i]=(v[0]+v[1])/2; sp[i]=v[1]-v[0]
    hour=(np.arange(N)%96)//4; lim=3*np.nanmedian(sp[(np.arange(N)%4==0)]); m[sp>lim]=np.nan; return m
D={p:arr(p) for p in X}
S={"AUDJPY":D["AUDUSD"]*D["USDJPY"],"CHFJPY":D["USDJPY"]/D["USDCHF"],"EURGBP":D["EURUSD"]/D["GBPUSD"],"EURAUD":D["EURUSD"]/D["AUDUSD"],"GBPAUD":D["GBPUSD"]/D["AUDUSD"],"EURCHF":D["EURUSD"]*D["USDCHF"],"GBPCHF":D["GBPUSD"]*D["USDCHF"],"AUDCHF":D["AUDUSD"]*D["USDCHF"]}
D.update(S); idx=np.arange(N); slot=idx%96; day=idx//96; wd=(day%7)                      # T0 は月曜 00:00 UTC。wd = UTC の曜日
tod=slot*15; jslot=(slot+36)%96; jwd=(wd+((slot+36)//96))%7; year=np.array([(T0+dt.timedelta(days=int(d))).year for d in range(N//96+1)])[day]
H1=year<2020; H2=~H1; L3=np.array([(T0+dt.timedelta(days=int(d)))>=dt.datetime(2023,12,5) for d in range(N//96+1)])[day]
halt=lambda t:(t>=21*60+45)&(t<=23*60)

sys.path.insert(0,sys.argv[2]); import to_live as L
s10=(10*4-36)%96                                    # 10:00 JST = 01:00 UTC
base=(slot==s10)&(wd==0)
dates=np.array([(T0+dt.timedelta(days=int(d))).date() for d in range(N//96+1)],dtype=object)
hol=np.array([L.is_jp_holiday(x) if hasattr(L,"is_jp_holiday") else False for x in dates])[day]
def wl(p,du,mask):
    dg=3 if p.endswith("JPY") else 5; r=np.round(D[p],dg); k=du//15; e=np.full(N,np.nan); e[:-k]=r[k:]; ok=mask&~np.isnan(r)&~np.isnan(e); return (e>r)[ok],ok
def f(w): return "%.1f%%(n%d)"%(100*w.mean(),len(w)) if len(w) else "-"
zz=lambda w:(w.mean()-0.5)/np.sqrt(0.25/len(w)) if len(w) else 0

def wl2(p,du,mask,high):
    dg=3 if p.endswith("JPY") else 5; r=np.round(D[p],dg); k=du//15; e=np.full(N,np.nan); e[:-k]=r[k:]; ok=mask&~np.isnan(r)&~np.isnan(e); return ((e>r) if high else (e<r))[ok],ok
for p,high in (("USDJPY",False),("EURUSD",True),("GBPUSD",True),("USDCHF",False),("AUDUSD",True)):
    w,ok=wl2(p,90,base,high); w2,ok2=wl2(p,90,(slot==s10)&(wd>=1)&(wd<=4),high)
    print(p,"HIGH" if high else "LOW","月曜: 前半",f(w[H1[ok]]),"後半",f(w[H2[ok]]),"z %.2f"%zz(w),"| 火〜金: 前半",f(w2[H1[ok2]]),"後半",f(w2[H2[ok2]]))

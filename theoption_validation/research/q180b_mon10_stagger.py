"""Q180 の続き: 月曜 10:00 の豪ドルで、建てる時刻をずらす・分ける効果。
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

PAY=0.82; mon=(wd==0)
def legd(p,start,end=None,du=None):
    """月曜の start(JST 'HH:MM')建て。end(JST の判定時刻)か du(分)のどちらか。{日: 勝ち}"""
    h,m=map(int,start.split(":")); s_=((h*4+m//15)-36)%96; k=du//15 if du else ((int(end[:2])*4+int(end[3:])//15)-(h*4+m//15))
    r=np.round(D[p],5); e=np.full(N,np.nan); e[:-k]=r[k:]; ok=(slot==s_)&mon&~np.isnan(r)&~np.isnan(e); return {int(d):bool(x) for d,x in zip(day[ok],(e>r)[ok])}
yr=lambda d:(T0+dt.timedelta(days=d)).year
def wr(g): a=[x for d,x in g.items() if yr(d)<2020]; b=[x for d,x in g.items() if yr(d)>=2020]; return "%.0f→%.0f"%(100*np.mean(a),100*np.mean(b))
ST=["09:30","09:45","10:00","10:15","10:30","10:45","11:00"]
for p in ("AUDUSD","AUDCHF"):
    print("==",p,"月曜 HIGH、建てる時刻ごとの勝率(前半→後半)")
    for nm,kw in (("長さ 90 分",dict(du=90)),("長さ 180 分",dict(du=180)),("判定 11:30 で固定",dict(end="11:30")),("判定 13:00 で固定",dict(end="13:00"))):
        print("  %-12s"%nm," ".join("%s %s"%(s_,wr(legd(p,s_,**kw))) for s_ in ST if not (kw.get("end") and s_>=kw["end"])))
def pf(legs):
    out=[]
    for lo,hi in ((2012,2020),(2020,2027)):
        days=sorted({d for g in legs for d in g if lo<=yr(d)<hi}); cum=pk=dd=0; w=1/len(legs)
        for d in days:
            cum+=sum(w*(PAY if g[d] else -1) for g in legs if d in g); pk=max(pk,cum); dd=max(dd,pk-cum)
        out.append((cum/(hi-lo if hi<2027 else 6.93),dd))
    return "年の利益 %.1f → %.1f | DD %.1f → %.1f | 利益÷DD %.2f → %.2f"%(out[0][0],out[1][0],out[0][1],out[1][1],out[0][0]/out[0][1],out[1][0]/out[1][1])
print("== 分ける効果(1 回の予算 = 1 を本数で等分)")
A=lambda s_,du=90:legd("AUDUSD",s_,du=du); C=lambda s_,du=180:legd("AUDCHF",s_,du=du)
for nm,L_ in (("AUDUSD 10:00 の 1 本(90 分)",[A("10:00")]),("AUDUSD 09:45・10:00・10:15 の 3 本",[A("09:45"),A("10:00"),A("10:15")]),("AUDUSD 10:00 の 30・90・180 分の 3 本(判定をずらす)",[A("10:00",30),A("10:00",90),A("10:00",180)]),
 ("AUDCHF 10:00 の 1 本(180 分)",[C("10:00")]),("AUDCHF 09:45・10:00・10:15 の 3 本",[C("09:45"),C("10:00"),C("10:15")]),("AUDCHF 10:00 の 30・120・180 分の 3 本(判定をずらす)",[C("10:00",30),C("10:00",120),C("10:00",180)]),
 ("AUDUSD 90 分 + AUDCHF 180 分(10:00)",[A("10:00"),C("10:00")]),("2 通貨 × 判定 3 つずつの 6 本",[A("10:00",30),A("10:00",90),A("10:00",180),C("10:00",30),C("10:00",120),C("10:00",180)])):
    print("  %-46s"%nm,pf(L_))

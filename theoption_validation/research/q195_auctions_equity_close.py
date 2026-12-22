"""Q195: 国債の入札(日本・米国 30 年)、日銀の国債買い入れ、日経平均の引けの後の為替。日程は research/calendars/ の公式の資料から。
使い方: python3 -I q195_auctions_equity_close.py <15 分きざみのフォルダ> <to_live.py のあるフォルダ> <calendars のフォルダ>
"""
import sys,os,math,calendar,datetime as dt,numpy as np
Q=sys.argv[1]; sys.path.insert(0,sys.argv[2]); import to_live as L
T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900); ND=N//96
days=[(T0+dt.timedelta(days=i)).date() for i in range(ND)]; DI={d:i for i,d in enumerate(days)}
def load(p):
    z=np.load(os.path.join(Q,p+".npz")); sp=z["ask"]-z["bid"]; lim=3*np.nanmedian(sp[np.arange(N)%4==0]); return np.where(sp<=lim,(z["bid"]+z["ask"])/2,np.nan)
MID={p:load(p) for p in ("USDJPY","EURJPY","AUDJPY","EURUSD","GBPUSD","AUDUSD")}
def us_dst(d):
    a=[dt.date(d.year,3,x) for x in range(1,15) if dt.date(d.year,3,x).weekday()==6][1]; b=[dt.date(d.year,11,x) for x in range(1,8) if dt.date(d.year,11,x).weekday()==6][0]; return a<=d<b
be_of=lambda n:0.5405 if n<=1 else 0.5263 if n<=4 else 0.5128
res=[]
def cell(group,name,pair,dates,a,b,side):
    """dates の各日(UTC)の 00:00 から a 本目 → b 本目。side = 'buy' / 'sell' / 関数(日, 建値) → 'buy'・'sell'・None。"""
    m=MID[pair]; dg=3 if pair.endswith("JPY") else 5; o=[[0,0],[0,0]]
    for d in dates:
        if d not in DI: continue
        s=DI[d]*96+(a(d) if callable(a) else a); x=DI[d]*96+(b(d) if callable(b) else b)
        if s<0 or x>=N or np.isnan(m[s]) or np.isnan(m[x]): continue
        sd=side(d,m,s) if callable(side) else side
        if sd is None: continue
        w=round(m[x],dg)>round(m[s],dg) if sd=="buy" else round(m[x],dg)<round(m[s],dg); k=int(d.year>=2020); o[k][0]+=1; o[k][1]+=int(w)
    (n1,k1),(n2,k2)=o; ln=(b(dates[0]) if callable(b) else b)-(a(dates[0]) if callable(a) else a); be=be_of(ln)
    if n1<60 or n2<50: res.append((group,name,pair,n1,n2,None)); return
    zf=lambda n,k:(k/n-be)/math.sqrt(be*(1-be)/n); res.append((group,name,pair,n1,n2,(k1/n1,zf(n1,k1),k2/n2,zf(n2,k2),be)))

import json
C=sys.argv[3]; D=lambda xs:[dt.date.fromisoformat(x) for x in xs]
J=json.load(open(os.path.join(C,"jgb_auction_dates.json"),encoding="utf-8")); sets={"10 年債":D(J["10年債"]),"20 年債":D(J["20年債"]),"30 年債":D(J["30年債"]),"5 年債":D(J["5年債"]),"2 年債":D(J["2年債"]),"超長期(20〜40 年)":sorted(set(D(J["20年債"])+D(J["30年債"])+D(J["40年債"])))}
for nm,ds in sets.items():
    for wn,a,b in (("12:30 → 13:30",14,18),("12:30 → 15:00",14,24)):
        for sd in ("buy","sell"): cell("(1) 日本の国債の入札",nm+" "+wn+" "+sd,"USDJPY",ds,a,b,sd)
B=D(json.load(open(os.path.join(C,"boj_jgb_ope_dates.json"))))
for wn,a,b in (("10:15 → 11:15",5,9),("10:15 → 12:00",5,12),("12:00 → 13:00",12,16)):
    for sd in ("buy","sell"): cell("(2) 日銀の国債買い入れの日",wn+" "+sd,"USDJPY",B,a,b,sd)
U=D(json.load(open(os.path.join(C,"ust30_auction_dates.json")))["30-Year"]); cs=lambda d:(17 if us_dst(d) else 18)*4
for wn,a,b in (("前 60 分",lambda d:cs(d)-4,cs),("後 60 分",cs,lambda d:cs(d)+4),("後〜引けの前",cs,lambda d:83)):
    for sd in ("buy","sell"): cell("(3) 米国の 30 年債の入札",wn+" "+sd,"USDJPY",U,a,b,sd)
def first15(mode):
    def f(d,m,s):
        if np.isnan(m[s-1]) or m[s]==m[s-1]: return None
        up=m[s]>m[s-1]; return ("buy" if up else "sell") if mode=="付く" else ("sell" if up else "buy")
    return f
for mode in ("付く","逆らう"): cell("(3) 米国の 30 年債の入札","結果の直後 15 分の動きに"+mode+" → その後 60 分","USDJPY",U,lambda d:cs(d)+1,lambda d:cs(d)+5,first15(mode))
NK=json.load(open(os.path.join(C,"n225_daily.json"))); ret={}
for i in range(1,len(NK)): ret[dt.date.fromisoformat(NK[i][0])]=NK[i][2]/NK[i-1][2]-1
def nk(mode,big):
    def f(d,m,s):
        r=ret.get(d)
        if r is None or r==0 or (big and abs(r)<0.01): return None
        return ("buy" if r>0 else "sell") if mode=="付く" else ("sell" if r>0 else "buy")
    return f
for p in ("USDJPY","EURJPY","AUDJPY"):
    for wn,a,b in (("15:30 → 16:30",26,30),("15:30 → 18:30",26,38)):
        for mode in ("付く","逆らう"):
            for big in (False,True): cell("(4) 日経平均の引けの後",wn+" 日経の向きに"+mode+(" (1% 以上動いた日)" if big else " (全部の日)"),p,sorted(ret),a,b,nk(mode,big))
ok=[r for r in res if r[5] and r[5][1]>=3.0 and r[5][3]>=2.0]
print("セル",len(res),"うち回数が足りる",sum(1 for r in res if r[5]),"通過",len(ok))
f=lambda r:"  %s | %s %s | %.1f%%(z %+.1f, n%d)→ %.1f%%(z %+.1f, n%d)| 分岐 %.1f%%"%(r[0],r[2],r[1],100*r[5][0],r[5][1],r[3],100*r[5][2],r[5][3],r[4],100*r[5][4])
print("== 通過"); [print(f(r)) for r in ok]
print("== 群ごとの上位 3(2 つの期間の z の小さいほうの順)")
for g in dict.fromkeys(r[0] for r in res):
    c=[r for r in res if r[0]==g and r[5]]; print(g,"セル",len([r for r in res if r[0]==g]),"回数が足りる",len(c)); [print(f(r)) for r in sorted(c,key=lambda r:-min(r[5][1],r[5][3]))[:3]]

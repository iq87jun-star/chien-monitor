"""Q194: 決まった日・時刻に事情のある売買が出る場面(期末、清算日・先物の期日、節目への引き寄せ、米国債の利払い日、連休の前の仲値)を 1 回にまとめて見る。
使い方: python3 -I q194_forced_flows.py <15 分きざみのフォルダ> <to_live.py のあるフォルダ>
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
wk=[d for d in days if d.weekday()<5]
def last5(y,m):
    x=[d for d in wk if (d.year,d.month)==(y,m)]; return x[-5:]
# (1) 期末
for nm,ms in (("3 月末",(3,)),("9 月末",(9,)),("12 月末",(12,)),("3・9・12 月末",(3,9,12))):
    ds=[d for y in range(2012,2027) for m in ms for d in last5(y,m)]
    for p in ("USDJPY","EURJPY","AUDJPY"):
        for wn,a,b in (("東京の日中",0,24),("丸 1 日",-12,83)):
            for sd in ("buy","sell"): cell("(1) 期末の最後の 5 営業日",nm+" "+wn+" "+sd,p,ds,a,b,sd)
# (2) 清算日・先物の期日
nth=lambda y,m,wd,n:[d for d in wk if (d.year,d.month)==(y,m) and d.weekday()==wd][n-1:n]
sq=[d for y in range(2012,2027) for m in range(1,13) for d in nth(y,m,4,2)]
for p in ("USDJPY","EURJPY","AUDJPY"):
    for wn,a,b in (("06:00〜09:00",-12,0),("09:00〜15:00",0,24)):
        for sd in ("buy","sell"): cell("(2) 日経平均の清算日",wn+" "+sd,p,sq,a,b,sd)
imm=[x for y in range(2012,2027) for m in (3,6,9,12) for d in nth(y,m,2,3) for x in (d-dt.timedelta(days=2),d-dt.timedelta(days=1))]
for p in ("USDJPY","EURUSD","GBPUSD","AUDUSD"):
    for sd in ("buy","sell"): cell("(2) 通貨先物の期日の前の月・火","丸 1 日 "+sd,p,imm,-12,83,sd)
# (3) 節目への引き寄せ
def toward(grid,pip):
    def f(d,m,s):
        px=m[s]; lv=round(px/grid)*grid; dist=(px-lv)/pip
        return None if not 1<=abs(dist)<=10 else ("buy" if dist<0 else "sell")
    return f
for cn,cs in (("NY の締め",lambda d:(14 if us_dst(d) else 15)*4),("東京の締め",lambda d:24)):
    for p in ("USDJPY","EURJPY","EURUSD","GBPUSD","AUDUSD"):
        g,pp=(0.5,0.01) if p.endswith("JPY") else (0.005,0.0001)
        for back in (4,16): cell("(3) 節目への引き寄せ",cn+" の %d 分前から、節目の向き"%(back*15),p,wk,(lambda d,cs=cs,back=back:cs(d)-back),cs,toward(g,pp))
# (4) 米国債の利払い日
def coupon(ms):
    o=[]
    for y in range(2012,2027):
        for m in ms:
            d=dt.date(y,m,15)
            while d.weekday()>=5: d+=dt.timedelta(days=1)
            o.append(d)
    return o
for nm,ms in (("毎月 15 日",range(1,13)),("2・5・8・11 月の 15 日",(2,5,8,11))):
    for wn,a,b in (("仲値の前後 30 分",3,5),("東京の日中",0,24),("丸 1 日",-12,83)):
        for sd in ("buy","sell"): cell("(4) 米国債の利払い日",nm+" "+wn+" "+sd,"USDJPY",coupon(ms),a,b,sd)
# (5) 連休の前の仲値
biz=lambda d:d.weekday()<5 and not L.is_jp_holiday(d)
pre=[d for d in wk if biz(d) and all(not biz(d+dt.timedelta(days=k)) for k in (1,2,3))]
for p in ("USDJPY","EURJPY"):
    cell("(5) 3 連休以上の前の仲値","前 30 分 buy",p,pre,2,4,"buy"); cell("(5) 3 連休以上の前の仲値","後 15 分 sell",p,pre,4,5,"sell")
ok=[r for r in res if r[5] and r[5][1]>=3.0 and r[5][3]>=2.0]
print("セル",len(res),"うち回数が足りる",sum(1 for r in res if r[5]),"通過",len(ok))
f=lambda r:"  %s | %s %s | %.1f%%(z %+.1f, n%d)→ %.1f%%(z %+.1f, n%d)| 分岐 %.1f%%"%(r[0],r[2],r[1],100*r[5][0],r[5][1],r[3],100*r[5][2],r[5][3],r[4],100*r[5][4])
print("== 通過"); [print(f(r)) for r in ok]
print("== 群ごとの上位 3(2 つの期間の z の小さいほうの順)")
for g in dict.fromkeys(r[0] for r in res):
    c=[r for r in res if r[0]==g and r[5]]; print(g,"セル",len([r for r in res if r[0]==g]),"回数が足りる",len(c)); [print(f(r)) for r in sorted(c,key=lambda r:-min(r[5][1],r[5][3]))[:3]]

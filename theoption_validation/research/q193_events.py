"""Q193: 経済指標・中銀の発表(FOMC・雇用統計)で、(A) 今の夜の円の脚の勝率が変わるか、(B) 発表の直後の動きに付く・逆らう形が成り立つか。
使い方: python3 -I q193_events.py <15 分きざみのフォルダ> <calendars/fomc_dates.json>
"""
import sys,os,json,math,datetime as dt,numpy as np
Q=sys.argv[1]; T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900); ND=N//96
days=[(T0+dt.timedelta(days=i)).date() for i in range(ND)]; DI={d:i for i,d in enumerate(days)}
FOMC=[dt.date.fromisoformat(x) for x in json.load(open(sys.argv[2]))]
def us_dst(d):
    a=[dt.date(d.year,3,x) for x in range(1,15) if dt.date(d.year,3,x).weekday()==6][1]; b=[dt.date(d.year,11,x) for x in range(1,8) if dt.date(d.year,11,x).weekday()==6][0]; return a<=d<b
def load(p):
    z=np.load(os.path.join(Q,p+".npz")); sp=z["ask"]-z["bid"]; lim=3*np.nanmedian(sp[np.arange(N)%4==0]); return np.where(sp<=lim,(z["bid"]+z["ask"])/2,np.nan)
MID={p:load(p) for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY","EURUSD","GBPUSD","AUDUSD")}
def raw(p):
    z=np.load(os.path.join(Q,p+".npz")); return (z["bid"]+z["ask"])/2
RAW={p:raw(p) for p in MID}      # 発表の瞬間は幅が広がるので、発表の時刻の値(動きの起点)だけは幅で除かない値を使う
# 雇用統計の日の近似
NFP=[]; uj=RAW["USDJPY"]
for y in range(2012,2027):
    for m in range(1,13):
        best=None
        for dd in range(1,11):
            d=dt.date(y,m,dd)
            if d.weekday()!=4 or d not in DI: continue
            s=DI[d]*96+(12 if us_dst(d) else 13)*4+2
            if s+1<N and not np.isnan(uj[s]) and not np.isnan(uj[s+1]):
                mv=abs(uj[s+1]-uj[s])
                if best is None or mv>best[0]: best=(mv,d)
        if best: NFP.append(best[1])
print("FOMC",len(FOMC),"回 / 雇用統計(近似)",len(NFP),"回")
z2=lambda a,na,b,nb:(a/na-b/nb)/math.sqrt(((a+b)/(na+nb))*(1-(a+b)/(na+nb))*(1/na+1/nb))
print("== (A) 夜の円の脚(4 通貨まとめ)の勝率: 発表の夜とそれ以外")
EV={"FOMC の夜":set(FOMC),"雇用統計の夜":set(NFP)}
for h in (15,17,20):
    T=[]
    for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY"):
        m=MID[p]; dg=3
        for i,d in enumerate(days):
            if (d+dt.timedelta(days=1)).weekday() not in (1,2,3,4): continue
            s=i*96+h*4; x=i*96+83
            if s-16<0 or any(np.isnan(v) for v in (m[s],m[s-16],m[x])) or not m[s]<m[s-16]: continue
            T.append((d,round(m[x],dg)>round(m[s],dg)))
    for en,es in EV.items():
        if not [1 for d,w in T if d in es]: print("  %02d:00 JST 建て %s: 脚が無い(雇用統計は金曜の夜で、夜の脚は火〜金の朝だけ)"%((h+9)%24,en)); continue
        a=[w for d,w in T if d in es]; b=[w for d,w in T if d not in es]; a1=[w for d,w in T if d in es and d.year<2020]; a2=[w for d,w in T if d in es and d.year>=2020]
        z=z2(sum(a),len(a),sum(b),len(b)); hit=sum(a1)/len(a1)<0.5128 and sum(a2)/len(a2)<0.5128 and z<=-2.5
        print("  %02d:00 JST 建て %s: %.1f%%(前半 %.1f%% n%d / 後半 %.1f%% n%d)| それ以外 %.1f%%(n%d)| 差の z %+.1f %s"%((h+9)%24,en,100*sum(a)/len(a),100*sum(a1)/len(a1),len(a1),100*sum(a2)/len(a2),len(a2),100*sum(b)/len(b),len(b),z,"← 見送りの基準を通過" if hit else ""))
print("== (B) 発表の直後の動きに付く・逆らう")
res=[]
for en,dates,slot in (("FOMC",[d for d in FOMC if d.year>=2013],lambda d:(18 if us_dst(d) else 19)*4),("雇用統計",NFP,lambda d:(12 if us_dst(d) else 13)*4+2)):
    for p in ("USDJPY","EURUSD","GBPUSD","AUDUSD","EURJPY"):
        m=MID[p]; r_=RAW[p]; dg=3 if p.endswith("JPY") else 5
        for fw in (1,4):
            for hz,be in ((4,0.5263),("NY",0.5128)):
                for mode in ("付く","逆らう"):
                    o={0:[0,0],1:[0,0]}
                    for d in dates:
                        if d not in DI: continue
                        s=DI[d]*96+slot(d); e=s+fw; x=(e+hz) if hz!="NY" else DI[d]*96+83
                        if x<=e or x>=N or any(np.isnan(v) for v in (r_[s],m[e],m[x])) or m[e]==r_[s]: continue
                        up=m[e]>r_[s]; buy=up if mode=="付く" else not up; w=round(m[x],dg)>round(m[e],dg) if buy else round(m[x],dg)<round(m[e],dg)
                        k=int(d.year>=2020); o[k][0]+=1; o[k][1]+=int(w)
                    (n1,k1),(n2,k2)=o[0],o[1]
                    if n1<50 or n2<40: continue
                    zf=lambda n,k:(k/n-be)/math.sqrt(be*(1-be)/n); res.append((en,p,fw*15,hz,mode,k1/n1,zf(n1,k1),n1,k2/n2,zf(n2,k2),n2,be))
ln=lambda a:"  %s %s 最初の %d 分に%s → %s | %.1f%%(z %+.1f, n%d)→ %.1f%%(z %+.1f, n%d)| 分岐 %.1f%%"%(a[0],a[1],a[2],a[4],"その後 60 分" if a[3]!="NY" else "NY の引けの前まで",100*a[5],a[6],a[7],100*a[8],a[9],a[10],100*a[11])
ok=[a for a in res if a[6]>=2.5 and a[9]>=2.0]
print("セル",len(res),"通過",len(ok)); [print(ln(a)) for a in ok]
print("-- 上位(2 つの期間の z の小さいほうの順)"); [print(ln(a)) for a in sorted(res,key=lambda a:-min(a[6],a[9]))[:10]]

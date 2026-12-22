"""Q198: 国債の利回り(米国 10 年・日本 10 年、日足)の動きを条件にした形。
使い方: python3 -I q198_bond_yields.py <15 分きざみのフォルダ> <calendars のフォルダ>
"""
import sys,os,json,math,bisect,datetime as dt,numpy as np
Q,C=sys.argv[1],sys.argv[2]; T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900); ND=N//96
days=[(T0+dt.timedelta(days=i)).date() for i in range(ND)]; DI={d:i for i,d in enumerate(days)}; wk=[d for d in days if d.weekday()<5]
def load(p):
    z=np.load(os.path.join(Q,p+".npz")); sp=z["ask"]-z["bid"]; lim=3*np.nanmedian(sp[np.arange(N)%4==0]); return np.where(sp<=lim,(z["bid"]+z["ask"])/2,np.nan)
MID={p:load(p) for p in ("USDJPY","EURJPY","AUDJPY","GBPJPY")}
def series(f):
    x=[(dt.date.fromisoformat(a),b) for a,b in json.load(open(os.path.join(C,f)))]; return [a for a,_ in x],{x[i][0]:(x[i][1]-x[i-1][1])*100 for i in range(1,len(x))}
USD,USC=series("us10y_daily.json"); JPD,JPC=series("jgb10y_daily.json")
def us_prev(t):
    i=bisect.bisect_left(USD,t); d=USD[i-1] if i>0 else None
    return (d,USC.get(d)) if d and (t-d).days<=4 else (None,None)
res=[]
def cell(group,name,pair,a,b,side,minn=(100,80)):
    m=MID[pair]; o=[[0,0],[0,0]]; be=0.5405 if b-a<=1 else 0.5128
    for d in wk:
        s=DI[d]*96+a; x=DI[d]*96+b
        if s<0 or x>=N or np.isnan(m[s]) or np.isnan(m[x]): continue
        sd=side(d)
        if sd is None: continue
        w=round(m[x],3)>round(m[s],3) if sd=="buy" else round(m[x],3)<round(m[s],3); k=int(d.year>=2020); o[k][0]+=1; o[k][1]+=int(w)
    (n1,k1),(n2,k2)=o
    if n1<minn[0] or n2<minn[1]: res.append((group,name,pair,n1,n2,None)); return
    zf=lambda n,k:(k/n-be)/math.sqrt(be*(1-be)/n); res.append((group,name,pair,n1,n2,(k1/n1,zf(n1,k1),k2/n2,zf(n2,k2),be)))
WA=(("07:00 → 翌 05:45",-8,83),("09:00 → 15:00",0,24),("10:00 → 10:15",4,5),("15:00 → 21:00",24,48))
CA=(("米 10 年 上げ",lambda c:c>0),("米 10 年 下げ",lambda c:c<0),("米 10 年 5bp 以上上げ",lambda c:c>=5),("米 10 年 5bp 以上下げ",lambda c:c<=-5))
for p in ("USDJPY","EURJPY","AUDJPY"):
    for wn,a,b in WA:
        for cn,cf in CA:
            for sd in ("buy","sell"): cell("(A) 前の日の米国の利回り",cn+" → "+wn+" "+sd,p,a,b,(lambda d,cf=cf,sd=sd:(sd if (us_prev(d)[1] is not None and cf(us_prev(d)[1])) else None)))
uj=MID["USDJPY"]
def diverge(d):
    u,c=us_prev(d)
    if u is None or c is None or c==0 or u not in DI: return None
    i=DI[u]*96; a,b=uj[i-12] if i>=12 else np.nan,uj[i+83]
    if np.isnan(a) or np.isnan(b) or a==b: return None
    return ("buy" if c>0 else "sell") if (c>0)!=(b>a) else None
for wn,a,b in WA:
    cell("(B) 利回りと USDJPY のずれ","利回りの向きに追いかける → "+wn,"USDJPY",a,b,diverge); cell("(B) 利回りと USDJPY のずれ","その反対 → "+wn,"USDJPY",a,b,lambda d:{"buy":"sell","sell":"buy",None:None}[diverge(d)])
CC=(("日 10 年 上げ",lambda c:c>0),("日 10 年 下げ",lambda c:c<0),("日 10 年 2bp 以上上げ",lambda c:c>=2),("日 10 年 2bp 以上下げ",lambda c:c<=-2))
for p in ("USDJPY","EURJPY"):
    for wn,a,b in (("21:00 → 翌 05:45",48,83),("00:00 → 05:45",60,83)):
        for cn,cf in CC:
            for sd in ("buy","sell"): cell("(C) その日の日本の利回り",cn+" → "+wn+" "+sd,p,a,b,(lambda d,cf=cf,sd=sd:(sd if (d in JPC and cf(JPC[d])) else None)))
ok=[r for r in res if r[5] and r[5][1]>=3.0 and r[5][3]>=2.0]
print("セル",len(res),"うち回数が足りる",sum(1 for r in res if r[5]),"通過",len(ok))
f=lambda r:"  %s %s | %.1f%%(z %+.1f, n%d)→ %.1f%%(z %+.1f, n%d)| 分岐 %.1f%%"%(r[2],r[1],100*r[5][0],r[5][1],r[3],100*r[5][2],r[5][3],r[4],100*r[5][4])
print("== 通過"); [print(f(r)) for r in ok]
for g in dict.fromkeys(r[0] for r in res):
    c=[r for r in res if r[0]==g and r[5]]; print("==",g,"セル",len([r for r in res if r[0]==g]),"回数が足りる",len(c),"上位 4"); [print(f(r)) for r in sorted(c,key=lambda r:-min(r[5][1],r[5][3]))[:4]]
print("== (D) 今の夜の円の脚(4 通貨まとめ)の勝率を金利の状態で分ける(損益分岐 51.3%)")
for h in (15,17,20):
    T=[]
    for p in ("USDJPY","EURJPY","GBPJPY","AUDJPY"):
        m=MID[p]
        for d in wk:
            if (d+dt.timedelta(days=1)).weekday() not in (1,2,3,4): continue
            s=DI[d]*96+h*4; x=DI[d]*96+83
            if any(np.isnan(v) for v in (m[s],m[s-16],m[x])) or not m[s]<m[s-16]: continue
            T.append((d,round(m[x],3)>round(m[s],3)))
    for sn,sf in (("前の日の米 10 年 上げ",lambda d:(us_prev(d)[1] or 0)>0),("前の日の米 10 年 下げ",lambda d:(us_prev(d)[1] or 0)<0),("その日の日 10 年 上げ",lambda d:JPC.get(d,0)>0),("その日の日 10 年 下げ",lambda d:JPC.get(d,0)<0)):
        a=[(d,w) for d,w in T if sf(d)]; b=[(d,w) for d,w in T if not sf(d)]; a1=[w for d,w in a if d.year<2020]; a2=[w for d,w in a if d.year>=2020]; pa,pb=sum(w for _,w in a)/len(a),sum(w for _,w in b)/len(b); pp=(sum(w for _,w in a)+sum(w for _,w in b))/(len(a)+len(b)); z=(pa-pb)/math.sqrt(pp*(1-pp)*(1/len(a)+1/len(b)))
        print("  %02d:00 建て %s: %.1f%%(前半 %.1f%% n%d / 後半 %.1f%% n%d)| それ以外 %.1f%% | 差の z %+.1f %s"%((h+9)%24,sn,100*pa,100*sum(a1)/len(a1),len(a1),100*sum(a2)/len(a2),len(a2),100*pb,z,"← 見送りの基準を通過" if sum(a1)/len(a1)<0.5128 and sum(a2)/len(a2)<0.5128 and z<=-2.5 else ""))

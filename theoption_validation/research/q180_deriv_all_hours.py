"""Q180: Deriv 向けに、通貨(合成のクロスを含む 15)× 建てる時刻(15 分きざみ)× 長さ(30〜480 分)を総当たり。見つける期間 → 答え合わせ。
使い方: python3 -I q180_deriv_all_hours.py <キャッシュ json(q174 と同じ)>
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
DUR=(30,45,60,90,120,180,240,360,480); res=[]; ncell=0
def z(w,n): return (w/n-0.5)/np.sqrt(0.25/n)
for p,m in D.items():
    dg=3 if p.endswith("JPY") else 5; r=np.round(m,dg)
    pre={}
    for lb in (4,16):
        q=np.full(N,np.nan); q[lb:]=r[:-lb]; pre[lb]=np.where(np.isnan(q)|np.isnan(r),0,np.sign(r-q))
    for du in DUR:
        k=du//15; e=np.full(N,np.nan); e[:-k]=r[k:]; ok=~np.isnan(r)&~np.isnan(e)
        te=(tod+du); span=(tod<21*60+45)&(te>21*60+45) | ((tod+1440<21*60+45+1440)&(te>21*60+45+1440))   # 休止に入る・またぐ
        ok&=~halt(tod)&~halt(te%1440)&~span
        endwd=(wd+(te//1440))%7; ok&=(wd<5)&~((endwd==4)&((te%1440)>21*60))&(endwd<5)&~((wd==6))
        up=(e>r)&ok; dn=(e<r)&ok
        conds=[("条件なし",ok)]+[("曜日 "+"月火水木金土日"[w],ok&(jwd==w)) for w in range(6)]+[("直前%d分 %s"%(lb*15,nm),ok&(pre[lb]==sg)) for lb in (4,16) for nm,sg in (("上げ",1),("下げ",-1))]
        for cn,cm in conds:
            for dr,win in (("HIGH",up),("LOW",dn)):
                n1=np.bincount(jslot[cm&H1],minlength=96); w1=np.bincount(jslot[cm&H1&win],minlength=96); n2=np.bincount(jslot[cm&H2],minlength=96); w2=np.bincount(jslot[cm&H2&win],minlength=96)
                n3=np.bincount(jslot[cm&L3],minlength=96); w3=np.bincount(jslot[cm&L3&win],minlength=96)
                for s_ in range(96):
                    if n1[s_]<200 or n2[s_]<150: continue
                    ncell+=1; res.append((p,s_,du,cn,dr,w1[s_]/n1[s_],n1[s_],w2[s_]/n2[s_],n2[s_],w3[s_]/max(n3[s_],1)))
R={(a[0],a[1],a[2],a[3],a[4]):a for a in res}
f1=[a for a in res if a[5]>=0.59 and z(a[5]*a[6],a[6])>=3.5]; f2=[a for a in f1 if a[7]>=0.58 and z(a[7]*a[8],a[8])>=3.0 and a[9]>=0.56]
known=lambda a:a[0].endswith("JPY") and a[4]=="HIGH" and (a[1]//4>=21 or a[1]//4<=5)
print("セルの数",ncell,"見つける期間を通った数",len(f1),"答え合わせも通った数",len(f2),"うち既知の系統",sum(known(a) for a in f2))
hm=lambda s_:"%02d:%02d"%(s_//4,(s_%4)*15)
def nb(a):
    o=[]
    for ds,dd in ((-1,0),(1,0)):
        b=R.get((a[0],(a[1]+ds)%96,a[2],a[3],a[4])); o.append("%.0f/%.0f"%(100*b[5],100*b[7]) if b else "-")
    i=DUR.index(a[2])
    for j in (i-1,i+1):
        b=R.get((a[0],a[1],DUR[j],a[3],a[4])) if 0<=j<len(DUR) else None; o.append("%.0f/%.0f"%(100*b[5],100*b[7]) if b else "-")
    return "前の時刻 %s 後の時刻 %s | 短い %s 長い %s"%tuple(o)
import collections
print("== 既知の系統の内訳(通貨 × 長さ)",dict(collections.Counter((a[0],a[2]) for a in f2 if known(a)).most_common(12)))
print("== 新しい系統")
for a in sorted([a for a in f2 if not known(a)],key=lambda a:(a[0],a[3],a[1],a[2])):
    print("%s %s JST %d分 %s → %s | %.1f%%(n%d) → %.1f%%(n%d) | 直近3年 %.1f%% | %s"%(a[0],hm(a[1]),a[2],a[3],a[4],100*a[5],a[6],100*a[7],a[8],100*a[9],nb(a)))
print("== 惜しい(見つける期間は通り、答え合わせ 56% 以上・z ≥ 2.0、既知を除く)")
for a in sorted([a for a in f1 if a not in f2 and not known(a) and a[7]>=0.56 and z(a[7]*a[8],a[8])>=2.0],key=lambda a:-a[7])[:25]:
    print("%s %s JST %d分 %s → %s | %.1f%%(n%d) → %.1f%%(n%d) | 直近3年 %.1f%%"%(a[0],hm(a[1]),a[2],a[3],a[4],100*a[5],a[6],100*a[7],a[8],100*a[9]))

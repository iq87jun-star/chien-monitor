"""Q189: 通常の FX(値幅が損益)で、25 通貨 × 15 分きざみ × 持つ長さ 5 種類 × 条件 × 買い・売りを総当たり。物差し = 実際の買値・売値で数えた平均の値幅(pip)と t 値。
使い方: python3 -I q189_spot_fx_sweep.py <15 分きざみのフォルダ>
"""
import sys,os,glob,datetime as dt,collections,numpy as np
Q=sys.argv[1]; T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900)
idx=np.arange(N); slot=idx%96; day=idx//96; wd=day%7; jslot=(slot+36)%96; jwd=(wd+((slot+36)//96))%7
dates=[T0+dt.timedelta(days=int(d)) for d in range(N//96+1)]; year=np.array([x.year for x in dates])[day]; H1=year<2020; H2=~H1; L3=np.array([x>=dt.datetime(2023,12,5) for x in dates])[day]
tod=slot*15; res=[]; HOLDS=(60,120,240,480,"NY")
def add(p,hold,cn,dr,ret,m):
    o=[]
    for per in (H1,H2,L3):
        mm=m&per&~np.isnan(ret); n=np.bincount(jslot[mm],minlength=96); s1=np.bincount(jslot[mm],weights=ret[mm],minlength=96); s2=np.bincount(jslot[mm],weights=ret[mm]**2,minlength=96); o.append((n,s1,s2))
    for s_ in range(96):
        n1,a1,b1=o[0][0][s_],o[0][1][s_],o[0][2][s_]; n2,a2,b2=o[1][0][s_],o[1][1][s_],o[1][2][s_]
        if n1<300 or n2<200: continue
        m1=a1/n1; sd1=np.sqrt(max(b1/n1-m1*m1,1e-12)); m2=a2/n2; sd2=np.sqrt(max(b2/n2-m2*m2,1e-12)); n3=o[2][0][s_]
        res.append((p,s_,hold,cn,dr,m1,m1/(sd1/np.sqrt(n1)),n1,m2,m2/(sd2/np.sqrt(n2)),n2,(o[2][1][s_]/n3 if n3 else 0)))
for fn in sorted(glob.glob(os.path.join(Q,"*.npz"))):
    p=os.path.basename(fn)[:-4]; z=np.load(fn); sp=z["ask"]-z["bid"]; lim=3*np.nanmedian(sp[idx%4==0]); ok0=sp<=lim; pip=0.01 if p.endswith("JPY") else 0.0001
    bid=np.where(ok0,z["bid"],np.nan)/pip; ask=np.where(ok0,z["ask"],np.nan)/pip; mid=(bid+ask)/2
    pre={}
    for lb in (4,16):
        q=np.full(N,np.nan); q[lb:]=mid[:-lb]; pre[lb]=np.where(np.isnan(q)|np.isnan(mid),0,np.sign(mid-q))
    for hold in HOLDS:
        if hold=="NY":
            k=np.where(slot<80,83-slot,0); j=np.minimum(idx+k,N-1); ok=(k>0)&(wd<5)
        else:
            kk=hold//15; j=np.minimum(idx+kk,N-1); te=tod+hold; ok=(idx+kk<N)&(wd<5)&~((tod>=21*60)&(tod<23*60))&~(((te%1440)>=21*60)&((te%1440)<23*60))&~((tod<21*60)&(te>21*60))
            endwd=(wd+(te//1440))%7; ok&=(endwd<5)
        lg=bid[j]-ask; sh=bid-ask[j]
        conds=[("条件なし",ok)]+[("曜日 "+"月火水木金土日"[w],ok&(jwd==w)) for w in range(6)]+[("直前%d分 %s"%(lb*15,nm),ok&(pre[lb]==sg)) for lb in (4,16) for nm,sg in (("上げ",1),("下げ",-1))]
        for cn,cm in conds:
            add(p,hold,cn,"買い",lg,cm); add(p,hold,cn,"売り",sh,cm)
R={(a[0],a[1],a[2],a[3],a[4]):a for a in res}
f1=[a for a in res if a[5]>0 and a[6]>=4.0]; f2=[a for a in f1 if a[8]>0 and a[9]>=3.0 and a[11]>0]
known=lambda a:a[0].endswith("JPY") and a[4]=="買い" and (a[1]//4>=21 or a[1]//4<=5)
hm=lambda s_:"%02d:%02d"%(s_//4,(s_%4)*15); hn=lambda h:"引けまで" if h=="NY" else "%d分"%h
print("セルの数",len(res),"見つける期間を通った数",len(f1),"答え合わせも通った数",len(f2),"うち既知の系統",sum(known(a) for a in f2))
def nb(a):
    o=[]
    for ds in (-1,1):
        b=R.get((a[0],(a[1]+ds)%96,a[2],a[3],a[4])); o.append("%+.1f/%+.1f"%(b[5],b[8]) if b else "-")
    return "隣の時刻 %s・%s"%tuple(o)
def line(a): return "%s %s JST %s %s → %s | %+.2f pip(t %.1f, n%d)→ %+.2f pip(t %.1f, n%d)| 直近3年 %+.2f | 年 約 %+.0f pip | %s"%(a[0],hm(a[1]),hn(a[2]),a[3],a[4],a[5],a[6],a[7],a[8],a[9],a[10],a[11],a[8]*a[10]/6.93,nb(a))
print("== 既知の系統(円の買い、夜)の内訳: 通貨 × 長さ",dict(collections.Counter((a[0],hn(a[2])) for a in f2 if known(a)).most_common(16)))
print("== 既知の系統の上位(答え合わせの t 値の順)"); [print(line(a)) for a in sorted([a for a in f2 if known(a)],key=lambda a:-a[9])[:12]]
print("== 新しい系統"); [print(line(a)) for a in sorted([a for a in f2 if not known(a)],key=lambda a:(a[0],a[4],a[3],a[1]))]
print("== 惜しい(見つける期間は通り、答え合わせ t ≥ 2.0・平均 > 0、既知を除く)"); [print(line(a)) for a in sorted([a for a in f1 if a not in f2 and not known(a) and a[8]>0 and a[9]>=2.0],key=lambda a:-a[9])[:20]]

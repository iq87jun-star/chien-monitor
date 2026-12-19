"""Q183: 本物の値(買値・売値つきの 15 分きざみ、build_q15_cache.py の出力)で 3 つを確かめる。
(1) 月曜 10:00 の AUDCHF、(2) AUDJPY・EURAUD・EURGBP で建てる時刻を分ける、(3) Q180 と同じ総当たりを 18 通貨で。
使い方: python3 -I q183_direct_pairs.py <15 分きざみのフォルダ> [sweep]
"""
import sys,os,datetime as dt,collections,numpy as np
Q=sys.argv[1]; T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900)
def load(p):
    z_=np.load(os.path.join(Q,p+".npz")); sp=z_["ask"]-z_["bid"]; m=(z_["ask"]+z_["bid"])/2; lim=3*np.nanmedian(sp[np.arange(N)%4==0]); m=m.copy(); m[sp>lim]=np.nan
    return m,(z_["a59"]+z_["b59"])/2
idx=np.arange(N); slot=idx%96; day=idx//96; wd=day%7
dates=[(T0+dt.timedelta(days=int(d))).date() for d in range(N//96+1)]; yearD=np.array([x.year for x in dates]); monD=np.array([x.month for x in dates])
def dg(p): return 3 if p.endswith("JPY") else 5
def z(w): return (np.mean(w)-0.5)/np.sqrt(0.25/len(w)) if len(w) else 0
f=lambda w:"%.1f%%(n%d)"%(100*np.mean(w),len(w)) if len(w) else "-"
if len(sys.argv)<3:
    print("== (1) 月曜 10:00 JST の AUDCHF HIGH(本物の値)")
    for p in ("AUDCHF","AUDUSD","AUDNZD","AUDCAD","AUDJPY"):
        m,_=load(p); r=np.round(m,dg(p)); o=[]
        for du in (30,90,120,180):
            k=du//15; e=np.full(N,np.nan); e[:-k]=r[k:]; ok=(slot==4)&(wd==0)&~np.isnan(r)&~np.isnan(e); w=(e>r)[ok]; y=yearD[day[ok]]
            o.append("%d分 %s → %s z %.2f"%(du,f(w[y<2020]),f(w[y>=2020]),z(w)))
        print(" ",p," | ".join(o))
    print("== (2) 建てる時刻を分ける(06:00 JST 判定、倍率 1.95、総額は元の 1 本と同じ)")
    def judge(p):
        m,m59=load(p); j=m[84::96].copy(); n=min(len(j),len(m59)); j[:n]=np.where(np.isnan(j[:n]),m59[:n],j[:n]); return m,j   # j[d] = UTC の d 日 21:00 の値
    def legs(p,hours,high,cond,wds,months=None):
        """hours = JST の建てる時刻(21〜23 は前の晩 = 同じ UTC 日、0〜5 は同じ UTC 日の 15〜20 時、8〜14 は前の UTC 日の 23 時〜)。返り値 {時刻: {判定の UTC 日: 勝ち}}"""
        m,j=judge(p); r=np.round(m,dg(p)); jr=np.round(j,dg(p)); out={}
        for h in hours:
            g={}
            for d in range(1,len(j)-1):
                if h>=21 or h<=5: ud=d; uh=(h-9)%24; jd=d                      # 同じ UTC 日の 12〜20 時に建て、その日の 21:00 で判定
                else: ud=d-1; uh=h+15; jd=d                                    # 前の UTC 日の 23 時〜に建て、次の 21:00 で判定(08:00 JST = 23:00 UTC)
                if h>=8 and h<=14 and uh>=24: ud=d; uh-=24
                i=ud*96+uh*4
                if i<16 or i>=N or np.isnan(r[i]) or np.isnan(jr[jd]): continue
                ejst=(T0+dt.timedelta(minutes=15*int(i))+dt.timedelta(hours=9)); sess=ejst.date() if h>=6 and h<21 else (ejst-dt.timedelta(hours=6)).date()   # 夜の脚は前の晩の日付の組
                wdj=ejst.weekday() if (h>=6 and h<21) or h<=5 else (ejst+dt.timedelta(days=1)).weekday()
                if wdj not in wds: continue
                if months and (ejst.month if h>=6 else (ejst.month)) not in months: continue
                if cond and not cond(i): continue
                g[jd]=bool(jr[jd]>r[i]) if high else bool(jr[jd]<r[i])
            out[h]=g
        return out,r
    def pf(L,base_n):
        o=[]; w=base_n/sum(len(g) for g in L)
        for lo,hi in ((2012,2020),(2020,2027)):
            ds=sorted({d for g in L for d in g if lo<=yearD[d]<hi}); cum=pk=dd=0
            for d in ds:
                cum+=sum(w*(0.95 if g[d] else -1) for g in L if d in g); pk=max(pk,cum); dd=max(dd,pk-cum)
            o.append((cum/(8 if lo==2012 else 6.65),dd))
        return o
    def cmp(title,L0,sets):
        b=pf(L0,sum(len(g) for g in L0)); rb=(b[0][0]/b[0][1],b[1][0]/b[1][1]); print("--",title)
        for nm,L in sets:
            a=pf(L,sum(len(g) for g in L0)); r=(a[0][0]/a[0][1] if a[0][1] else 0,a[1][0]/a[1][1] if a[1][1] else 0)
            v="" if L is L0 else (" → 成績向上" if rb[0]>0 and rb[1]>0 and r[0]>=1.2*rb[0] and r[1]>=1.2*rb[1] else " → 不確か" if (r[0]>=1.2*rb[0] and rb[0]>0) or (r[1]>=1.2*rb[1] and rb[1]>0) or rb[0]<=0 or rb[1]<=0 else " → 効果なし")
            print("  %-30s 年の利益 %5.1f → %5.1f | DD %5.1f → %5.1f | 利益÷DD %.2f → %.2f%s"%(nm,a[0][0],a[1][0],a[0][1],a[1][1],r[0],r[1],v))
    def wr(g): a=[x for d,x in g.items() if yearD[d]<2020]; b=[x for d,x in g.items() if yearD[d]>=2020]; return "%.1f(n%d)→%.1f(n%d)"%(100*np.mean(a),len(a),100*np.mean(b),len(b)) if a and b else "-"
    mA,_=load("AUDJPY"); rA=np.round(mA,3); G,_r=legs("AUDJPY",(0,1,2,3,4,5),True,lambda i:(not np.isnan(rA[i-16])) and rA[i]<rA[i-16],(1,2,3,4))
    print("AUDJPY 下げた → HIGH:"," ".join("%02d:00 %s"%(h,wr(G[h])) for h in G)); L0=[G[2]]
    cmp("AUDJPY(総額 = 02:00 の 1 本)",L0,[("1 本 02:00",L0),("3 本 00:00・02:00・05:00",[G[0],G[2],G[5]]),("6 本 毎正時",[G[h] for h in G])])
    mE,_=load("EURAUD"); rE=np.round(mE,5); mU,_=load("AUDUSD"); rU=np.round(mU,5)
    G,_r=legs("EURAUD",(8,9,10,11,12),False,lambda i:(not np.isnan(rE[i-16])) and (not np.isnan(rU[i])) and (not np.isnan(rU[i-16])) and rE[i]>rE[i-16] and rU[i]<rU[i-16],(1,2,3))
    print("EURAUD 上げ・豪ドル安 → LOW:"," ".join("%02d:00 %s"%(h,wr(G[h])) for h in G)); L0=[G[8]]
    cmp("EURAUD(総額 = 08:00 の 1 本)",L0,[("1 本 08:00",L0),("3 本 08:00・10:00・12:00",[G[8],G[10],G[12]]),("5 本 毎正時",[G[h] for h in G])])
    G,_r=legs("EURGBP",(21,22,23,0,1,2),False,None,(0,1,2,4),(1,4,5,7,8,9,10,11))
    print("EURGBP LOW:"," ".join("%02d:00 %s"%(h,wr(G[h])) for h in G)); L0=[G[23]]
    cmp("EURGBP(総額 = 23:00 の 1 本)",L0,[("1 本 23:00",L0),("3 本 21:00・23:00・01:00",[G[21],G[23],G[1]]),("6 本 毎正時",[G[h] for h in G])])
    sys.exit()
print("== (3) 総当たり(本物の値、18 通貨)")
D={p:load(p)[0] for p in ("NZDUSD","NZDJPY","CADJPY","AUDNZD","AUDCAD","GBPCAD","GBPNZD","EURNZD","CADCHF","NZDCAD","NZDCHF","USDCAD","AUDJPY","EURAUD","EURGBP","AUDCHF","EURCHF","GBPCHF")}
idx=np.arange(N); slot=idx%96; day=idx//96; wd=(day%7)                      # T0 は月曜 00:00 UTC。wd = UTC の曜日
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

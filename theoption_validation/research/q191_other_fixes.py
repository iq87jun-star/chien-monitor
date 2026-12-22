"""Q191: ほかの値決めの時刻(毎日のロンドン 16 時、NY のオプションの締め 10 時、欧州中銀の参考値 14:15)の前後に、二択で取れる偏りがあるか。
使い方: python3 -I q191_other_fixes.py <15 分きざみのフォルダ> <S&P500 の日足 json>
"""
import sys,os,glob,json,calendar,datetime as dt,numpy as np
Q=sys.argv[1]; T0=dt.datetime(2012,1,2); T1=dt.datetime(2026,12,5); N=int((T1-T0).total_seconds()//900); ND=N//96
j=json.load(open(sys.argv[2]))["chart"]["result"][0]; SP=sorted((dt.datetime.utcfromtimestamp(t).date(),c) for t,c in zip(j["timestamp"],j["indicators"]["quote"][0]["close"]) if c)
def spx_up(d):
    done=[c for x,c in SP if x<d][-2:]; return None if len(done)<2 else done[1]>done[0]
lastsun=lambda y,m: max(dt.date(y,m,x) for x in range(25,32) if dt.date(y,m,x).weekday()==6)
eu_dst=lambda d: lastsun(d.year,3)<=d<lastsun(d.year,10)
def us_dst(d):
    a=[dt.date(d.year,3,x) for x in range(1,15) if dt.date(d.year,3,x).weekday()==6][1]; b=[dt.date(d.year,11,x) for x in range(1,8) if dt.date(d.year,11,x).weekday()==6][0]; return a<=d<b
def lastbiz(d):
    x=dt.date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
    while x.weekday()>=5: x-=dt.timedelta(days=1)
    return x==d
days=[(T0+dt.timedelta(days=i)).date() for i in range(ND)]
FIX={"ロンドン 16 時(毎日、月末を除く)":lambda d: None if lastbiz(d) else (15 if eu_dst(d) else 16)*4,"NY のオプションの締め(10 時)":lambda d:(14 if us_dst(d) else 15)*4,"欧州中銀の参考値(14:15)":lambda d:(12 if eu_dst(d) else 13)*4+1}
SU=[spx_up(d) for d in days]; yr=np.array([d.year for d in days]); H1=yr<2020; H2=~H1; L3=np.array([d>=dt.date(2023,12,5) for d in days])
WIN={"前 60 分":(-4,0,-20,-4,0.5263),"前 15 分":(-1,0,-20,-4,0.5405),"後 60 分":(0,4,-4,0,0.5263),"後 15 分":(0,1,-4,0,0.5405)}
res=[]
for fn in sorted(glob.glob(os.path.join(Q,"*.npz"))):
    p=os.path.basename(fn)[:-4]; z=np.load(fn); sp=z["ask"]-z["bid"]; lim=3*np.nanmedian(sp[np.arange(N)%4==0]); mid=np.where(sp<=lim,(z["bid"]+z["ask"])/2,np.nan); dg=3 if p.endswith("JPY") else 5; pip=0.01 if p.endswith("JPY") else 0.0001
    for fname,ff in FIX.items():
        base=np.array([(i*96+ff(d)) if (d.weekday()<5 and ff(d) is not None) else -1 for i,d in enumerate(days)])
        for wn,(a,b,ra,rb,be) in WIN.items():
            ok=base>0; g=lambda k: np.where(ok,mid[np.clip(base+k,0,N-1)],np.nan)
            e,x,r0,r1=g(a),g(b),g(ra),g(rb); v=~(np.isnan(e)|np.isnan(x)); up=np.round(x,dg)>np.round(e,dg); dn=np.round(x,dg)<np.round(e,dg); mv=np.sign(np.nan_to_num(r1-r0)); pp=(x-e)/pip
            su=np.array([s is True for s in SU]); sd=np.array([s is False for s in SU])
            C=[("条件なし 買い",v,up,1),("条件なし 売り",v,dn,-1),("直前の動きに付く",v&(mv!=0),np.where(mv>0,up,dn),mv),("直前の動きに逆らう",v&(mv!=0),np.where(mv>0,dn,up),-mv),
               ("S&P 上げた日 買い",v&su,up,1),("S&P 上げた日 売り",v&su,dn,-1),("S&P 下げた日 買い",v&sd,up,1),("S&P 下げた日 売り",v&sd,dn,-1)]
            for cn,m,w,sg in C:
                o=[]
                for per in (H1,H2,L3):
                    mm=m&per; n=int(mm.sum()); k=int((w&mm).sum()); o.append((n,k,float(np.nanmean((pp*sg)[mm])) if n else 0))
                (n1,k1,p1),(n2,k2,p2),(n3,k3,p3)=o
                if n1<300 or n2<200: continue
                zf=lambda n,k:(k/n-be)/np.sqrt(be*(1-be)/n)
                res.append((fname,p,wn,cn,k1/n1,zf(n1,k1),n1,k2/n2,zf(n2,k2),n2,(k3/n3 if n3 else 0),be,p1,p2))
R={a[:4]:a for a in res}
f1=[a for a in res if a[5]>=3.5]; f2=[a for a in f1 if a[8]>=2.5 and a[10]>a[11]]
line=lambda a:"%s | %s %s %s | %.1f%%(z %.1f, n%d)→ %.1f%%(z %.1f, n%d)| 直近3年 %.1f%% | 分岐 %.1f%% | 値幅 %+.2f / %+.2f pip"%(a[0],a[1],a[2],a[3],100*a[4],a[5],a[6],100*a[7],a[8],a[9],100*a[10],100*a[11],a[12],a[13])
print("セルの数",len(res),"見つける期間を通った数",len(f1),"答え合わせも通った数",len(f2))
print("== 両方を通ったもの"); [print(line(a)) for a in sorted(f2,key=lambda a:-a[8])]
print("== 見つける期間だけ通ったもの(答え合わせの z の順)"); [print(line(a)) for a in sorted([a for a in f1 if a not in f2],key=lambda a:-a[8])[:15]]
print("== 惜しい(見つける期間 z ≥ 2.5 かつ 答え合わせ z ≥ 2.0)"); [print(line(a)) for a in sorted([a for a in res if a not in f1 and a[5]>=2.5 and a[8]>=2.0 and a[10]>a[11]],key=lambda a:-(a[5]+a[8]))[:15]]
print("== 値決めごと・窓ごとの、条件なしの平均の勝率(買いと売りの高いほう、25 通貨の最大)")
for fname in FIX:
    for wn in WIN:
        c=[a for a in res if a[0]==fname and a[2]==wn]; b=max(c,key=lambda a:min(a[4],a[7])); print(" ",fname,wn,"最良:",b[1],b[3],"%.1f%% → %.1f%%"%(100*b[4],100*b[7]))

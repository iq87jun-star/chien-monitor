"""Q175: 時刻を分けて建てる効果を EURJPY・GBPJPY で確かめる(USDJPY は参考)。使い方は q174 と同じ。"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections,statistics
F1,F0,CACHE=sys.argv[1:4]; P=("USDJPY","EURJPY","GBPJPY","EURUSD","GBPUSD","AUDUSD","USDCHF"); MINS=("00","15","30","45")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if not r or not r[0][:2].isdigit(): continue
                    m=r[0][14:16]
                    if m in MINS or (m=="59" and r[0][11:13]=="20"): X[p].setdefault(r[0][6:10]+r[0][0:2]+r[0][3:5]+r[0][11:13]+m,(float(r[1]),float(r[5])))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def z(w): n=len(w); return (sum(w)/n-0.5)/math.sqrt(0.25/n) if n else 0
def pc(w): return 100*sum(w)/len(w) if w else float("nan")
D0,D1,D2,LAST=dt.date(2012,1,2),dt.date(2020,1,1),dt.date(2026,12,5),dt.date(2023,12,5)
TH={"15M":(59,57,55.05),"1H":(58,56,53.63),"2H":(59,58,56),"4H":(59,58,56),"EOD":(57,55,52.28)}
FM={"15M":15,"1H":60,"2H":120,"4H":240}
res={}; key=lambda t:t.strftime("%Y%m%d%H%M"); mid=lambda v:(v[0]+v[1])/2
for p in P:
    Xp=X[p]; dg=3 if "JPY" in p else 5; lim=3*statistics.median([v[1]-v[0] for k,v in Xp.items() if k[-2:]=="00"]); d=D0
    while d<D2:
        for h in range(24):
            for m in (0,15,30,45):
                t=dt.datetime(d.year,d.month,d.day,h,m)
                if t.weekday()==5 or (t.weekday()==6 and h<23) or (t.weekday()==4 and h>=20) or h in (21,22): continue
                a=Xp.get(key(t))
                if not a or a[1]-a[0]>lim: continue
                ma=mid(a); j=t+dt.timedelta(hours=9); slot="%02d:%02d"%(j.hour,j.minute); pres={}
                for lb in (60,240):
                    r=Xp.get(key(t-dt.timedelta(minutes=lb)))
                    if r and r[1]-r[0]<=lim and round(mid(r),dg)!=round(ma,dg): pres[lb]="上げ" if ma>mid(r) else "下げ"
                outs={}
                for f,mm in FM.items():
                    te=t+dt.timedelta(minutes=mm)
                    if te.weekday()==4 and (te.hour,te.minute)>(21,0): continue
                    b=Xp.get(key(te))
                    if b and b[1]-b[0]<=lim: outs[f]=mid(b)
                ex=dt.datetime(d.year,d.month,d.day,21) if h<21 else dt.datetime(d.year,d.month,d.day,21)+dt.timedelta(days=1)
                b=Xp.get(key(ex)) or Xp.get(key(ex-dt.timedelta(minutes=1)))
                if b and (ex-t).total_seconds()>=1800: outs["EOD"]=mid(b)
                for f,mb in outs.items():
                    up=round(mb,dg)>round(ma,dg); dn=round(mb,dg)<round(ma,dg)
                    for dr,w in (("HIGH",up),("LOW",dn)):
                        res.setdefault((f,p,slot,"条件なし",dr),[]).append((d,w)); res.setdefault((f,p,slot,"曜日 "+"月火水木金土日"[j.weekday()],dr),[]).append((d,w))
                        for lb,pre in pres.items(): res.setdefault((f,p,slot,"直前%d分 %s"%(lb,pre),dr),[]).append((d,w))
        d+=dt.timedelta(days=1)

c="直前240分 下げ"; PAY=0.82
def dst(d):
    y=d.year; a=dt.date(y,3,8); a+=dt.timedelta((6-a.weekday())%7); b=dt.date(y,11,1); b+=dt.timedelta((6-b.weekday())%7); return a<=d<b
def leg(f,p,s,winter=False):
    g={}
    for d,x in res.get((f,p,s,c,"HIGH"),[]):
        j=(dt.datetime(d.year,d.month,d.day,int(s[:2])+15)+dt.timedelta(hours=9)).date()   # 建てる JST の日
        if j.weekday() not in (1,2,3,4): continue
        if winter and dst(d): continue
        g[j]=x
    return g

A=dt.date(2012,1,1); B=dt.date(2020,1,1); Z=dt.date(2027,1,1)
def st(legs,lo,hi,pay):
    w=1/len(legs); days=sorted({d for g in legs for d in g if lo<=d<hi}); cum=pk=dd=0; r=[]
    for d in days:
        x=sum(w*(pay if g[d] else -1) for g in legs if d in g); r.append(x); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum)
    n=len(r); m=sum(r)/n; sd=math.sqrt(sum((v-m)**2 for v in r)/n); yrs=(hi-lo).days/365.25
    return cum/yrs,dd,(cum/yrs)/(sd*math.sqrt(n/yrs))
T=["%02d:%02d"%(h,m) for h in range(0,6) for m in (0,15,30,45)][:-1]
Q=["04:15","04:30","04:45","05:00","05:15","05:30","05:45"]
for p in ("EURJPY","GBPJPY","USDJPY"):
    print("==",p,"(参考)" if p=="USDJPY" else "")
    for form,pay,sets in (("EOD",0.95,(("1 本 00:00",["00:00"]),("3 本",["00:00","02:00","05:00"]),("23 本",T))),("1H",0.82,(("1 本 04:30",["04:30"]),("3 本",Q[:3]),("7 本",Q)))):
        R={}
        for nm,ks in sets:
            L=[leg(form,p,k) for k in ks]; R[nm]=(st(L,A,B,pay),st(L,B,Z,pay))
            print(" ","theoption 06:00 判定" if form=="EOD" else "Deriv 1 時間","%-10s"%nm,"利益 %5.1f → %5.1f | DD %4.1f → %4.1f | 利益÷ぶれ %.2f → %.2f"%(R[nm][0][0],R[nm][1][0],R[nm][0][1],R[nm][1][1],R[nm][0][2],R[nm][1][2]))
        k=list(R)
        for h,hn in ((0,"前半"),(1,"後半")):
            one,mid,full=R[k[0]][h],R[k[1]][h],R[k[2]][h]
            if form=="EOD": print("    判定(A)",hn,"3 本÷1 本 %.2f(1.3 以上)/ 23 本÷3 本 %.2f(1.15 以下)"%(mid[2]/one[2] if one[2]>0 else float("nan"),full[2]/mid[2] if mid[2]>0 else float("nan")),"→","支持" if one[2]>0 and mid[2]/one[2]>=1.3 and full[2]/mid[2]<=1.15 else ("数えない" if one[0]<=0 else "不支持"))
            else: print("    判定(B)",hn,"7 本÷1 本 %.2f(1.3 以上)/ DD 7 本÷1 本 %.2f(0.6 以下)"%(full[2]/one[2] if one[2]>0 else float("nan"),full[1]/one[1]),"→","支持" if one[0]>0 and full[2]/one[2]>=1.3 and full[1]/one[1]<=0.6 else ("数えない" if one[0]<=0 else "不支持"))

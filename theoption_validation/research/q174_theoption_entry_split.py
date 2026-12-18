"""Q174: 毎時 15・30・45 分に建てる形の総当たり。見つける期間(2012〜2019)→ 答え合わせ(2020〜)。中値、同値は負け、幅の広い回は除く。
形: 15M / 1H / 2H / 4H / EOD(次の 21:00 UTC 判定)。条件なし(曜日まとめ・曜日別)と、直前 60・240 分の向き。
使い方: python3 -I q174_quarter_hour_starts.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ json>
"""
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
def st(legs,lo,hi,pay=PAY,w=None):
    w=w or [1.0]*len(legs); days=sorted({d for g in legs for d in g if lo<=d<hi}); cum=pk=dd=0; t0=t1=p0=None; r=[]
    for d in days:
        x=sum(wi*(pay if g[d] else -1) for g,wi in zip(legs,w) if d in g); r.append(x); cum+=x
        if cum>pk: pk=cum; p0=d
        if pk-cum>dd: dd=pk-cum; t0,t1=p0,d
    n=len(r); m=sum(r)/n; sd=math.sqrt(sum((v-m)**2 for v in r)/n); yrs=(hi-lo).days/365.25
    return cum/yrs,dd,t0,t1,(cum/yrs)/(sd*math.sqrt(n/yrs))
D={"UJ02":leg("4H","USDJPY","02:00"),"EJ02":leg("4H","EURJPY","02:00"),"UJ04":leg("2H","USDJPY","04:00"),"EJ04":leg("2H","EURJPY","04:00"),"GJ04":leg("2H","GBPJPY","04:00"),"UJ05":leg("1H","USDJPY","05:00"),
"UJ0415":leg("1H","USDJPY","04:15"),"UJ0430":leg("1H","USDJPY","04:30"),"UJ0445":leg("1H","USDJPY","04:45"),"UJ0515":leg("1H","USDJPY","05:15",True),"UJ0545":leg("1H","USDJPY","05:45",True)}
print("== 1. Deriv: 通しの最大 DD(2012〜2026)")
for nm,ks in (("11 本",list(D)),("7 本",["EJ02","EJ04","UJ05","UJ0430","UJ0445","UJ0515","UJ0545"]),("今の 6 本",["UJ02","EJ02","UJ04","EJ04","GJ04","UJ05"])):
    L=[D[k] for k in ks]; a=st(L,A,B); b=st(L,B,Z); q=st(L,A,Z); print(nm,"通し DD %.1f"%q[1])
print("== 2. theoption: USDJPY 06:00 判定、直前 4 時間に下げた → HIGH。建てる時刻ごと(前半 → 後半)")
T=["%02d:%02d"%(h,m) for h in range(0,6) for m in (0,15,30,45)][:-1]
E={s:leg("EOD","USDJPY",s) for s in T}
for s in T:
    g=E[s]; w1=[x for d,x in g.items() if d<B]; w2=[x for d,x in g.items() if d>=B]; print(s,"%.1f(n%d) → %.1f(n%d)"%(pc(w1),len(w1),pc(w2),len(w2)),end=" | " if s[-2:]!="45" else "\n")
print()
def cor(a,b):
    ds=[d for d in a if d in b]; x=[a[d] for d in ds]; y=[b[d] for d in ds]; n=len(ds); mx=sum(x)/n; my=sum(y)/n
    return sum((u-mx)*(v-my) for u,v in zip(x,y))/n/math.sqrt(mx*(1-mx)*my*(1-my)),n
print("== 相関(同じ夜に両方が建った回)")
for a,b in (("00:00","02:00"),("00:00","05:00"),("02:00","05:00"),("02:00","02:15"),("02:00","02:30"),("02:00","03:00"),("02:00","04:00"),("04:00","04:15"),("04:00","04:30"),("04:00","05:00"),("04:30","05:30"),("00:00","01:00"),("00:00","03:00")):
    print(a,b,"%.2f(n%d)"%cor(E[a],E[b]),end=" | ")
print()
print("== 組み合わせ(1 夜の予算 = 1 を本数で等分、倍率 1.95)前半 → 後半: 年の利益 / 最大 DD / 利益÷ぶれ、通し DD")
PF=[("今の 3 本 00:00+02:00+05:00",["00:00","02:00","05:00"]),("1 本 00:00",["00:00"]),("1 本 02:00",["02:00"]),("1 本 05:00",["05:00"]),
("2 本 00:00+05:00",["00:00","05:00"]),("4 本 00:00+02:00+04:00+05:00",["00:00","02:00","04:00","05:00"]),
("6 本 毎正時 00〜05",["%02d:00"%h for h in range(6)]),("12 本 30 分おき",[s for s in T if s[-2:] in ("00","30")]),("23 本 15 分おき",T),
("3 本 02:00+03:30+05:00",["02:00","03:30","05:00"]),("3 本 04:30+05:00+05:30",["04:30","05:00","05:30"]),("6 本 03:00〜05:30 30 分おき",["03:00","03:30","04:00","04:30","05:00","05:30"]),
("3 本ずらし 00:15+02:15+05:15",["00:15","02:15","05:15"]),("今の 3 本を 2 つに割る 00:00/00:30+02:00/02:30+05:00/05:30",["00:00","00:30","02:00","02:30","05:00","05:30"])]
for nm,ks in PF:
    L=[E[k] for k in ks]; w=[1/len(L)]*len(L); a=st(L,A,B,0.95,w); b=st(L,B,Z,0.95,w); q=st(L,A,Z,0.95,w)
    print("%-44s 利益 %5.1f → %5.1f | DD %4.1f → %4.1f | 利益÷ぶれ %.2f → %.2f | 通し DD %4.1f"%(nm,a[0],b[0],a[1],b[1],a[4],b[4],q[1]))

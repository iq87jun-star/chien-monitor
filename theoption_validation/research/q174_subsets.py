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

import itertools
LG=[("UJ02 4H",leg("4H","USDJPY","02:00")),("EJ02 4H",leg("4H","EURJPY","02:00")),("UJ04 2H",leg("2H","USDJPY","04:00")),("EJ04 2H",leg("2H","EURJPY","04:00")),("GJ04 2H",leg("2H","GBPJPY","04:00")),("UJ05",leg("1H","USDJPY","05:00")),
("UJ0415",leg("1H","USDJPY","04:15")),("UJ0430",leg("1H","USDJPY","04:30")),("UJ0445",leg("1H","USDJPY","04:45")),("UJ0515冬",leg("1H","USDJPY","05:15",True)),("UJ0545冬",leg("1H","USDJPY","05:45",True))]
H=[(dt.date(2012,1,1),dt.date(2020,1,1)),(dt.date(2020,1,1),dt.date(2027,1,1))]
def st(legs,lo,hi):
    days=sorted({d for g in legs for d in g if lo<=d<hi}); cum=pk=dd=0
    for d in days:
        cum+=sum((PAY if g[d] else -1) for g in legs if d in g); pk=max(pk,cum); dd=max(dd,pk-cum)
    return cum/((hi-lo).days/365.25),dd
print("== 脚ごと(年の利益 / 最大 DD、前半 → 後半)")
for n,g in LG:
    a=st([g],*H[0]); b=st([g],*H[1]); w=lambda lo,hi:[x for d,x in g.items() if lo<=d<hi]
    print("%-9s 勝率 %.1f(n%d) → %.1f(n%d) | 利益 %5.1f → %5.1f | DD %4.1f → %4.1f"%(n,pc(w(*H[0])),len(w(*H[0])),pc(w(*H[1])),len(w(*H[1])),a[0],b[0],a[1],b[1]))
R=[]
for k in range(1,12):
    for cb in itertools.combinations(range(11),k):
        legs=[LG[i][1] for i in cb]; a=st(legs,*H[0]); b=st(legs,*H[1]); R.append((cb,a,b))
def show(t,rows):
    print("==",t)
    for cb,a,b in rows: print("%2d 本 利益 %5.1f → %5.1f | DD %5.1f → %5.1f | 利益÷DD %.2f → %.2f | %s"%(len(cb),a[0],b[0],a[1],b[1],a[0]/a[1] if a[1] else 0,b[0]/b[1] if b[1] else 0," ".join(LG[i][0] for i in cb)))
ok=[r for r in R if r[1][1]>0 and r[2][1]>0]
show("前半の 利益÷DD で選んだ上位 5(後半は答え合わせ)",sorted(ok,key=lambda r:-r[1][0]/r[1][1])[:5])
show("両方の期間の低いほうの 利益÷DD が高い上位 8",sorted(ok,key=lambda r:-min(r[1][0]/r[1][1],r[2][0]/r[2][1]))[:8])
show("全部の 11 本",[r for r in R if len(r[0])==11])
show("11 本から 1 本ぬく",[r for r in R if len(r[0])==10])
show("今の 6 本 / 追加の 5 本",[r for r in R if r[0] in ((0,1,2,3,4,5),(6,7,8,9,10))])

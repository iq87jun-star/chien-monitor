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
def leg(f,p,s): return dict(res.get((f,p,s,c,"HIGH"),[]))
U=lambda s,f="1H":leg(f,"USDJPY",s); E=lambda s,f="1H":leg(f,"EURJPY",s)
PF=[("A 1本 04:30",[U("04:30")]),("A' 1本 04:00(正時)",[U("04:00")]),
("B 15分おき3本 04:15-04:45",[U("04:15"),U("04:30"),U("04:45")]),
("C 15分おき4本 04:00-04:45",[U("04:00"),U("04:15"),U("04:30"),U("04:45")]),
("D 30分あけ2本 04:15+04:45",[U("04:15"),U("04:45")]),
("E 45分あけ2本 04:15+05:00",[U("04:15"),U("05:00")]),
("F 通貨2つ UJ+EJ 04:30",[U("04:30"),E("04:30")]),
("G 通貨×時刻 UJ04:15+EJ04:45",[U("04:15"),E("04:45")]),
("H 今の形 UJ 02:00(4H)+05:00",[U("02:00","4H"),U("05:00")]),
("I 今の形+04:30",[U("02:00","4H"),U("04:30"),U("05:00")]),
("J 15分おき7本 04:15-05:45",[U("0%d:%02d"%(h,m)) for h,m in ((4,15),(4,30),(4,45),(5,0),(5,15),(5,30),(5,45))])]
for lo,hi,nm in ((dt.date(2020,1,1),dt.date(2027,1,1),"答え合わせ 2020〜"),(dt.date(2012,1,1),dt.date(2020,1,1),"見つける期間 2012〜2019")):
    print("==",nm)
    for name,legs in PF:
        N=len(legs); days=sorted({d for g in legs for d in g if lo<=d<hi}); r=[]; nl=0;nw=0
        for d in days:
            x=0
            for g in legs:
                if d in g: x+=(PAY if g[d] else -1)/N; nl+=1; nw+=g[d]
            r.append(x)
        n=len(r); m=sum(r)/n; sd=math.sqrt(sum((v-m)**2 for v in r)/n); cum=pk=dd=0
        for v in r:
            cum+=v; pk=max(pk,cum); dd=max(dd,pk-cum)
        mon=collections.defaultdict(float)
        for d,v in zip(days,r): mon[(d.year,d.month)]+=v
        yrs=(hi-lo).days/365.25
        print("%-28s 夜 %4d | 勝率 %.1f%% | 年の利益 %5.1f | 1 夜のぶれ %.2f | 利益/ぶれ(年) %.2f | 最大の落ち込み %5.1f | 負けた夜 %.0f%% | 負けの月 %.0f%%"%(name,n,100*nw/nl,sum(r)/yrs,sd,(sum(r)/yrs)/(sd*math.sqrt(n/yrs)),dd,100*sum(1 for v in r if v<0)/n,100*sum(1 for v in mon.values() if v<0)/len(mon)))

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

D1=dt.date(2020,1,1)
def dst(d):
    y=d.year; a=dt.date(y,3,8); a+=dt.timedelta((6-a.weekday())%7); b=dt.date(y,11,1); b+=dt.timedelta((6-b.weekday())%7); return a<=d<b
f=lambda w:"%.0f(%d)"%(pc(w),len(w)) if len(w)>=30 else "-"
TH={"1H":(58,56),"2H":(59,58),"4H":(59,58),"EOD":(57,55),"15M":(59,57)}
for p in ("EURJPY","GBPJPY","USDJPY","AUDUSD","EURUSD","GBPUSD","USDCHF"):
  for fm in ("1H","2H","4H"):
    for c in ("直前240分 下げ","直前60分 下げ"):
      out=[]
      for hh in (0,1,2,3,4,5):
        for m in (0,15,30,45):
          s="%02d:%02d"%(hh,m); g=res.get((fm,p,s,c,"HIGH"),[])
          w1=[x for d,x in g if d<D1]; w2=[x for d,x in g if d>=D1]
          if len(w1)<200 or len(w2)<150: continue
          ok=pc(w1)>=TH[fm][0]-1 and pc(w2)>=TH[fm][1]
          if ok: out.append("%s %s→%s 夏%s/%s 冬%s/%s"%(s,f(w1),f(w2),f([x for d,x in g if d<D1 and dst(d)]),f([x for d,x in g if d>=D1 and dst(d)]),f([x for d,x in g if d<D1 and not dst(d)]),f([x for d,x in g if d>=D1 and not dst(d)])))
      if out: print(p,fm,c); [print("   ",o) for o in out]

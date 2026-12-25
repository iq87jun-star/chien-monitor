"""Q207: 日替わりをまたぐ形(水曜、NY 17:00 の 70 分前に建て、240 分後に判定)を、理屈の付け替え幅(金利差 × 値 × 3 日 ÷ 365、pip)の帯で分ける。
5 通貨(USDJPY・GBPJPY・AUDJPY・AUDUSD の下、EURUSD の上)。厳しい側と中値。金利差 2pp 以上の週だけ。
使い方: python3 -I q207_roll_step_size.py <FXCM(2016〜)> <FXCM(2012〜2016)> <policy_rates.json> <キャッシュ json(無ければ作る)>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
from zoneinfo import ZoneInfo
F1,F0,RT,CACHE=sys.argv[1:5]; RATES=json.load(open(RT))
LEGS=(("USDJPY","USD","JPY",True),("GBPJPY","GBP","JPY",True),("AUDJPY","AUD","JPY",True),("AUDUSD","AUD","USD",True),("EURUSD","USD","EUR",False))
OLD={"AUD":[["2011-12-07",4.25],["2012-05-02",3.75],["2012-06-06",3.5],["2012-10-03",3.25],["2012-12-05",3.0],["2013-05-08",2.75],["2013-08-07",2.5],["2015-02-04",2.25],["2015-05-06",2.0]],
     "USD":[["2008-12-17",0.25]],"JPY":[["2010-10-06",0.1]],"EUR":[["2011-12-14",0.25],["2012-07-11",0.0],["2014-06-11",-0.1],["2014-09-10",-0.2],["2015-12-09",-0.3]],"GBP":[["2009-03-06",0.5]]}
for c,v in OLD.items(): RATES[c]=sorted(v+[x for x in RATES[c] if x[0]>v[-1][0]])
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={l[0]:{} for l in LEGS}
    for p in X:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:13] in ("19","20","21","22","23","00") and r[0][14:16] in ("50","51","52"): X[p][r[0][:16]]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(p,t):
    for i in range(3):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def rate(c,d):
    v=None
    for ds,x in RATES[c]:
        if ds<=d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc; BANDS=((0,2.5,"2.5 未満"),(2.5,4,"2.5〜4"),(4,6,"4〜6"),(6,99,"6 以上"))
T=[]   # (日, 通貨, 帯, 厳しい側の勝ち, 中値の勝ち, 厳しい側の値幅 pip, 買値売値の差 pip, 付け替え幅 pip)
for p,hi,lo,put in LEGS:
    dg=3 if "JPY" in p else 5; pip=100 if "JPY" in p else 10000; d=dt.date(2012,1,2)
    while d<dt.date(2026,12,19):
        if d.weekday()==2:
            a,b=rate(hi,d),rate(lo,d)
            if a is not None and b is not None and a-b>=2.0:
                t0=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)-dt.timedelta(minutes=70); e=at(p,t0); x=at(p,t0+dt.timedelta(minutes=240))
                if e and x:
                    me,mx=(e[0]+e[1])/2,(x[0]+x[1])/2; step=(a-b)/100*me*3/365*pip
                    ws=(round(x[1],dg)<round(e[0],dg)) if put else (round(x[0],dg)>round(e[1],dg)); wm=(round(mx,dg)<round(me,dg)) if put else (round(mx,dg)>round(me,dg))
                    mv=((e[0]-x[1]) if put else (x[0]-e[1]))*pip; bi=[i for i,(l,h,_) in enumerate(BANDS) if l<=step<h][0]
                    T.append((d,p,bi,ws,wm,mv,(e[1]-e[0]+x[1]-x[0])/2*pip,step))
        d+=dt.timedelta(days=1)
f=lambda v:"%.1f%%(n%d)"%(100*sum(v)/len(v),len(v)) if v else "—"
print("帯ごと(厳しい側の勝率 / 中値の勝率 / 厳しい側の平均の値幅 / 買値と売値の差の平均)。分岐 56.0%(倍率 1.785)")
for bi,(l,h,nm) in enumerate(BANDS):
    g=[t for t in T if t[2]==bi]
    if not g: print(" 付け替え幅 %s pip: 該当なし"%nm); continue
    byd=collections.defaultdict(list)
    for t in g: byd[t[0]].append(t[3])
    dm=[sum(v)/len(v) for v in byd.values()]; q=sum(dm)/len(dm); sd=(sum((x-q)**2 for x in dm)/max(len(dm)-1,1))**0.5; z=(q-0.56)/(sd/math.sqrt(len(dm))) if sd else 0
    print(" 付け替え幅 %s pip: 本数 %s / 日単位 %.1f%%(%d 日、分岐との差の z %+.1f)| 中値 %s | 値幅 %+.1f pip | 差 %.1f pip"%(nm,f([t[3] for t in g]),100*q,len(dm),z,f([t[4] for t in g]),sum(t[5] for t in g)/len(g),sum(t[6] for t in g)/len(g)))
    for p in [l[0] for l in LEGS]:
        gp=[t for t in g if t[1]==p]
        if gp: print("      %s: %s | 中値 %s | 値幅 %+.1f | 差 %.1f | 期間 %s〜%s"%(p,f([t[3] for t in gp]),f([t[4] for t in gp]),sum(t[5] for t in gp)/len(gp),sum(t[6] for t in gp)/len(gp),min(t[0] for t in gp),max(t[0] for t in gp)))
print("USDJPY だけ・帯ごと:"," / ".join("%s %s"%(nm,f([t[3] for t in T if t[1]=="USDJPY" and t[2]==bi])) for bi,(_,_,nm) in enumerate(BANDS)))
print("今の USDJPY の付け替え幅: 金利差 2.75 × 162 円 = %.1f pip"%(2.75/100*162*3/365*100))

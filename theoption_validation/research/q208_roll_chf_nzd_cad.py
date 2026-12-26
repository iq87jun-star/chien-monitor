"""Q208: 日替わりをまたぐ形(水曜、NY 17:00 の 70 分前に建て、240 分後に判定)を、スイスフラン・NZ ドル・カナダドルの 16 の組で確かめる。
政策金利の差が 2.0pp 以上の週だけ。金利の高い側の通貨を売る向き(週ごとに決める)。厳しい側。比べる相手 = 同じ週の月・火・木。
使い方: python3 -I q208_roll_chf_nzd_cad.py <FXCM(2016〜)> <FXCM(2012〜2016)> <policy_rates.json> <policy_rates_chf_nzd_cad.json> <キャッシュ json(無ければ作る)>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
from zoneinfo import ZoneInfo
F1,F0,RT,RT2,CACHE=sys.argv[1:6]; RATES=json.load(open(RT)); RATES.update({k:v for k,v in json.load(open(RT2)).items() if k in("CHF","NZD","CAD")})
OLD={"AUD":[["2011-12-07",4.25],["2012-05-02",3.75],["2012-06-06",3.5],["2012-10-03",3.25],["2012-12-05",3.0],["2013-05-08",2.75],["2013-08-07",2.5],["2015-02-04",2.25],["2015-05-06",2.0]],
     "USD":[["2008-12-17",0.25]],"JPY":[["2010-10-06",0.1]],"EUR":[["2011-12-14",0.25],["2012-07-11",0.0],["2014-06-11",-0.1],["2014-09-10",-0.2],["2015-12-09",-0.3]],"GBP":[["2009-03-06",0.5]]}   # Q207 と同じ
for c,v in OLD.items(): RATES[c]=sorted(v+[x for x in RATES[c] if x[0]>v[-1][0]])
PAIRS="USDCHF EURCHF GBPCHF AUDCHF CADCHF NZDCHF NZDJPY NZDUSD NZDCAD AUDNZD EURNZD GBPNZD CADJPY USDCAD AUDCAD GBPCAD".split()
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in PAIRS}
    for p in X:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:13] in ("19","20","21","22","23","00") and r[0][14:16] in ("50","51","52"): X[p][r[0][:16]]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
if len(sys.argv)>6 and sys.argv[6]=="cache": sys.exit(0)
def at(p,t):
    for i in range(3):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def rate(c,d):   # 発表日の翌日から
    v=None
    for ds,x in RATES[c]:
        if ds<d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc; BANDS=((0,2.5,"2.5 未満"),(2.5,4,"2.5〜4"),(4,6,"4〜6"),(6,99,"6 以上")); BE=0.56
T=[]   # (日, 組, 曜日, 下か, 厳しい側の勝ち, 中値の勝ち, 付け替え幅 pip, 買値売値の差 pip, 金利差)
for p in PAIRS:
    b,q=p[:3],p[3:]; dg=3 if q=="JPY" else 5; pip=100 if q=="JPY" else 10000; d=dt.date(2012,1,2)
    while d<dt.date(2026,12,19):
        if d.weekday() in (0,1,2,3):
            rb,rq=rate(b,d),rate(q,d)
            if rb is not None and rq is not None and abs(round(rb-rq,3))>=2.0:
                put=rb>rq; t0=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)-dt.timedelta(minutes=70); e=at(p,t0); x=at(p,t0+dt.timedelta(minutes=240))
                if e and x:
                    me,mx=(e[0]+e[1])/2,(x[0]+x[1])/2; step=abs(rb-rq)/100*me*3/365*pip
                    ws=(round(x[1],dg)<round(e[0],dg)) if put else (round(x[0],dg)>round(e[1],dg)); wm=(round(mx,dg)<round(me,dg)) if put else (round(mx,dg)>round(me,dg))
                    T.append((d,p,d.weekday(),put,ws,wm,step,(e[1]-e[0]+x[1]-x[0])/2*pip,abs(rb-rq)))
        d+=dt.timedelta(days=1)
f=lambda v:"%.1f%%(n%d)"%(100*sum(v)/len(v),len(v)) if v else "—"
def z(v): n=len(v); return (sum(v)/n-BE)/math.sqrt(BE*(1-BE)/n) if n else 0
W=[t for t in T if t[2]==2]; O=[t for t in T if t[2]!=2]
print("組ごと(水曜・金利差 2.0 以上の週の全部・厳しい側)。分岐 56.0%"); res={}
for p in PAIRS:
    g=sorted([t for t in W if t[1]==p]); o=[t[4] for t in O if t[1]==p]
    if not g: print(" %s: 該当なし"%p); continue
    w=[t[4] for t in g]; h=len(w)//2; wr=sum(w)/len(w); orr=sum(o)/len(o) if o else 0; now=g[-1][0]>=dt.date(2026,11,1)
    ok=len(w)>=60 and wr>=0.62 and z(w)>=2.0 and sum(w[:h])/max(h,1)>=0.56 and sum(w[h:])/max(len(w)-h,1)>=0.56 and wr-orr>=0.08; res[p]=(ok,now,g[-1][3],g[-1][8])
    print(" %s: %s z %+.1f | 前半 %s 後半 %s | 月火木 %s(差 %+.1fpt)| 中値 %s | 下 %d 本・上 %d 本 | 幅 %.1f pip・差 %.1f pip | %s〜%s | %s%s"%(p,f(w),z(w),f(w[:h]),f(w[h:]),f(o),100*(wr-orr),f([t[5] for t in g]),sum(t[3] for t in g),sum(not t[3] for t in g),sum(t[6] for t in g)/len(g),sum(t[7] for t in g)/len(g),g[0][0],g[-1][0],"通過" if ok else "不通過","・今も 2.0 以上(%s・金利差 %.2f)"%("下" if g[-1][3] else "上",g[-1][8]) if now else ""))
byd=collections.defaultdict(list)
for t in W: byd[t[0]].append(t[4])
dm=[sum(v)/len(v) for v in byd.values()]; q_=sum(dm)/len(dm); sd=(sum((x-q_)**2 for x in dm)/(len(dm)-1))**0.5
print("16 組まとめ: 本数 %s / 日単位 %.1f%%(%d 日、分岐との差の z %+.1f)/ 月火木 %s"%(f([t[4] for t in W]),100*q_,len(dm),(q_-BE)/(sd/math.sqrt(len(dm))),f([t[4] for t in O])))
print("付け替え幅の帯ごと(16 組・水曜):")
for bi,(l,hh,nm) in enumerate(BANDS):
    g=[t for t in W if l<=t[6]<hh]; o=[t[4] for t in O if l<=t[6]<hh]
    print("  %s pip: %s | 月火木 %s | 中値 %s | 差 %.1f pip"%(nm,f([t[4] for t in g]),f(o),f([t[5] for t in g]),sum(t[7] for t in g)/len(g) if g else 0))
print("年ごと(16 組・水曜):"," ".join("%d:%s"%(y,f([t[4] for t in W if t[0].year==y])) for y in range(2012,2027)))
print("通過:",[p for p,v in res.items() if v[0]],"/ うち今も金利差 2.0 以上:",[(p,"下" if v[2] else "上",v[3]) for p,v in res.items() if v[0] and v[1]])

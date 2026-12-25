"""Q206: 日替わり(NY 17:00)の 70 分前に建ててまたぐ形を、検証に使っていない時期(AUDJPY 2012〜2016)と円以外の通貨(AUDUSD・EURUSD)で答え合わせ。
厳しい側(下 = 建て 買値・判定 売値、上 = 建て 売値・判定 買値)、同値は負け。金利差 2pp 以上の週だけ。
使い方: python3 -I q206_roll_other_eras.py <FXCM(2016〜)> <FXCM(2012〜2016)> <policy_rates.json> <キャッシュ json(無ければ作る)>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt
from zoneinfo import ZoneInfo
F1,F0,RT,CACHE=sys.argv[1:5]; RATES=json.load(open(RT)); P=("AUDJPY","AUDUSD","EURUSD")
# 2015-12 より前の政策金利(表に無い分。発表日の翌日から)。豪 = RBA のキャッシュレート、米 = 上限、日本 = 0.1、ユーロ = 預金金利
OLD={"AUD":[["2011-12-07",4.25],["2012-05-02",3.75],["2012-06-06",3.5],["2012-10-03",3.25],["2012-12-05",3.0],["2013-05-08",2.75],["2013-08-07",2.5],["2015-02-04",2.25],["2015-05-06",2.0]],
     "USD":[["2008-12-17",0.25]],"JPY":[["2010-10-06",0.1]],"EUR":[["2011-12-14",0.25],["2012-07-11",0.0],["2014-06-11",-0.1],["2014-09-10",-0.2],["2015-12-09",-0.3]]}
for c,v in OLD.items(): RATES[c]=sorted(v+[x for x in RATES[c] if x[0]>v[-1][0]])
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:13] in ("19","20","21","22","23","00") and r[0][14:16] in ("50","51","52","05","06","07"): X[p][r[0][:16]]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(p,t,side):
    for i in range(3):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v[side]
def rate(c,d):
    v=None
    for ds,x in RATES[c]:
        if ds<=d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc
def run(p,hi,lo,put,wd,ex,d0,d1):
    g=[]; d=d0; dg=3 if "JPY" in p else 5; pip=100 if "JPY" in p else 10000
    while d<d1:
        if d.weekday()==wd:
            a,b=rate(hi,d),rate(lo,d)
            if a is not None and b is not None and a-b>=2.0:
                t0=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)-dt.timedelta(minutes=70)
                e=at(p,t0,0 if put else 1); x=at(p,t0+dt.timedelta(minutes=ex),1 if put else 0)
                if e and x: g.append((d,(round(x,dg)<round(e,dg)) if put else (round(x,dg)>round(e,dg)),(e-x if put else x-e)*pip,a-b))
        d+=dt.timedelta(days=1)
    return g
f=lambda v:"%.1f%%(n%d)"%(100*sum(v)/len(v),len(v)) if v else "—"
CASES=(("(1) AUDJPY の下 2012-01〜2016-04","AUDJPY","AUD","JPY",True,dt.date(2012,1,2),dt.date(2016,5,1)),
       ("(2) AUDUSD の下 2012-01〜2015-04","AUDUSD","AUD","USD",True,dt.date(2012,1,2),dt.date(2015,5,1)),
       ("(3) EURUSD の上 米 − ユーロ 2pp 以上","EURUSD","USD","EUR",False,dt.date(2012,1,2),dt.date(2026,12,5)),
       ("(参考) AUDJPY の下 2016-05〜(Q202 と同じ時期)","AUDJPY","AUD","JPY",True,dt.date(2016,5,1),dt.date(2026,12,5)))
for nm,p,hi,lo,put,d0,d1 in CASES:
    print("==",nm)
    for lab,ex,be in (("(a) 135 分後",135,0.584),("(b) 240 分後",240,0.550)):
        g=run(p,hi,lo,put,2,ex,d0,d1); w=[x for _,x,_,_ in g]
        if not w: print("  ",lab,"該当なし"); continue
        q=sum(w)/len(w); z=(q-be)/math.sqrt(be*(1-be)/len(w)); oth=[x for wd in (0,1,3) for _,x,_,_ in run(p,hi,lo,put,wd,ex,d0,d1)]; h=len(w)//2
        yr={}
        for d,x,_,_ in g: yr.setdefault(d.year,[]).append(x)
        ok=ex==240 and q>be and z>=2.5 and q-sum(oth)/len(oth)>=0.10
        print("   %s(分岐 %.1f%%): %s z%+.1f | 前半 %s 後半 %s | 月火木 %s(差 %+.1fpt)| 平均 %+.1f pip(中央 %+.1f)| 期間 %s〜%s | 年 %s %s"%(lab,100*be,f(w),z,f(w[:h]),f(w[h:]),f(oth),100*(q-sum(oth)/len(oth)),
              sum(x[2] for x in g)/len(g),sorted(x[2] for x in g)[len(g)//2],g[0][0],g[-1][0]," ".join("%02d:%d(%d)"%(y%100,round(100*sum(v)/len(v)),len(v)) for y,v in sorted(yr.items())),"← 通過" if ok else ("" if ex==135 else "← 通らず")))

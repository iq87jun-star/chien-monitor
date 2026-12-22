"""Q201: 木曜ロールを、日替わり(NY 17:00)の 70 分前に建ててまたぐ形で見る(Deriv 向け。追補383)。
使い方: python3 -I q201_roll_pre_entry.py <FXCM(2016〜)> <FXCM(2012〜2016)> <policy_rates_usd_jpy.json> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
from zoneinfo import ZoneInfo
F1,F0,RT,CACHE=sys.argv[1:5]; RATES=json.load(open(RT))
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={}
    for fn in glob.glob(f"{F1}/USDJPY_*.csv.gz")+glob.glob(f"{F0}/USDJPY_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(fn,"rt")):
                if r[0][11:13] in ("19","20","21","22","23","00") and r[0][14:16] in ("50","51","52","05","06","07"): X[r[0][:16]]=(float(r[1]),float(r[5]))
        except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(t,side):
    for i in range(3):
        v=X.get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v[side] if side<2 else (v[0]+v[1])/2
def rate(c,d):
    v=None
    for ds,x in sorted(RATES[c]):
        if ds<=d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc
def run(wd,gate,exit_min,mode):
    g=[]; d=dt.date(2012,1,2)
    while d<=dt.date(2026,12,18):
        if d.weekday()==wd:
            a,b=rate("USD",d),rate("JPY",d); op=a is not None and b is not None and a-b>=2.0
            if op==gate:
                roll=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None); t0=roll-dt.timedelta(minutes=70)
                e=at(t0,{"mid":2,"bid":0,"strict":0}[mode]); x=at(t0+dt.timedelta(minutes=exit_min),{"mid":2,"bid":0,"strict":1}[mode])
                if e and x: g.append((d,round(x,3)<round(e,3),(x-e)*100))
        d+=dt.timedelta(days=1)
    return g
def f(v,be): n=len(v); q=sum(v)/n if n else float("nan"); return "%.1f%%(n%d, z%+.1f)"%(100*q,n,(q-be)/math.sqrt(be*(1-be)/n)) if n else "—"
for nm,ex,be in (("(a) 日替わりの 65 分後に判定(分岐 58.9%)",135,0.589),("(b) 4 時間後に判定(分岐 55.0%)",240,0.550)):
    print("==",nm)
    for mode,mn in (("mid","中値"),("bid","買値どうし"),("strict","厳しい側(建て 買値・判定 売値)")):
        g=run(2,True,ex,mode); w=[x for _,x,_ in g]; h=len(g)//2; last=[x for d,x,_ in g if d>=dt.date(2025,12,19)]; yr=collections.defaultdict(list)
        for d,x,_ in g: yr[d.year].append(x)
        ok=mode=="strict" and len(w)>=100 and (sum(w)/len(w)-be)/math.sqrt(be*(1-be)/len(w))>=2.5 and sum(w[:h])/h>be and sum(w[h:])/(len(w)-h)>be and last and sum(last)/len(last)>be
        print("  水曜・金利差あり %s: 全体 %s | 前半 %s 後半 %s | 直近 12 か月 %s | 平均 %+.1f pip | 年 %s %s"%(mn,f(w,be),f(w[:h],be),f(w[h:],be),f(last,be),sum(p for *_,p in g)/len(g)," ".join("%02d:%d(%d)"%(y%100,round(100*sum(v)/len(v)),len(v)) for y,v in sorted(yr.items())),"← 合格" if ok else ""))
    for wd,wn in ((0,"月"),(1,"火"),(3,"木")):
        g=run(wd,True,ex,"strict"); print("  比べる相手 %s曜・金利差あり(厳しい側): %s | 平均 %+.1f pip"%(wn,f([x for _,x,_ in g],be),sum(p for *_,p in g)/len(g)))
    g=run(2,False,ex,"strict"); print("  比べる相手 水曜・金利差なし(厳しい側): %s | 平均 %+.1f pip"%(f([x for _,x,_ in g],be),sum(p for *_,p in g)/len(g)))

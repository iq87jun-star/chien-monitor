"""Q209: Deriv の 7 本に、ロールの 7 本(金利差 2.0 以上の週だけ・逆向きの 7 本が開いている朝は見送り)を同じ賭け金で足した全体。落ち込み 30 万円に合わせた賭け金での成績(診断)。
使い方: python3 -I q209_portfolio_all_rolls.py <q204 キャッシュ> <q207 キャッシュ> <q208 キャッシュ> <EURJPY キャッシュ> <policy_rates.json> <policy_rates_chf_nzd_cad.json> [円/ドル=160]
"""
import sys,json,datetime as dt,statistics,random
from zoneinfo import ZoneInfo
X=json.load(open(sys.argv[1])); C={}
for f in sys.argv[2:5]: C.update(json.load(open(f)))
RATES=json.load(open(sys.argv[5])); RATES.update(json.load(open(sys.argv[6]))); YEN=float(sys.argv[7]) if len(sys.argv)>7 else 160.0
OLD={"AUD":[["2011-12-07",4.25],["2012-05-02",3.75],["2012-06-06",3.5],["2012-10-03",3.25],["2012-12-05",3.0],["2013-05-08",2.75],["2013-08-07",2.5],["2015-02-04",2.25],["2015-05-06",2.0]],
     "USD":[["2008-12-17",0.25]],"JPY":[["2010-10-06",0.1]],"EUR":[["2011-12-14",0.25],["2012-07-11",0.0],["2014-06-11",-0.1],["2014-09-10",-0.2],["2015-12-09",-0.3]],"GBP":[["2009-03-06",0.5]]}
for c,v in OLD.items(): RATES[c]=sorted(v+[x for x in RATES[c] if x[0]>v[-1][0]])
key=lambda t:t.strftime("%Y%m%d%H%M"); mid=lambda v:(v[0]+v[1])/2
def dst(d):
    y=d.year; a=dt.date(y,3,8); a+=dt.timedelta((6-a.weekday())%7); b=dt.date(y,11,1); b+=dt.timedelta((6-b.weekday())%7); return a<=d<b
L={}   # 7 本(q204・q205 と同じ作り)
for p in ("USDJPY","EURJPY"):
    Xp=X[p]; lim=3*statistics.median([v[1]-v[0] for k,v in Xp.items() if k[-2:]=="00"]); d=dt.date(2012,1,2)
    while d<dt.date(2026,12,19):
        j=d+dt.timedelta(days=1)
        if j.weekday() in (1,2,3,4):
            for h in range(15,21):
                for m in (0,15,30,45):
                    t=dt.datetime(d.year,d.month,d.day,h,m); a=Xp.get(key(t)); r=Xp.get(key(t-dt.timedelta(hours=4)))
                    if not a or not r or a[1]-a[0]>lim or r[1]-r[0]>lim or not round(mid(a),3)<round(mid(r),3): continue
                    for du in (60,120,240):
                        te=t+dt.timedelta(minutes=du)
                        if (te.hour,te.minute)>(21,45): continue
                        b=Xp.get(key(te))
                        if b and b[1]-b[0]<=lim: L.setdefault((p,"%02d:%02d"%(h-15,m),du),{})[j]=round(mid(b),3)>round(mid(a),3)
        d+=dt.timedelta(days=1)
U,E="USDJPY","EURJPY"; winter=lambda g:{d:x for d,x in g.items() if not dst(d-dt.timedelta(days=1))}
SEVEN={"EJ02":(E,2,0,240,L[(E,"02:00",240)]),"EJ04":(E,4,0,120,L[(E,"04:00",120)]),"UJ05":(U,5,0,60,L[(U,"05:00",60)]),"UJ0430":(U,4,30,60,L[(U,"04:30",60)]),
       "UJ0445":(U,4,45,60,L[(U,"04:45",60)]),"UJ0515":(U,5,15,60,winter(L[(U,"05:15",60)])),"UJ0545":(U,5,45,60,winter(L[(U,"05:45",60)]))}
def rate(c,d):
    v=None
    for ds,x in RATES[c]:
        if ds<d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); UT=dt.timezone.utc
def at(p,t):
    for i in range(3):
        v=C[p].get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
ROLLS=(("USDJPY","USD","JPY",True),("GBPJPY","GBP","JPY",True),("AUDJPY","AUD","JPY",True),("EURJPY","EUR","JPY",True),("EURUSD","USD","EUR",False),("USDCHF","USD","CHF",True),("GBPCHF","GBP","CHF",True))
R={}; SKIP={}
for p,hi,lo,put in ROLLS:
    g={}; sk=0; dg=3 if "JPY" in p else 5; d=dt.date(2012,1,2)
    while d<dt.date(2026,12,19):
        if d.weekday()==2:
            a,b=rate(hi,d),rate(lo,d)
            if a is not None and b is not None and round(a-b,3)>=2.0:
                tn=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY)-dt.timedelta(minutes=70); t0=tn.astimezone(UT).replace(tzinfo=None); j=d+dt.timedelta(days=1); em=(t0.hour+9)%24*60+t0.minute   # 建てる時刻(JST の分)
                e=at(p,t0); x=at(p,t0+dt.timedelta(minutes=240))
                if e and x:
                    if put and any(sym==p and j in gg and hh*60+mm<=em<hh*60+mm+du for sym,hh,mm,du,gg in SEVEN.values()): sk+=1   # 同じ通貨の上が開いている朝は見送り
                    else: g[j]=(round(x[1],dg)<round(e[0],dg)) if put else (round(x[0],dg)>round(e[1],dg))
        d+=dt.timedelta(days=1)
    R[p]=g; SKIP[p]=sk
print("ロール(見送りの後・厳しい側):"," / ".join("%s %s%.1f%%(n%d、見送り %d)"%(p,"" ,100*sum(g.values())/len(g),len(g),SKIP[p]) if g else "%s 該当なし"%p for p,g in R.items()))
A=dt.date(2012,1,1); Z=dt.date(2027,1,1)
def series(pay7,rolls,flip=0.0,seed=0):
    rnd=random.Random(seed); legs=[(g,pay7(du)) for _,_,_,du,g in SEVEN.values()]; day={}
    for g,p in legs:
        for d,w in g.items(): day[d]=day.get(d,0)+(p if w else -1)
    for rp in rolls:
        for d,w in R[rp].items():
            if w and flip and rnd.random()<flip/ (sum(R[rp].values())/len(R[rp])): w=False
            day[d]=day.get(d,0)+(0.785 if w else -1)
    return day
def stat(day,lo,hi):
    ds=sorted(d for d in day if lo<=d<hi); cum=pk=dd=0.0; worst=0.0; yr={}
    for d in ds:
        x=day[d]; cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); worst=min(worst,x); yr[d.year]=yr.get(d.year,0)+x
    return cum/((hi-lo).days/365.25),dd,worst,yr
HI=lambda du:0.819; LO=lambda du:0.819 if du==240 else 0.786
SETS=(("7 本だけ",()),("+ USDJPY のロール",("USDJPY",)),("+ 今出る 5 本(USDJPY・GBPJPY・AUDJPY・USDCHF・GBPCHF)",("USDJPY","GBPJPY","AUDJPY","USDCHF","GBPCHF")),("+ 全部 7 本(EURJPY・EURUSD も金利差がある時は出る)",tuple(p for p,*_ in ROLLS)))
PER=(("通し 2012〜",A,Z),("2020〜",dt.date(2020,1,1),Z),("2023〜",dt.date(2023,1,1),Z))
for pn,pay7 in (("7 本 = 低い水準(2 時間以下 1.786)",LO),("7 本 = 高い水準 1.819",HI)):
    print("==",pn,"/ ロール 1.785 / 1 ドル %.0f 円"%YEN)
    for sn,rl in SETS:
        day=series(pay7,rl); full=stat(day,A,Z); stake=300000/full[1]
        print(" [%s] 通しの落ち込み %.1f 本ぶん → 1 脚 %.0f 円(約 %.0f ドル)"%(sn,full[1],stake,stake/YEN))
        for nm,lo,hi in PER:
            r=stat(day,lo,hi); ys=[v for y,v in r[3].items()]; 
            print("     %s: 年の利益 %.1f 本 = %.0f 万円 / 落ち込み %.1f 本 = %.0f 万円 / 最悪の年 %.0f 万円(%d)/ 最悪の夜 %.1f 万円 / マイナスの年 %d / %d"%(nm,r[0],r[0]*stake/1e4,r[1],r[1]*stake/1e4,min(ys)*stake/1e4,min(r[3],key=r[3].get),r[2]*stake/1e4,sum(1 for v in ys if v<0),len(ys)))
        if rl:
            for fl in (0.05,0.10):
                rs=[]
                for sd in range(200):
                    dy=series(pay7,rl,fl,sd); f=stat(dy,A,Z); st=300000/f[1]; r3=stat(dy,dt.date(2023,1,1),Z); rs.append((f[0]*st/1e4,r3[0]*st/1e4,st))
                rs.sort(); m=rs[100]; print("     ロールの勝率 −%dpt(200 通りの中央): 通しの年の利益 %.0f 万円 / 2023〜 %.0f 万円 / 1 脚 %.0f 円"%(fl*100,m[0],statistics.median(x[1] for x in rs),statistics.median(x[2] for x in rs)))
    day=series(pay7,SETS[3][1]); r=stat(day,A,Z); print(" 年ごと(全部・本):"," ".join("%d:%+.0f"%(y,v) for y,v in sorted(r[3].items())))
    d7=series(pay7,()); r7=stat(d7,A,Z); print(" 年ごと(7 本だけ・本):"," ".join("%d:%+.0f"%(y,v) for y,v in sorted(r7[3].items())))
both=[d for d in R["USDJPY"]]; n=0
days=sorted(set().union(*[set(g) for g in R.values()])); allL=sum(1 for d in days if sum(1 for g in R.values() if d in g)>=3 and all(not g[d] for g in R.values() if d in g)); multi=sum(1 for d in days if sum(1 for g in R.values() if d in g)>=3)
print("ロールが 3 本以上出た朝 %d のうち、全部負け %d(%.1f%%)"%(multi,allL,100*allL/max(multi,1)))

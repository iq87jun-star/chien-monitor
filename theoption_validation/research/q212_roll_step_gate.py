"""Q212: ロールの形で、金利差 0.5 以上 2.0 未満の週(これまで数えていない)を、付け替え幅(pip)の帯で分ける。NZD を除く 15 組。
使い方: python3 -I q212_roll_step_gate.py <q207 キャッシュ> <q208 キャッシュ> <EURJPY キャッシュ> <policy_rates.json> <policy_rates_chf_nzd_cad.json>
"""
import sys,json,math,datetime as dt,collections
from zoneinfo import ZoneInfo
C={}
for f in sys.argv[1:4]: C.update(json.load(open(f)))
RATES=json.load(open(sys.argv[4])); RATES.update(json.load(open(sys.argv[5])))
OLD={"AUD":[["2011-12-07",4.25],["2012-05-02",3.75],["2012-06-06",3.5],["2012-10-03",3.25],["2012-12-05",3.0],["2013-05-08",2.75],["2013-08-07",2.5],["2015-02-04",2.25],["2015-05-06",2.0]],
     "USD":[["2008-12-17",0.25]],"JPY":[["2010-10-06",0.1]],"EUR":[["2011-12-14",0.25],["2012-07-11",0.0],["2014-06-11",-0.1],["2014-09-10",-0.2],["2015-12-09",-0.3]],"GBP":[["2009-03-06",0.5]]}
for c,v in OLD.items(): RATES[c]=sorted(v+[x for x in RATES[c] if x[0]>v[-1][0]])
PAIRS="USDJPY GBPJPY AUDJPY EURJPY CADJPY EURUSD AUDUSD USDCHF EURCHF GBPCHF AUDCHF CADCHF USDCAD AUDCAD GBPCAD".split(); BE=0.56
def at(p,t):
    for i in range(3):
        v=C[p].get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def rate(c,d):
    v=None
    for ds,x in RATES[c]:
        if ds<d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); U=dt.timezone.utc; BANDS=((0,1.5,"1.5 未満"),(1.5,2.5,"1.5〜2.5"),(2.5,99,"2.5 以上")); T=[]
for p in PAIRS:
    b,q=p[:3],p[3:]; dg=3 if q=="JPY" else 5; pip=100 if q=="JPY" else 10000; d=dt.date(2012,1,2)
    while d<dt.date(2026,12,19):
        if d.weekday() in (0,1,2,3):
            rb,rq=rate(b,d),rate(q,d)
            if rb is not None and rq is not None:
                gp=abs(round(rb-rq,3))
                if 0.5<=gp<2.0:
                    put=rb>rq; t0=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)-dt.timedelta(minutes=70); e=at(p,t0); x=at(p,t0+dt.timedelta(minutes=240))
                    if e and x and e[1]>e[0] and x[1]>x[0]:
                        step=gp/100*(e[0]+e[1])/2*3/365*pip; ws=(round(x[1],dg)<round(e[0],dg)) if put else (round(x[0],dg)>round(e[1],dg))
                        T.append((d,p,d.weekday(),ws,step,(e[1]-e[0]+x[1]-x[0])/2*pip,gp))
        d+=dt.timedelta(days=1)
f=lambda v:"%.1f%%(n%d)"%(100*sum(v)/len(v),len(v)) if v else "—"
def dayz(g):
    byd=collections.defaultdict(list)
    for t in g: byd[t[0]].append(t[3])
    dm=[sum(v)/len(v) for v in byd.values()]
    if len(dm)<2: return 0,0,len(dm)
    q=sum(dm)/len(dm); sd=(sum((x-q)**2 for x in dm)/(len(dm)-1))**0.5; return q,(q-BE)/(sd/math.sqrt(len(dm))) if sd else 0,len(dm)
W=[t for t in T if t[2]==2]; O=[t for t in T if t[2]!=2]
print("金利差 0.5 以上 2.0 未満の水曜・厳しい側・分岐 56.0%(買値 < 売値 の行だけ)")
for l,h,nm in BANDS:
    g=sorted(t for t in W if l<=t[4]<h); o=[t[3] for t in O if l<=t[4]<h]
    if not g: print(" 幅 %s: 該当なし"%nm); continue
    q,z,nd=dayz(g); ds=sorted({t[0] for t in g}); mdl=ds[len(ds)//2]; a=[t[3] for t in g if t[0]<mdl]; b=[t[3] for t in g if t[0]>=mdl]
    print(" 幅 %s pip: %s / 日単位 %.1f%%(%d 日、z %+.1f)/ 前半 %s 後半 %s(境 %s)/ 月火木 %s(差 %+.1fpt)/ 買値売値の差 %.1f pip"%(nm,f([t[3] for t in g]),100*q,nd,z,f(a),f(b),mdl,f(o),100*(sum(t[3] for t in g)/len(g)-sum(o)/max(len(o),1)),sum(t[5] for t in g)/len(g)))
    for p in PAIRS:
        gp=[t for t in g if t[1]==p]
        if gp: print("      %s: %s 金利差 %.2f〜%.2f %s〜%s"%(p,f([t[3] for t in gp]),min(t[6] for t in gp),max(t[6] for t in gp),min(t[0] for t in gp),max(t[0] for t in gp)))
g=[t for t in W if t[4]>=2.5]; print("幅 2.5 以上の年ごと:"," ".join("%d:%s"%(y,f([t[3] for t in g if t[0].year==y])) for y in range(2012,2027) if [1 for t in g if t[0].year==y]))
print("幅 − 差 で分ける(水曜・全部の幅): "," / ".join("%s %s"%(nm,f([t[3] for t in W if lo<=t[4]-t[5]<hi])) for lo,hi,nm in ((-99,0.5,"0.5 未満"),(0.5,1.5,"0.5〜1.5"),(1.5,99,"1.5 以上"))))

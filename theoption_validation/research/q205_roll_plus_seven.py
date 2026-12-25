"""Q205: 木曜ロール(水曜の夜、NY 17:00 の 70 分前に USDJPY の下)を Deriv の本口座の 7 本に足した場合の全体の比べ。
7 本は q204 と同じ作り、ロールは q201 と同じ作り(厳しい側 = 建て 買値・判定 売値、同値は負け、金利差 2pp 以上の週だけ)。
使い方: python3 -I q205_roll_plus_seven.py <q204 のキャッシュ> <q201 のキャッシュ> <policy_rates_usd_jpy.json>
"""
import sys,json,math,datetime as dt,statistics
from zoneinfo import ZoneInfo
X=json.load(open(sys.argv[1])); R=json.load(open(sys.argv[2])); RATES=json.load(open(sys.argv[3]))
key=lambda t:t.strftime("%Y%m%d%H%M"); mid=lambda v:(v[0]+v[1])/2
def dst(d):
    y=d.year; a=dt.date(y,3,8); a+=dt.timedelta((6-a.weekday())%7); b=dt.date(y,11,1); b+=dt.timedelta((6-b.weekday())%7); return a<=d<b
L={}
for p in ("USDJPY","EURJPY"):
    Xp=X[p]; lim=3*statistics.median([v[1]-v[0] for k,v in Xp.items() if k[-2:]=="00"]); d=dt.date(2012,1,2)
    while d<dt.date(2026,12,5):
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
U,E="USDJPY","EURJPY"
def winter(g): return {d:x for d,x in g.items() if not dst(d-dt.timedelta(days=1))}
D={"EJ02":(L[(E,"02:00",240)],240),"EJ04":(L[(E,"04:00",120)],120),"UJ05":(L[(U,"05:00",60)],60),"UJ0430":(L[(U,"04:30",60)],60),
   "UJ0445":(L[(U,"04:45",60)],60),"UJ0515":(winter(L[(U,"05:15",60)]),60),"UJ0545":(winter(L[(U,"05:45",60)]),60)}
def at(t,side):
    for i in range(3):
        v=R.get((t+dt.timedelta(minutes=i)).strftime("%m/%d/%Y %H:%M"))
        if v: return v[side]
def rate(c,d):
    v=None
    for ds,x in sorted(RATES[c]):
        if ds<=d.isoformat(): v=x
    return v
NY=ZoneInfo("America/New_York"); UT=dt.timezone.utc
def roll(exit_min):
    g={}; d=dt.date(2012,1,2)
    while d<dt.date(2026,12,5):
        if d.weekday()==2:
            a,b=rate("USD",d),rate("JPY",d)
            if a is not None and b is not None and a-b>=2.0:
                t0=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(UT).replace(tzinfo=None)-dt.timedelta(minutes=70)
                e=at(t0,0); x=at(t0+dt.timedelta(minutes=exit_min),1)
                if e and x: g[d+dt.timedelta(days=1)]=round(x,3)<round(e,3)
        d+=dt.timedelta(days=1)
    return g
RA,RB=roll(135),roll(240)
print("ロール: (a) n%d 勝率 %.1f%% / (b) n%d 勝率 %.1f%% / 金利差のある期間 %s 〜 %s"%(len(RA),100*sum(RA.values())/len(RA),len(RB),100*sum(RB.values())/len(RB),min(RA),max(RA)))
gate=sorted(RA); G1=(dt.date(2018,6,14),dt.date(2019,10,31)); G2=(dt.date(2022,7,28),dt.date(2027,1,1))  # 金利差 2pp 以上の実際の期間(点検で直した)
print("  年ごとの本数:",{y:sum(1 for d in RA if d.year==y) for y in sorted({d.year for d in RA})})
A=dt.date(2012,1,1); B=dt.date(2020,1,1); Z=dt.date(2027,1,1)
def run(pay7,extra,spans):
    legs=[(g,pay7(du)) for g,du in D.values()]+extra; days=sorted({d for g,_ in legs for d in g if any(lo<=d<hi for lo,hi in spans)})
    cum=pk=dd=0.0; worst=0.0
    for d in days:
        x=sum((p if g[d] else -1) for g,p in legs if d in g); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); worst=min(worst,x)
    yrs=sum((hi-lo).days for lo,hi in spans)/365.25; return cum/yrs,dd,worst
HI=lambda du:0.819; LO=lambda du:0.819 if du==240 else 0.786
SP=(("通し",[(A,Z)]),("見つける期間 〜2019",[(A,B)]),("答え合わせ 2020〜",[(B,Z)]),("金利差のある時期だけ",[G1,G2]))
for pn,pay7 in (("7 本 = 高い水準 1.819",HI),("7 本 = 低い水準(2 時間以下 1.786)",LO)):
    print("==",pn)
    for sn,sp in SP:
        base=run(pay7,[],sp); print("  [%s] 7 本だけ: 年の利益 %.1f、落ち込み %.1f、利益÷落ち込み %.2f、最悪の夜 %.2f"%(sn,base[0],base[1],base[0]/base[1],base[2]))
        for en,ex in (("+ (a) 65 分後・1.713",[(RA,0.713)]),("+ (b) 4 時間後・1.785",[(RB,0.785)]),("+ (a)(b) 両方",[(RA,0.713),(RB,0.785)])):
            r=run(pay7,ex,sp); ok=r[0]>base[0] and r[1]<=1.05*base[1] and r[0]/r[1]>=base[0]/base[1]
            print("      %s: 年の利益 %.1f(%+.1f)、落ち込み %.1f(%.2f 倍)、利益÷落ち込み %.2f、最悪の夜 %.2f %s"%(en,r[0],r[0]-base[0],r[1],r[1]/base[1],r[0]/r[1],r[2],"○" if ok else "×"))
# 連動: ロールのある朝の 7 本の合計の符号とロールの勝敗
for nm,g in (("(a)",RA),("(b)",RB)):
    both=[(sum((0.819 if h[d] else -1) for h,_ in D.values() if d in h),g[d]) for d in g if any(d in h for h,_ in D.values())]
    n=len(both); ll=sum(1 for s,w in both if s<0 and not w); sl=sum(1 for s,w in both if s<0); rl=sum(1 for s,w in both if not w)
    print("連動 %s: 7 本も出た朝 %d / %d、7 本が負けの朝 %d、ロールの負け %d、両方負け %d(独立なら %.1f)"%(nm,n,len(g),sl,rl,ll,sl*rl/n if n else 0))
    wl=[w for d,w in g.items() if not any(d in h for h,_ in D.values())]; print("   7 本が出なかった朝のロール: n%d 勝率 %.1f%%"%(len(wl),100*sum(wl)/max(len(wl),1)))

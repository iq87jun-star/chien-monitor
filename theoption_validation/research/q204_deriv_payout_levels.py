"""Q204: Deriv の倍率が 2 つの水準(約 1.819 / 約 1.786)に分かれている。本口座の 7 本の 15 年の見積もりを倍率ごとに出し直す。
作りは q179 と同じ(中値、直前 4 時間に下げた夜だけ、同値は負け、幅の広い回は除く、火〜金の朝)。
使い方: python3 -I q204_deriv_payout_levels.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ json(無ければ作る)>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,statistics
F1,F0,CACHE=sys.argv[1:4]; P=("USDJPY","EURJPY","GBPJPY"); MINS=("00","15","30","45")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if not r or not r[0][:2].isdigit(): continue
                    m=r[0][14:16]
                    if m in MINS: X[p].setdefault(r[0][6:10]+r[0][0:2]+r[0][3:5]+r[0][11:13]+m,(float(r[1]),float(r[5])))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
A=dt.date(2012,1,1); B=dt.date(2020,1,1); Z=dt.date(2027,1,1)
key=lambda t:t.strftime("%Y%m%d%H%M"); mid=lambda v:(v[0]+v[1])/2
def dst(d):
    y=d.year; a=dt.date(y,3,8); a+=dt.timedelta((6-a.weekday())%7); b=dt.date(y,11,1); b+=dt.timedelta((6-b.weekday())%7); return a<=d<b
L={}
for p in P:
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
HI,LO=0.819,0.786
CASES=(("(a) 全部 1.82(これまでの前提)",lambda du:0.82),("(b) 4 時間 1.819・2 時間以下 1.786",lambda du:HI if du==240 else LO),
       ("(c) 全部 1.786(悪い側)",lambda du:LO),("(d) 全部 1.819",lambda du:HI))
def run(pay,lo,hi):
    days=sorted({d for g,_ in D.values() for d in g if lo<=d<hi}); cum=pk=dd=0.0; worst=0.0
    for d in days:
        x=sum((pay(du) if g[d] else -1) for g,du in D.values() if d in g); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); worst=min(worst,x)
    return cum/((hi-lo).days/365.25),dd,worst
print("脚ごと(勝率 前半 → 後半、本数/年、損益分岐 1.819 = 54.98% / 1.786 = 55.99%)")
for k,(g,du) in D.items():
    w0=[x for d,x in g.items() if A<=d<B]; w1=[x for d,x in g.items() if B<=d<Z]
    print("  %-7s %3d 分: %.1f%%(n%d)→ %.1f%%(n%d)、年 %.0f 本"%(k,du,100*sum(w0)/len(w0),len(w0),100*sum(w1)/len(w1),len(w1),len(g)/15.0))
print("7 本の合計(賭け金 1 本 = 1)")
base=None
for nm,pay in CASES:
    a=run(pay,A,B); b=run(pay,B,Z); c=run(pay,A,Z)
    if base is None: base=(a,b,c)
    print("  %s: 年の利益 %.1f → %.1f(通し %.1f、前提比 %+.0f%% / %+.0f%%)、最大の落ち込み %.1f → %.1f(通し %.1f)、利益÷落ち込み %.2f → %.2f、最悪の夜 %.2f"%(
        nm,a[0],b[0],c[0],100*(a[0]/base[0][0]-1),100*(b[0]/base[1][0]-1),a[1],b[1],c[1],a[0]/a[1],b[0]/b[1],c[2]))

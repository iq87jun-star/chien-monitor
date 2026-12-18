"""Q176: Deriv で判定の時刻をずらす形と建てる時刻をずらす形の比べ。落ち込み 30 にそろえた年の利益。
使い方: python3 -I q176_exit_stagger.py <キャッシュ json(q174 と同じ)>
"""
import sys,json,math,datetime as dt,collections,statistics
X=json.load(open(sys.argv[1])); PAY=0.82; A=dt.date(2012,1,1); B=dt.date(2020,1,1); Z=dt.date(2027,1,1)
key=lambda t:t.strftime("%Y%m%d%H%M"); mid=lambda v:(v[0]+v[1])/2; DUR=(15,30,45,60,90,120,180,240)
def dst(d):
    y=d.year; a=dt.date(y,3,8); a+=dt.timedelta((6-a.weekday())%7); b=dt.date(y,11,1); b+=dt.timedelta((6-b.weekday())%7); return a<=d<b
L={}
for p in ("USDJPY","EURJPY","GBPJPY"):
    Xp=X[p]; lim=3*statistics.median([v[1]-v[0] for k,v in Xp.items() if k[-2:]=="00"]); d=dt.date(2012,1,2)
    while d<dt.date(2026,12,5):
        j=d+dt.timedelta(days=1)                       # 建てる JST の日(00:00〜05:45 JST = 前日 15:00〜20:45 UTC)
        if j.weekday() in (1,2,3,4):
            for h in range(15,21):
                for m in (0,15,30,45):
                    t=dt.datetime(d.year,d.month,d.day,h,m); a=Xp.get(key(t)); r=Xp.get(key(t-dt.timedelta(hours=4)))
                    if not a or not r or a[1]-a[0]>lim or r[1]-r[0]>lim or not round(mid(a),3)<round(mid(r),3): continue
                    for du in DUR:
                        te=t+dt.timedelta(minutes=du)
                        if (te.hour,te.minute)>(21,45): continue
                        b=Xp.get(key(te))
                        if b and b[1]-b[0]<=lim: L.setdefault((p,"%02d:%02d"%(h-15,m),du),{})[j]=round(mid(b),3)>round(mid(a),3)
        d+=dt.timedelta(days=1)
def st(legs,lo,hi):
    days=sorted({d for g in legs for d in g if lo<=d<hi}); cum=pk=dd=0
    for d in days:
        cum+=sum((PAY if g[d] else -1) for g in legs if d in g); pk=max(pk,cum); dd=max(dd,pk-cum)
    return cum/((hi-lo).days/365.25),dd
def rat(legs,lo,hi): p,d=st(legs,lo,hi); return p/d if d>0 else 0
def show(nm,ks):
    g=[L[k] for k in ks]; a=st(g,A,B); b=st(g,B,Z); c=st(g,A,Z); n=sum(len(x) for x in g)/14.9
    print("%-34s %2d 本 年 %3.0f 回 | 利益÷DD 前半 %.2f 後半 %.2f 通し %.2f | DD30 のときの年の利益 %5.1f(1 本の額 %.2f)| 元の利益 %5.1f DD %5.1f"%(nm,len(ks),n,a[0]/a[1],b[0]/b[1],c[0]/c[1],30*c[0]/c[1],30/c[1],c[0],c[1]))
    return b[0]/b[1]
U="USDJPY"; hm=lambda s:int(s[:2])*60+int(s[3:])
fam={"(a) 建てをずらす 1H 04:15〜05:45":[(U,s,60) for s in ("04:15","04:30","04:45","05:00","05:15","05:30","05:45")],
"(b) 判定をずらす 02:00 建て":[(U,"02:00",d) for d in (60,120,180,240)],"(c) 判定をずらす 04:00 建て":[(U,"04:00",d) for d in (30,60,90,120)],
"(d) 両方 正時の建て×正時の判定":[(U,"%02d:00"%h,(e-h)*60) for h in (2,3,4,5) for e in range(h+1,7) if (e-h)*60 in DUR],
"(e) 今の 6 本":[(U,"02:00",240),("EURJPY","02:00",240),(U,"04:00",120),("EURJPY","04:00",120),("GBPJPY","04:00",120),(U,"05:00",60)],
"(参考) 7 本(追補341)":[("EURJPY","02:00",240),("EURJPY","04:00",120),(U,"05:00",60),(U,"04:30",60),(U,"04:45",60),(U,"05:15",60),(U,"05:45",60)]}
print("脚の数",len(L)); R={nm:show(nm,ks) for nm,ks in fam.items()}
cand=[k for k,g in L.items() if sum(1 for d in g if d<B)>=200 and 100*sum(x for d,x in g.items() if d<B)/sum(1 for d in g if d<B)>=57]
print("(f) の候補の脚",len(cand)); sel=[]; best=0
while len(sel)<12:
    sc=[(rat([L[k] for k in sel+[c]],A,B),c) for c in cand if c not in sel]; r,c=max(sc)
    if r<=best: break
    best=r; sel.append(c)
print("(f) 選ばれた脚:"," / ".join("%s %s %d分"%k for k in sel)); R["(f)"]=show("(f) 前半だけで選んだ組",sel)
x=max(R["(b) 判定をずらす 02:00 建て"],R["(c) 判定をずらす 04:00 建て"])/R["(a) 建てをずらす 1H 04:15〜05:45"]; print("判定: (b)(c) の良いほう ÷ (a) = %.2f(後半)"%x)
print("== 判定の時刻ごとの勝率(USDJPY、前半 → 後半、回数は後半)")
for s in ("02:00","04:00","04:30"):
    o=[]
    for du in DUR:
        g=L.get((U,s,du))
        if g: w1=[x for d,x in g.items() if d<B]; w2=[x for d,x in g.items() if d>=B]; o.append("%d分 %.0f→%.0f(%d)"%(du,100*sum(w1)/len(w1),100*sum(w2)/len(w2),len(w2)))
    print(s,"建て:"," | ".join(o))
def cor(a,b):
    ds=[d for d in a if d in b]; x=[a[d] for d in ds]; y=[b[d] for d in ds]; n=len(ds); mx=sum(x)/n; my=sum(y)/n
    return sum((u-mx)*(v-my) for u,v in zip(x,y))/n/math.sqrt(mx*(1-mx)*my*(1-my))
print("相関 02:00 建て 60分×240分 %.2f / 120分×240分 %.2f / 04:00 建て 30分×120分 %.2f / 60分×120分 %.2f"%(cor(L[(U,"02:00",60)],L[(U,"02:00",240)]),cor(L[(U,"02:00",120)],L[(U,"02:00",240)]),cor(L[(U,"04:00",30)],L[(U,"04:00",120)]),cor(L[(U,"04:00",60)],L[(U,"04:00",120)])))

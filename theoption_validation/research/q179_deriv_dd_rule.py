"""Q179: 落ち込みで半分にする決まりを Deriv の夜の円の脚に当てはめる。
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

U,E,Gp="USDJPY","EURJPY","GBPJPY"
def winter(g): return {d:x for d,x in g.items() if not dst(d-dt.timedelta(days=1))}
D={"UJ02":L[(U,"02:00",240)],"EJ02":L[(E,"02:00",240)],"UJ04":L[(U,"04:00",120)],"EJ04":L[(E,"04:00",120)],"GJ04":L[(Gp,"04:00",120)],"UJ05":L[(U,"05:00",60)],
"UJ0415":L[(U,"04:15",60)],"UJ0430":L[(U,"04:30",60)],"UJ0445":L[(U,"04:45",60)],"UJ0515":winter(L[(U,"05:15",60)]),"UJ0545":winter(L[(U,"05:45",60)])}
def series(ks):
    days=sorted({d for k in ks for d in D[k]}); return [(d,sum((PAY if D[k][d] else -1) for k in ks if d in D[k])) for d in days]
def run(S,lo,hi,line=None):
    cum=pk=dd=0.0; pc_=pp=0.0; half=False; tot=0.0; nh=0; n=0
    for d,x in S:
        if not lo<=d<hi: continue
        v=x*(0.5 if half else 1.0); n+=1; nh+=half; tot+=v; cum+=v; pk=max(pk,cum); dd=max(dd,pk-cum)
        pc_+=x; pp=max(pp,pc_); q=pp-pc_
        if line: half=True if q>line else False if q<=line/2 else half
    return tot/((hi-lo).days/365.25),dd,100*nh/max(n,1)
cnt=0; tot_=0
for nm,ks in (("今の 6 本",["UJ02","EJ02","UJ04","EJ04","GJ04","UJ05"]),("11 本",list(D)),("7 本",["EJ02","EJ04","UJ05","UJ0430","UJ0445","UJ0515","UJ0545"])):
    S=series(ks); a0=run(S,A,B); b0=run(S,B,Z); c0=run(S,A,Z); print("== %s 決まりなし: 利益÷DD 前半 %.2f 後半 %.2f | 通し 年の利益 %.1f DD %.1f"%(nm,a0[0]/a0[1],b0[0]/b0[1],c0[0],c0[1]))
    for f in (0.25,0.35,0.5):
        ln=f*a0[1]; a=run(S,A,B,ln); b=run(S,B,Z,ln); c=run(S,A,Z,ln); ra=(a[0]/a[1])/(a0[0]/a0[1]); rb=(b[0]/b[1])/(b0[0]/b0[1]); ok=ra>=1.1 and rb>=1.1; cnt+=ok; tot_+=1
        print("   線 %2.0f%%(%.1f): 利益÷DD 前半 %.2f(%.2f 倍)後半 %.2f(%.2f 倍)| 通し 年の利益 %.1f DD %.1f(半分の日 %2.0f%%)→ %s"%(100*f,ln,a[0]/a[1],ra,b[0]/b[1],rb,c[0],c[1],c[2],"有効" if ok else "不確か" if (ra>=1.1 or rb>=1.1) else "効かない"))
print("有効の数 %d / %d"%(cnt,tot_))

"""Q177: 判定の時刻を動かさず、建てる時刻を分ける形を、月曜の円クロス・AUDUSD 月曜・夜の円(通貨を足す)に当てはめる。
使い方: python3 -I q177_entry_split_other_legs.py <キャッシュ json(q174 と同じ)>
"""
import sys,json,math,datetime as dt,collections,statistics
X=json.load(open(sys.argv[1])); A=dt.date(2012,1,1); B=dt.date(2020,1,1); Z=dt.date(2027,1,1)
key=lambda t:t.strftime("%Y%m%d%H%M"); mid=lambda v:(v[0]+v[1])/2; J9=dt.timedelta(hours=9)
LIM={p:3*statistics.median([v[1]-v[0] for k,v in X[p].items() if k[-2:]=="00"]) for p in X}
def q(p,t):
    v=X[p].get(key(t)); return v if v and v[1]-v[0]<=LIM[p] else None
def judge(p,t):   # 21:00 UTC(= 06:00 JST)。無ければ 20:59
    v=X[p].get(key(t)) or X[p].get(key(t-dt.timedelta(minutes=1))); return v
def leg(p,wd,hm,jh,cond=None,nextday=True):
    """JST の曜日 wd(複数可)の hm に建て、次に来る jh:00 JST で判定。日付の鍵は判定の JST の日。"""
    g={}; dg=3 if "JPY" in p else 5; d=dt.date(2012,1,2)
    while d<dt.date(2026,12,5):
        if d.weekday() in wd:
            tj=dt.datetime(d.year,d.month,d.day,hm[0],hm[1]); t=tj-J9; a=q(p,t)
            ej=dt.datetime(d.year,d.month,d.day,jh); ej+=dt.timedelta(days=1) if ej<=tj else dt.timedelta(0)
            b=judge(p,ej-J9) if jh==6 else q(p,ej-J9)
            if a and b:
                ok=True
                if cond=="down4h":
                    r=q(p,t-dt.timedelta(hours=4)); ok=bool(r) and round(mid(a),dg)<round(mid(r),dg)
                if ok: g[ej.date()]=round(mid(b),dg)>round(mid(a),dg)
        d+=dt.timedelta(days=1)
    return g
def st(legs,lo,hi,pay,w):
    days=sorted({d for g in legs for d in g if lo<=d<hi}); cum=pk=dd=0
    for d in days:
        cum+=sum(w*(pay if g[d] else -1) for g in legs if d in g); pk=max(pk,cum); dd=max(dd,pk-cum)
    return cum/((hi-lo).days/365.25),dd
def wr(g,lo,hi): w=[x for d,x in g.items() if lo<=d<hi]; return (100*sum(w)/len(w),len(w)) if w else (float("nan"),0)
def cmp(title,base,sets,pay):
    print("--",title); nb=sum(len(g) for g in base); rb=None
    for nm,L in sets:
        w=nb/sum(len(g) for g in L); a=st(L,A,B,pay,w); b=st(L,B,Z,pay,w); c=st(L,A,Z,pay,w); r=(a[0]/a[1] if a[1] else 0,b[0]/b[1] if b[1] else 0)
        if rb is None: rb=r
        v="" if r is rb else (" → 成績向上" if rb[0]>0 and rb[1]>0 and r[0]>=1.2*rb[0] and r[1]>=1.2*rb[1] else (" → 不確か" if (rb[0]>0 and r[0]>=1.2*rb[0]) or (rb[1]>0 and r[1]>=1.2*rb[1]) or (rb[0]<=0 or rb[1]<=0) else " → 効果なし"))
        print("  %-34s 1 本の額 %.2f | 年の利益 %5.1f → %5.1f | DD %5.1f → %5.1f(通し %5.1f)| 利益÷DD %.2f → %.2f%s"%(nm,w,a[0],b[0],a[1],b[1],c[1],r[0],r[1],v))
print("== (1) 月曜の円クロス HIGH → 火曜 06:00 判定(条件なし、倍率 1.95)")
HRS=[(0,h) for h in range(8,24)]+[(1,h) for h in range(0,6)]
for p in ("EURJPY","USDJPY","GBPJPY"):
    M={(wd,h):leg(p,(wd,),(h,0),6) for wd,h in HRS}
    print(p,"建てる時刻ごとの勝率(前半→後半):"," ".join("%s%02d %.0f→%.0f"%("月" if wd==0 else "火",h,wr(M[(wd,h)],A,B)[0],wr(M[(wd,h)],B,Z)[0]) for wd,h in HRS))
    cmp(p+" 総額を 16:00 の 1 本と同じにそろえる",[M[(0,16)]],[("1 本 月 16:00",[M[(0,16)]]),("3 本 10:00・16:00・22:00",[M[(0,10)],M[(0,16)],M[(0,22)]]),("6 本 08:00 から 3 時間おき",[M[(0,8)],M[(0,11)],M[(0,14)],M[(0,17)],M[(0,20)],M[(0,23)]]),("毎正時 22 本",list(M.values()))],0.95)
print("== (2) AUDUSD 月曜 → 11:00 判定 HIGH(倍率 1.90)")
Q={m:leg("AUDUSD",(0,),(10,m),11) for m in (0,15,30,45)}
print("建てる時刻ごとの勝率(前半→後半):"," ".join("10:%02d %.1f(n%d)→%.1f(n%d)"%(m,*wr(Q[m],A,B),*wr(Q[m],B,Z)) for m in Q))
cmp("総額を 10:00 の 1 本と同じにそろえる",[Q[0]],[("1 本 10:00",[Q[0]]),("2 本 10:00・10:30",[Q[0],Q[30]]),("4 本 15 分おき",list(Q.values()))],0.90)
print("== (3) 夜の円の戻り(直前 4 時間に下げた → HIGH、06:00 判定、火〜金、倍率 1.95)")
N={(p,h):leg(p,(1,2,3,4),(h,0),6,"down4h") for p in ("USDJPY","EURJPY","GBPJPY") for h in (0,2,5)}
for k,g in N.items(): print("  %s %02d:00 勝率 %.1f(n%d) → %.1f(n%d)"%(k[0],k[1],*wr(g,A,B),*wr(g,B,Z)))
U=[N[("USDJPY",h)] for h in (0,2,5)]; E=[N[("EURJPY",h)] for h in (0,2,5)]; G=[N[("GBPJPY",h)] for h in (0,2,5)]
cmp("総額を USDJPY の 3 本と同じにそろえる",U,[("USDJPY 3 本(本番の形)",U),("+EURJPY で 6 本",U+E),("+GBPJPY で 6 本",U+G),("3 通貨 9 本",U+E+G),("EURJPY だけ 3 本",E),("GBPJPY だけ 3 本",G)],0.95)

"""Q170: 本番の夜の脚(USDJPY 00:00・02:00・05:00、直前 4 時間に下げた日だけ HIGH、06:00 JST 判定)を、判定の朝がゴトー日かどうかで分ける。
使い方: python3 -I q170_night_gotobi.py <q163 のキャッシュ> <to_live.py のある場所>
"""
import sys,json,math,datetime as dt,statistics,collections
X=json.load(open(sys.argv[1])); sys.path.insert(0,sys.argv[2]); import to_live as L
def at(p,t,back=False):
    for i in ((0,-1,-2) if back else (0,1,2)):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
def pc(w): return 100*sum(w)/len(w) if w else float("nan")
def f(w): return "%.1f%%(n%d)"%(pc(w),len(w))
def dz(a,b):
    pa,pb=sum(a)/len(a),sum(b)/len(b); return (pa-pb)/math.sqrt(pa*(1-pa)/len(a)+pb*(1-pb)/len(b))
mid=lambda v:(v[0]+v[1])/2; D1=dt.date(2020,1,1)
def legs(p,hours):
    lim=3*statistics.median([v[1]-v[0] for k,v in X[p].items() if k[-2:]=="00"]); out=[]; d=dt.date(2012,1,2)
    while d<dt.date(2026,12,5):
        for jh in hours:
            h=(jh-9)%24; t=dt.datetime(d.year,d.month,d.day,h); jd=(t+dt.timedelta(hours=9)).date()   # jd = 判定の朝の日付(00:00〜05:00 建て)
            if jd.weekday()>=5 or jd.weekday()==0: continue
            a,r=at(p,t),at(p,t-dt.timedelta(hours=4)); b=at(p,dt.datetime(d.year,d.month,d.day,21),True)
            if not a or not r or not b or a[1]-a[0]>lim or r[1]-r[0]>lim or not mid(a)<mid(r): continue
            out.append((jd,jh,round(mid(b),3)>round(mid(a),3),L.is_gotobi(jd)))
        d+=dt.timedelta(days=1)
    return out
for p,hours in (("USDJPY",(0,2,5)),("EURJPY",(2,4)),("GBPJPY",(4,))):
    R=legs(p,hours)
    for jh in hours+(None,):
        g=[x for x in R if jh is None or x[1]==jh]; a=[x[2] for x in g if x[3]]; b=[x[2] for x in g if not x[3]]
        a1=[x[2] for x in g if x[3] and x[0]<D1]; b1=[x[2] for x in g if not x[3] and x[0]<D1]; a2=[x[2] for x in g if x[3] and x[0]>=D1]; b2=[x[2] for x in g if not x[3] and x[0]>=D1]
        print(p,"まとめ" if jh is None else "%02d:00"%jh,"ゴトー日",f(a),"それ以外",f(b),"差 %+.1f(z%+.1f)"%(pc(a)-pc(b),dz(a,b)),"| 前 %+.1f(%s 対 %s) 後 %+.1f(%s 対 %s)"%(pc(a1)-pc(b1),f(a1),f(b1),pc(a2)-pc(b2),f(a2),f(b2)))
    if p=="USDJPY":
        day=collections.defaultdict(list)
        for jd,jh,w,gt in R: day[(jd,gt)].append(w)
        a=[sum(v)/len(v) for (jd,gt),v in day.items() if gt]; b=[sum(v)/len(v) for (jd,gt),v in day.items() if not gt]
        sa,sb=statistics.pstdev(a),statistics.pstdev(b); print("  日単位(同じ夜を 1 日に): ゴトー日 %.1f%%(%d 日) それ以外 %.1f%%(%d 日) 差の z %+.1f"%(100*sum(a)/len(a),len(a),100*sum(b)/len(b),len(b),(sum(a)/len(a)-sum(b)/len(b))/math.sqrt(sa*sa/len(a)+sb*sb/len(b))))
        for kind in ("25 日","月末",None):
            pass

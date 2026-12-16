"""Q160: 月曜 16:00 JST EURJPY HIGH(Q157)を休む日 / Q161: 木曜ロール(Q156)の強弱。買値、同値は負け。
使い方: python3 -I q160_161_conditions.py <q157 のキャッシュ> <q154c のキャッシュ> <rates_tbl.py のある場所> <to_live.py のある場所> <cb_meetings.csv> <events_boj.csv>
"""
import sys,json,csv,math,datetime as dt
from zoneinfo import ZoneInfo
C157,C154,RD,TL,CB,BOJ=sys.argv[1:7]
sys.path.insert(0,RD); sys.path.insert(0,TL); import rates_tbl as R, rates_old as RO, to_live as L
X=json.load(open(C157)); Y=json.load(open(C154)); NY=ZoneInfo("America/New_York"); U=dt.timezone.utc
def g(D,p,t,back=False,n=4):
    for i in range(6 if back else n):
        v=D[p].get((t+dt.timedelta(minutes=(-i if back else i))).strftime("%m/%d/%Y %H:%M"))
        if v: return v
def pr(v): n=len(v); return "%.1f%%(n%d)"%(100*sum(v)/n,n) if n else "-"
def cmp(name,rows,flag):
    a=[w for d,w in rows if flag(d)]; b=[w for d,w in rows if not flag(d)]; h=rows[len(rows)//2][0]
    if not a: print(name,"該当なし"); return
    pa,pb=sum(a)/len(a),sum(b)/len(b); z=(pa-pb)/math.sqrt(pa*(1-pa)/len(a)+pb*(1-pb)/len(b)) if 0<pa<1 else float("nan")
    a1=[w for d,w in rows if flag(d) and d<h]; a2=[w for d,w in rows if flag(d) and d>=h]; b1=[w for d,w in rows if not flag(d) and d<h]; b2=[w for d,w in rows if not flag(d) and d>=h]
    print(name,"該当",pr(a),"残り",pr(b),"差の z %+.1f"%z,"| 前半 該当",pr(a1),"残り",pr(b1),"| 後半 該当",pr(a2),"残り",pr(b2))
def nth(y,m,wd,n): a=dt.date(y,m,1); return a+dt.timedelta(days=(wd-a.weekday())%7+7*(n-1))
def us_hol(d):
    y=d.year; s={nth(y,1,0,3),nth(y,2,0,3),nth(y,9,0,1),nth(y,10,0,2)}; m=dt.date(y,5,31); s.add(m-dt.timedelta(days=m.weekday()))
    for mm,dd in ((1,1),(7,4),(11,11),(12,25),(6,19)):
        x=dt.date(y,mm,dd); s.add(x+dt.timedelta(days=1) if x.weekday()==6 else x)
    return d in s
rows=[]; d=dt.date(2012,1,2)
while d<=dt.date(2026,12,4):
    if d.weekday()==0:
        a=g(X,"EURJPY",dt.datetime(d.year,d.month,d.day,7)); b=g(X,"EURJPY",dt.datetime(d.year,d.month,d.day,21),back=True)
        if a and b: rows.append((d,round(b[0],3)>round(a[0],3)))
    d+=dt.timedelta(days=1)
print("== Q160 月曜 16:00 EURJPY HIGH 全体",pr([w for _,w in rows]))
cmp("(a) ゴトー日の月曜",rows,L.is_gotobi); cmp("(b) 日本の祝日の月曜",rows,L.is_jp_holiday)
cmp("(c) 翌日が日本の祝日",rows,lambda d: L.is_jp_holiday(d+dt.timedelta(days=1))); cmp("(d) 米国の祝日の月曜",rows,us_hol)
def rate(c,d):
    v=None
    for ds,x in sorted(list(RO.RATES_OLD.get(c,[]))+list(R.RATES[c])):
        if ds<=d.isoformat(): v=x
    return v
boj=set(r[0] for r in csv.reader(open(BOJ)) if r and r[0][:2]=="20"); fomc=set(r[1] for r in csv.reader(open(CB)) if r and r[0]=="FOMC")
def wk(d,S): m=d-dt.timedelta(days=d.weekday()); return any((m+dt.timedelta(days=i)).isoformat() in S for i in range(5))
def jp_wk(d): m=d-dt.timedelta(days=d.weekday()); return any(L.is_jp_holiday(m+dt.timedelta(days=i)) for i in range(5))
def month_end(d):
    k=0; x=d
    while True:
        x+=dt.timedelta(days=1)
        if x.month!=d.month: break
        if x.weekday()<5: k+=1
    return k<=2
rr=[]; d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()==2:
        a,b=rate("USD",d),rate("JPY",d)
        if a is not None and b is not None and a-b>=2.0:
            roll=dt.datetime(d.year,d.month,d.day,17,0,tzinfo=NY).astimezone(U).replace(tzinfo=None)
            e=g(Y,"USDJPY",roll+dt.timedelta(minutes=5),n=3); x=g(Y,"USDJPY",roll+dt.timedelta(minutes=65),n=3)
            if e and x: rr.append((d,round(x[0],3)<round(e[0],3)))
    d+=dt.timedelta(days=1)
print("== Q161 木曜ロール USDJPY 下 全体",pr([w for _,w in rr]),rr[0][0],"〜",rr[-1][0])
cmp("(a) 日本の祝日のある週",rr,jp_wk); cmp("(b) 日銀の会合の週",rr,lambda d: wk(d,boj)); cmp("(c) FOMC の週(2016〜)",[x for x in rr if x[0].year>=2016],lambda d: wk(d,fomc)); cmp("(d) 月末の 3 営業日",rr,month_end)

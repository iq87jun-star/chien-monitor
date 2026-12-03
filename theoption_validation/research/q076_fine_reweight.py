"""Q076: v1.33(月曜 ×0.75・仲値 ×1.25)を起点に、配分を 1 つずつ動かす。4 秒早い開始の上乗せは入れない。最大DD を v1.33 と同じに揃えた月平均で比べる。
使い方: python3 -I q076_fine_reweight.py <USDJPY bid 時間足> <ask> <q067 キャッシュ> <research の場所> <FXCM の置き場> <gspc.json> <q075 キャッシュ>
"""
import sys,os,json,math,collections,datetime as dt
HERE=sys.argv[4]; Q75=sys.argv[7]
src=open(os.path.join(HERE,"full_form_v132.py"),encoding="utf-8").read(); g={}; exec(src[:src.index("UJ=collections.defaultdict(float)")],g)
M,driver,pf=g["M"],g["driver"],g["pf"]
UJ={k:collections.defaultdict(float) for k in (1,4,6)}; d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        x=dt.datetime(d.year,d.month,d.day,21); j=M.get(x)
        if j:
            for k in (1,4,6):
                e=x-dt.timedelta(hours=k); p=M.get(e); q=M.get(e-dt.timedelta(hours=4))
                if p and q and p<q and j!=p:
                    dr=driver(e-dt.timedelta(hours=4),e); m=1.0 if dr is None else (1.25 if dr else 0.75)
                    UJ[k][str((e+dt.timedelta(hours=9)).date())]+=10000*m*(0.95 if j>p else -1)
    d+=dt.timedelta(days=1)
rest=src[src.index("# USDCHF 月末"):src.index("rows,me=pf.load()")]; g["UJ"]={}; exec(rest,g); CHF,spx_up=g["CHF"],g["spx_up"]
rows,me=pf.load()
G=["月曜","EURGBP","AUDJPY02","仲値","UJ00","UJ02","UJ05","月末3","USDCHF","仲値2段","仲値AUD"]
C={x:collections.defaultdict(float) for x in G}
def nk(dd,w,st,po,c,tier3):
    k=1.0
    if c is not None:
        k=1.4 if c else 0.4
        if tier3:
            s=spx_up(dd)
            if s is not None: k={2:1.5,1:1.0,0:0.0}[int(bool(c))+int(bool(s))]
    s_=st*k; return s_*(po-1) if w else -s_
for i,dd,w,st,po,c in rows:
    if i.endswith("_NK"): C["仲値"][dd]+=nk(dd,w,st,po,c,True); C["仲値2段"][dd]+=nk(dd,w,st,po,c,False); continue
    gname="月曜" if i.endswith("_N6") else "EURGBP" if i.startswith("EURGBP") else "AUDJPY02"
    k=(1.25 if c else 0.75) if (gname=="月曜" and c is not None) else 1.0   # AUDJPY 02:00 の強弱は元の記録どおり(portfolio.py と同じ扱い)
    s_=st*k; C[gname][dd]+=s_*(po-1) if w else -s_
for p,dd,w,m in me: C["月末3"][dd]+=10000*0.9 if w else -10000
for k,name in ((6,"UJ00"),(4,"UJ02"),(1,"UJ05")):
    for dd,v in UJ[k].items(): C[name][dd]+=v
for dd,w in CHF.items(): C["USDCHF"][dd]+=15000*0.9 if w else -15000
# AUDJPY の仲値(q075 の読み方)
X=json.load(open(Q75)); U={r[1]:r for r in rows if r[0]=="USDJPY_NK"}
def px(d_,hm):
    kk=dt.date.fromisoformat(d_).strftime("%m/%d/%Y")+" "+hm; a=X["AUDUSD"].get(kk); u=X["USDJPY"].get(kk); return a*u if a and u else None
for d_,r in U.items():
    e=px(d_,"00:55"); j=px(d_,"01:05"); q=px(d_,"00:30")
    if e and j and e!=j and d_<="2026-08-31": C["仲値AUD"][d_]+=nk(d_,j<e,r[3],1.85,(e>q) if q else None,True)
days=sorted(set(d_ for x in G for d_ in C[x] if "2016-12"<=d_<"2026-09")); V={x:[C[x].get(d_,0.0) for d_ in days] for x in G}; h="2021-12"
def stat(wt,lo="0",hi="9"):
    cum=pk=dd=0.0; mon=collections.defaultdict(float)
    for n,d_ in enumerate(days):
        if not lo<=d_<hi: continue
        x=sum(w*V[k][n] for k,w in wt.items() if w); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[d_[:7]]+=x
    return cum/len(mon),dd,min(mon.values()),sum(v<0 for v in mon.values())
BASE={"月曜":0.75,"EURGBP":1,"AUDJPY02":1,"仲値":1.25,"UJ00":1,"UJ02":1,"UJ05":1,"月末3":1,"USDCHF":1,"仲値2段":0,"仲値AUD":0}
b=stat(BASE); sc0=2.02; DD0=b[1]*sc0; e1=stat(BASE,"0",h); e2=stat(BASE,h,"9"); E1=e1[0]/e1[1]; E2=e2[0]/e2[1]
print("v1.33(上乗せなし): 月 %d DD %d 最悪月 %d マイナス月 %d | 効率 前半 %.3f 後半 %.3f"%(b[0]*sc0,DD0,b[2]*sc0,b[3],E1,E2))
def show(name,ch):
    wt=dict(BASE); wt.update(ch); m,dd,wm,neg=stat(wt); sc=DD0/dd; a=stat(wt,"0",h); c=stat(wt,h,"9"); ok=a[0]/a[1]>=E1 and c[0]/c[1]>=E2
    print("%s | 全体 ×%.2f 月 %d(%+.1f%%)最悪月 %d マイナス月 %d | 効率 前半 %.3f 後半 %.3f %s"%(name.ljust(26),sc,m*sc,100*(m/dd/(b[0]/b[1])-1),wm*sc,neg,a[0]/a[1],c[0]/c[1],"○" if ok else "×")); return m*sc,ok
tests=[("(a) USDCHF ×1.5",{"USDCHF":1.5}),("(b) 月末 3 本 ×1.5",{"月末3":1.5}),("(c) USDJPY 00:00 ×0.5",{"UJ00":0.5}),("(d) USDJPY 05:00 ×1.5",{"UJ05":1.5}),("(e) AUDJPY 02:00 ×0.5",{"AUDJPY02":0.5}),("(f) 月曜 ×0.6",{"月曜":0.6}),("(g) 仲値を 2 段に",{"仲値":0,"仲値2段":1.25}),("(h) 仲値に AUDJPY",{"仲値AUD":1.25}),("(i) EURGBP ×0.5",{"EURGBP":0.5})]
passed={}
for name,ch in tests:
    m,ok=show(name,ch)
    if ok and m>=b[0]*sc0*1.02: passed.update(ch)
print("候補を合わせた形:",passed)
if passed: show("合わせた形",passed)
import itertools
keys=[(n,c) for n,c in tests]
best=[]
for r_ in (2,3):
    for combo in itertools.combinations(tests,r_):
        ch={}
        for n,c in combo: ch.update(c)
        wt=dict(BASE); wt.update(ch); m,dd,_,_=stat(wt); a=stat(wt,"0",h); c2=stat(wt,h,"9")
        if a[0]/a[1]>=E1 and c2[0]/c2[1]>=E2: best.append((m*DD0/dd," + ".join(n[:3] for n,c in combo)))
best.sort(reverse=True); print("2〜3 個の組み合わせ(前半・後半とも改善)上位:",[(round(x),n) for x,n in best[:6]])

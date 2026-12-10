"""Q149: 今の本番(v1.49 = 合格の 10 本 × 2.23 + 落ち込みで半分にする決まり)に、Q148 の仲値のフィルター(直近 30 日のふだんの日が上げ優勢なら仲値を半分)を足した場合の 15 年の成績。
 落ち込みの 1 位・2 位、月平均、最悪の月を、フィルターなしと並べる。2 位を 50 万円に合わせた倍率も。q141_stop_rules.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,io,contextlib
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q141_stop_rules.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q141_stop_rules.py")
with contextlib.redirect_stdout(io.StringIO()): exec(src[:src.index('print("N1 仲値')])
K=1.36; hist=[]; d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<5 and not L.is_gotobi(d):
        u=[]
        for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
            b,c=at(p,T(d,0,55)),at(p,T(d,1,5))
            if b and c: u.append(c>b)
        if u: hist.append((d,sum(u)/len(u)))
    d+=dt.timedelta(days=1)
def drift(day,N=30):
    r=[u for dd,u in hist if 0<(day-dd).days<=N]; return None if len(r)<N*0.4 else sum(r)/len(r)
D0=D
def with_filter(th):
    D2=collections.defaultdict(lambda: collections.defaultdict(lambda:[0,0,0.0]))
    for ds,gs in D0.items():
        dr=drift(dt.date.fromisoformat(ds)) if th else None
        for g,x in gs.items(): D2[ds][g]=[x[0],x[1],x[2]*(0.5 if (g=="仲値" and dr is not None and dr>th) else 1.0)]
    return D2
def d1(X_):
    def r(s,k,g):
        if g!="全体": return 1.0
        dd=s["paper_pk"]-s["paper_cum"]
        if dd>X_*1e4: s["half"]=True
        elif dd<X_*0.5e4: s["half"]=False
        return 0.5 if s["half"] else 1.0
    return r
def eps(S_):
    out=[]; cum=pk=0.0; cur=0.0; st=None; best=None
    for k,x in S_:
        cum+=x
        if cum>=pk:
            if cur: out.append((cur,st,best))
            cur=0.0; pk=cum; st=k
        elif pk-cum>cur: cur=pk-cum; best=k
    if cur: out.append((cur,st,best))
    return sorted(out,reverse=True)
for lab,th in (("v1.49(フィルターなし)",None),("v1.49 + 仲値のフィルター(30 日・55%)",0.55),("v1.49 + 仲値のフィルター(30 日・60%)",0.60)):
    D=with_filter(th); S_=[(k,x*K) for k,x in run(d1(20))]; t=summ(S_); e=eps(S_)
    print("== %s(全体 2.23)"%lab)
    print("   15 年: 月 %.1f 万 | 落ち込み 1 位 %.1f 万(%s〜%s)/ 2 位 %.1f 万(%s〜%s)/ 3 位 %.1f 万 | 最悪の月 %.1f 万 | マイナスの月 %d"%(t[0]/1e4,e[0][0]/1e4,e[0][1][:7],e[0][2][:7],e[1][0]/1e4,e[1][1][:7],e[1][2][:7],e[2][0]/1e4,t[2]/1e4,t[3]))
    for n,a,b in PERS[1:]+(("直近 3 年","2023-09","9"),):
        x=summ(S_,a,b); print("   %s: 月 %.1f 万 落ち込み %.1f 万 最悪の月 %.1f 万"%(n,x[0]/1e4,x[1]/1e4,x[2]/1e4))
    sc=50e4/e[1][0]; print("   2 位を 50 万円に合わせると: 全体 %.2f(今の %.2f 倍)→ 月 %.1f 万 | 1 位 %.1f 万 | 最悪の月 %.1f 万 | 40 万円超の落ち込み %d 回"%(2.23*sc,sc,t[0]*sc/1e4,e[0][0]*sc/1e4,t[2]*sc/1e4,sum(v*sc>40e4 for v,_,_ in e)))

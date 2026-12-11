"""Q152: Q150 の型を AUDJPY 02:00(下げた日 → HIGH、06:00 判定)に移す。直近 30 暦日の条件なしの全日の同じ窓(17:00 UTC → 判定)の上げの割合が
しきい値(0.45 / 0.40)未満の時期は弱いか。(1) 単独、(2) v1.49(落ち込みで半分にする決まりつき)に半分 / 見送りで掛けた 15 年。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,io,contextlib,math
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q141_stop_rules.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q141_stop_rules.py")
with contextlib.redirect_stdout(io.StringIO()): exec(src[:src.index('print("N1 仲値')])
K=1.36; G="AUDJPY02 下げた日"
allw=[]; d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        b,c=at("AUDJPY",T(d,17)),last("AUDJPY",d)
        if b and c and round(c,3)!=round(b,3): allw.append((d,c>b))
    d+=dt.timedelta(days=1)
def share(day,N=30):
    r=[u for dd,u in allw if 0<(day-dd).days<=N]; return None if len(r)<12 else sum(r)/len(r)
def zdiff(a,b):
    def days(x):
        m=collections.defaultdict(list)
        for ds,w in x: m[ds].append(w)
        return [sum(v)/len(v) for v in m.values()]
    A,B=days(a),days(b)
    if len(A)<5 or len(B)<5: return float("nan")
    ma,mb=sum(A)/len(A),sum(B)/len(B); va=sum((x-ma)**2 for x in A)/(len(A)-1); vb=sum((x-mb)**2 for x in B)/(len(B)-1)
    return (mb-ma)/math.sqrt(va/len(A)+vb/len(B))
f=lambda x: 100*sum(w for _,w in x)/len(x) if x else float("nan")
print("== (1) 単独: AUDJPY 02:00(下げた日 → HIGH)。損益分岐 51.28%。本数", sum(1 for t in TR if t[1]==G))
for th in (0.45,0.40):
    for lab,lo_,hi_ in (("15 年","0","9"),("前半 2012〜2018","0","2019"),("後半 2019〜2026","2019","9")):
        wk=[];sg=[]
        for ds,g,st,w,po in TR:
            if g!=G or not (lo_<=ds<hi_): continue
            s=share(dt.date.fromisoformat(ds))
            if s is None: continue
            (wk if s<th else sg).append((ds,w))
        print("  しきい値 %.2f %s: 弱い時期 %.1f%%(%d 本)/ それ以外 %.1f%%(%d 本)/ 差の日単位 z %.2f"%(th,lab,f(wk),len(wk),f(sg),len(sg),zdiff(wk,sg)))
def build(th,m_):
    D2=collections.defaultdict(lambda: collections.defaultdict(lambda:[0,0,0.0]))
    for ds,g,st,w,po in TR:
        if g in OFF: continue
        m=1.0
        if th and g==G:
            s=share(dt.date.fromisoformat(ds)); m=m_ if (s is not None and s<th) else 1.0
        gg="仲値" if g=="仲値" else "夜" if g=="USDJPY" else "他"; x=D2[ds][gg]; x[0]+=w; x[1]+=1; x[2]+=m*SC*(st*(po-1) if w else -st)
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
    out=[]; cum=pk=0.0; cur=0.0
    for k,x in S_:
        cum+=x
        if cum>=pk:
            if cur: out.append(cur)
            cur=0.0; pk=cum
        elif pk-cum>cur: cur=pk-cum
    if cur: out.append(cur)
    return sorted(out,reverse=True)
print("== (2) v1.49 に掛けた 15 年(全体 2.23、落ち込みで半分にする決まりつき)")
for lab,th,m_ in (("v1.49(そのまま)",None,1),("0.45 半分",0.45,0.5),("0.45 見送り",0.45,0.0),("0.40 半分",0.40,0.5),("0.40 見送り",0.40,0.0)):
    D=build(th,m_); ks[:]=sorted(D); S_=[(k,x*K) for k,x in run(d1(20))]; t=summ(S_); e=eps(S_)
    print("  %s: 月 %.1f 万 | 落ち込み 1 位 %.1f / 2 位 %.1f / 3 位 %.1f 万 | 最悪の月 %.1f 万 | 直近 3 年 月 %.1f 万"%(lab,t[0]/1e4,e[0]/1e4,e[1]/1e4,e[2]/1e4,t[2]/1e4,summ(S_,"2023-09","9")[0]/1e4))

"""Q150: Q148(仲値はふだんの日の同じ窓の流れに引っ張られる)の横展開。夜の USDJPY 3 本(下げた日 → HIGH、06:00 判定)の勝率が、
直近 30 暦日の「条件なしの全日」の同じ窓(建て → 06:00)の上げの割合で変わるか。割合 < しきい値(0.45 / 0.40)の時期は半分。
(1) 単独: 弱い時期と強い時期の勝率、前半(〜2018)・後半(2019〜)、差の日単位 z。(2) v1.49(合格の 10 本 × 2.23 + 落ち込みで半分にする決まり)に掛けた 15 年。
q149_v149_with_filter.py と同じく q141_stop_rules.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,io,contextlib,math
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q141_stop_rules.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q141_stop_rules.py")
with contextlib.redirect_stdout(io.StringIO()): exec(src[:src.index('print("N1 仲値')])
K=1.36; HS=(15,17,20); NM={15:"00:00",17:"02:00",20:"05:00"}
# 全日の窓の上げ(条件なし)
allw={h:[] for h in HS}; d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        c=last("USDJPY",d)
        for h in HS:
            b=at("USDJPY",T(d,h))
            if b and c and round(c,3)!=round(b,3): allw[h].append((d,c>b))
    d+=dt.timedelta(days=1)
def share(h,day,N=30):
    r=[u for dd,u in allw[h] if 0<(day-dd).days<=N]; return None if len(r)<12 else sum(r)/len(r)
# 夜の USDJPY の取引に時刻を付ける(TR の USDJPY は日ごとに 00:00 → 02:00 → 05:00 の順で、下げた時刻だけ)
hrs={}
for ds in sorted({ds for ds,g,*_ in TR if g=="USDJPY"}):
    dd=dt.date.fromisoformat(ds); c=last("USDJPY",dd); hrs[ds]=[h for h in HS if (lambda b,q: b and q and c and b<q)(at("USDJPY",T(dd,h)),at("USDJPY",T(dd,h-4)))]
tagged=[]; cnt={}
for i,(ds,g,st,w,po) in enumerate(TR):
    h=None
    if g=="USDJPY":
        j=cnt.get(ds,0); cnt[ds]=j+1; h=hrs[ds][j] if j<len(hrs[ds]) else None
    tagged.append((ds,g,st,w,po,h))
bad=sum(1 for t in tagged if t[1]=="USDJPY" and t[5] is None); print("時刻の付け損ね:",bad)
def zdiff(a,b):
    """日単位: 同じ日の複数本は 1 回(その日の勝率)にまとめて、2 群の平均の差の z"""
    def days(x):
        m=collections.defaultdict(list)
        for ds,w in x: m[ds].append(w)
        return [sum(v)/len(v) for v in m.values()]
    A,B=days(a),days(b)
    if len(A)<5 or len(B)<5: return float("nan")
    ma,mb=sum(A)/len(A),sum(B)/len(B); va=sum((x-ma)**2 for x in A)/(len(A)-1); vb=sum((x-mb)**2 for x in B)/(len(B)-1)
    return (mb-ma)/math.sqrt(va/len(A)+vb/len(B))
print("== (1) 単独: 夜の USDJPY 3 本(下げた日 → HIGH)。損益分岐 51.28%")
for th in (0.45,0.40):
    print("  しきい値 %.2f"%th)
    for lab,lo_,hi_ in (("15 年","0","9"),("前半 2012〜2018","0","2019"),("後半 2019〜2026","2019","9")):
        wk=[];sg=[]
        for ds,g,st,w,po,h in tagged:
            if g!="USDJPY" or h is None or not (lo_<=ds<hi_): continue
            s=share(h,dt.date.fromisoformat(ds))
            if s is None: continue
            (wk if s<th else sg).append((ds,w))
        f=lambda x: 100*sum(w for _,w in x)/len(x) if x else float("nan")
        print("    %s: 弱い時期 %.1f%%(%d 本)/ それ以外 %.1f%%(%d 本)/ 差の日単位 z %.2f"%(lab,f(wk),len(wk),f(sg),len(sg),zdiff(wk,sg)))
    for h in HS:
        wk=[];sg=[]
        for ds,g,st,w,po,hh in tagged:
            if hh!=h: continue
            s=share(h,dt.date.fromisoformat(ds))
            if s is None: continue
            (wk if s<th else sg).append((ds,w))
        f=lambda x: 100*sum(w for _,w in x)/len(x) if x else float("nan")
        print("    %s: 弱い時期 %.1f%%(%d)/ それ以外 %.1f%%(%d)"%(NM[h],f(wk),len(wk),f(sg),len(sg)))
def build(th):
    D2=collections.defaultdict(lambda: collections.defaultdict(lambda:[0,0,0.0]))
    for ds,g,st,w,po,h in tagged:
        if g in OFF: continue
        m=1.0
        if th and g=="USDJPY" and h is not None:
            s=share(h,dt.date.fromisoformat(ds)); m=0.5 if (s is not None and s<th) else 1.0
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
    out=[]; cum=pk=0.0; cur=0.0; st=None; best=None
    for k,x in S_:
        cum+=x
        if cum>=pk:
            if cur: out.append((cur,st,best))
            cur=0.0; pk=cum; st=k
        elif pk-cum>cur: cur=pk-cum; best=k
    if cur: out.append((cur,st,best))
    return sorted(out,reverse=True)
print("== (2) v1.49 に掛けた 15 年(全体 2.23、落ち込みで半分にする決まりつき)")
for lab,th in (("v1.49(そのまま)",None),("+ 夜の USDJPY のフィルター(0.45)",0.45),("+ 夜の USDJPY のフィルター(0.40)",0.40)):
    D=build(th); ks[:]=sorted(D); S_=[(k,x*K) for k,x in run(d1(20))]; t=summ(S_); e=eps(S_)
    print("  %s: 月 %.1f 万 | 落ち込み 1 位 %.1f 万(%s〜%s)/ 2 位 %.1f 万 / 3 位 %.1f 万 | 最悪の月 %.1f 万 | マイナスの月 %d"%(lab,t[0]/1e4,e[0][0]/1e4,e[0][1][:7],e[0][2][:7],e[1][0]/1e4,e[2][0]/1e4,t[2]/1e4,t[3]))
    for n,a,b in PERS[1:]+(("直近 3 年","2023-09","9"),):
        x=summ(S_,a,b); print("     %s: 月 %.1f 万 落ち込み %.1f 万"%(n,x[0]/1e4,x[1]/1e4))

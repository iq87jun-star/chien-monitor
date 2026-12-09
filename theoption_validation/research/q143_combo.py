"""Q143: 「USDJPY の夜で直前 4 時間の下げが 0.04% 未満の夜を見送る(または半分)」と「落ち込みが 20 万円を超えたら全体を半分(10 万円に戻ったら元に戻す)」の組み合わせ。合格の 10 本、v1.48 の賭け金。
 等倍の成績と、落ち込みの 2 位を 50 万円に合わせた倍率での成績。q141_stop_rules.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,io,contextlib,copy
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q141_stop_rules.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q141_stop_rules.py")
with contextlib.redirect_stdout(io.StringIO()): exec(src[:src.index('print("N1 仲値')])
small=collections.defaultdict(float); nsm=0; d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        c=last("USDJPY",d)
        for h_ in (15,17,20):
            b,q=at("USDJPY",T(d,h_)),at("USDJPY",T(d,h_-4))
            if b and q and c and b<q and (q/b-1)*10000<4:
                dr=driver(T(d,h_-4),T(d,h_)); st=33400*(1.0 if dr is None else 1.25 if dr[0] else 0.75); small[str(d)]+=SC*(st*0.95 if hi("USDJPY",b,c) else -st); nsm+=1
    d+=dt.timedelta(days=1)
D0=D
def with_filter(k):
    D2=collections.defaultdict(lambda: collections.defaultdict(lambda:[0,0,0.0]))
    for ds,gs in D0.items():
        for g,x in gs.items(): D2[ds][g]=[x[0],x[1],x[2]-(k*small.get(ds,0.0) if g=="夜" else 0.0)]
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
        else: cur=max(cur,pk-cum)
    if cur: out.append(cur)
    return sorted(out,reverse=True)
print("下げ 0.04%% 未満の夜: 15 年で %d 本"%nsm)
b=summ(base); eb=b[0]/b[1]; rows=[]
for flab,k in (("夜のフィルターなし",0.0),("0.04% 未満を半分",0.5),("0.04% 未満を見送る",1.0)):
    D=with_filter(k)
    for rlab,rule in (("決まりなし",lambda s,kk,g:1.0),("落ち込みで半分(20 万円)",d1(20))):
        S_=run(rule); t=summ(S_); e=eps(S_); sc=50e4/e[1]
        ef=[100*((summ(S_,a,b_)[0]/summ(S_,a,b_)[1])/(b0[n][0]/b0[n][1])-1) for n,a,b_ in PERS]
        print("== %s + %s"%(flab,rlab))
        print("   等倍: 月 %.1f 万 | 落ち込み 1 位 %.1f / 2 位 %.1f / 3 位 %.1f 万 | 最悪月 %.1f 万 | マイナスの月 %d | 効率 %s"%(t[0]/1e4,e[0]/1e4,e[1]/1e4,e[2]/1e4,t[2]/1e4,t[3]," / ".join("%+.0f%%"%x for x in ef)))
        print("   期間別(等倍): "+" | ".join("%s 月 %.1f 落ち込み %.1f 最悪月 %.1f"%(n,summ(S_,a,b_)[0]/1e4,summ(S_,a,b_)[1]/1e4,summ(S_,a,b_)[2]/1e4) for n,a,b_ in PERS[1:]+(("直近 1 年","2025-09","9"),)))
        print("   2 位を 50 万円に: 全体 × %.2f(STAKE_SCALE %.2f)→ 月 %.1f 万 | 落ち込み 1 位 %.1f 万 | 最悪月 %.1f 万 | 40 万円超の落ち込み %d 回"%(sc,1.64*sc,t[0]*sc/1e4,e[0]*sc/1e4,t[2]*sc/1e4,sum(v*sc>40e4 for v in e)))

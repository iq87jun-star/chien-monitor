"""Q178: theoption の全体を、成績の良い群に多く配って、15 年の最大の落ち込みを 30 万円にそろえたときの年の利益。q126_15y_portfolio.py の前半を再利用。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
import numpy as np
SC=1.34/2.67; OFF=("月曜","EURGBP","AUDJPY02 それ以外"); d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        for p,g in (("EURJPY","候補 夜 EURJPY"),("GBPJPY","候補 夜 GBPJPY")):
            c=last(p,d)
            for h_ in (15,17,20):
                b,q=at(p,T(d,h_)),at(p,T(d,h_-4))
                if b and q and c and b<q: C[g][str(d)]+=33400*0.95 if hi(p,b,c) else -33400
    d+=dt.timedelta(days=1)
G=[g for g in C if g not in OFF]; BASE=[g for g in G if not g.startswith("候補")]; days=sorted(set(k for g in G for k in C[g]))
M=np.array([[SC*C[g].get(k,0.0) for g in G] for k in days]); yr=np.array([int(k[:4]) for k in days]); H1=yr<2020; H2=~H1; ALL=np.ones(len(days),bool)
Y=lambda m: (dt.date.fromisoformat(np.array(days)[m][-1])-dt.date.fromisoformat(np.array(days)[m][0])).days/365.25
def pd_(w,m):
    x=(M[m]@w); c=np.cumsum(x); dd=float(np.max(np.maximum.accumulate(np.maximum(c,0))-c)); return float(x.sum())/Y(m),dd
def ratio(w,m): p,d_=pd_(w,m); return p/d_ if d_>0 else 0
print("== 群ごと(今の額、万円): 年の利益 前半 / 後半、その群だけの最大の落ち込み(15 年)")
for i,g in enumerate(G):
    e=np.eye(len(G))[i]; a=pd_(e,H1); b=pd_(e,H2); c=pd_(e,ALL); print("  %-16s 利益 %5.1f / %5.1f | DD %5.1f | 利益÷DD(15 年)%.2f"%(g,a[0]/1e4,b[0]/1e4,c[1]/1e4,c[0]/c[1]))
def search(m,idx,w0):
    w=w0.copy(); best=ratio(w,m); imp=True
    while imp:
        imp=False
        for i in idx:
            for v in (0,0.25,0.5,0.75,1,1.25,1.5,2,2.5,3):
                t=w.copy(); t[i]=v; r=ratio(t,m)
                if r>best+1e-9: best,w,imp=r,t,True
    return w
def rule(m,idx):
    w=np.zeros(len(G))
    for i in idx: e=np.eye(len(G))[i]; w[i]=max(ratio(e,m),0)
    return w/np.mean([w[i] for i in idx])
def show(nm,w):
    p,dd=pd_(w,ALL); k=30e4/dd; a=pd_(w,H1); b=pd_(w,H2); x=M@w*k; mon=collections.defaultdict(float)
    for d_,v in zip(days,x): mon[d_[:7]]+=v
    print("%-26s 年の利益 %5.1f 万(前半 %5.1f / 後半 %5.1f)| 利益÷DD 前半 %.2f 後半 %.2f | 最悪の月 %5.1f 万 負けの月 %2.0f%% | 今の額に対する倍率: %s"%(nm,k*p/1e4,k*a[0]/1e4,k*b[0]/1e4,a[0]/a[1],b[0]/b[1],min(mon.values())/1e4,100*sum(v<0 for v in mon.values())/len(mon)," ".join("%s×%.2f"%(g.replace("候補 ","").replace(" ","")[:8],w[i]*k) for i,g in enumerate(G) if w[i]>0)))
    return b[0]/b[1]
ib=[G.index(g) for g in BASE]; ia=list(range(len(G))); w0=np.array([1.0 if g in BASE else 0.0 for g in G]); w1=np.ones(len(G))
p,dd=pd_(w0,ALL); print("== 今の形(30 万版の額そのまま): 年の利益 %.1f 万、15 年の最大の落ち込み %.1f 万"%(p/1e4,dd/1e4))
print("== 最大の落ち込みを 30 万円にそろえる")
rA=show("(A) 今の配分",w0); rA2=show("(A') 今の配分+候補を同額",w1)
rB=show("(B) 決まりで配る",rule(H1,ib)); rB2=show("(B') 決まりで配る+候補",rule(H1,ia))
rC=show("(C) 前半で探す",search(H1,ib,w0)); rC2=show("(C') 前半で探す+候補",search(H1,ia,w1))
show("(D) 15 年で探す(参考)",search(ALL,ib,w0)); show("(D') 15 年で探す+候補(参考)",search(ALL,ia,w1))
for nm,r in (("(A')",rA2),("(B)",rB),("(B')",rB2),("(C)",rC),("(C')",rC2)): print("判定",nm,"後半の 利益÷DD は (A) の %.2f 倍 →"%(r/rA),"配り直す値打ちあり" if r>=1.1*rA else "今の配分で足りる")

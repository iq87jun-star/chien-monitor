"""Q184: AUDJPY 02:00 の建てる時刻を分ける形を、本番の全体(決まり込み)に入れて比べる: theoption の全体を、成績の良い群に多く配って、15 年の最大の落ち込みを 30 万円にそろえたときの年の利益。q126_15y_portfolio.py の前半を再利用。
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
d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        c=last("AUDJPY",d)
        for h_ in (15,16,18,19,20):
            b,q=at("AUDJPY",T(d,h_)),at("AUDJPY",T(d,h_-4))
            if b and q and c and b<q: C["候補 AJ%02d"%((h_+9)%24)][str(d)]+=24000*0.95 if hi("AUDJPY",b,c) else -24000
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

def with_rule(w,half_at=163200,restore=81600):
    x=M@w; cum=pk=0.0; half=False; out=[]
    for v in x:
        out.append(v*(0.5 if half else 1.0)); cum+=v; pk=max(pk,cum); dd=pk-cum   # 紙の上(等倍)の累計で判断、翌日から効く
        half=True if dd>half_at else False if dd<=restore else half
    return np.array(out)
def rep(nm,x):
    c=np.cumsum(x); dd=np.maximum.accumulate(np.maximum(c,0))-c; top=float(dd.max()); mon=collections.defaultdict(float)
    for d_,v in zip(days,x): mon[d_[:7]]+=v
    print("%-34s 年の利益 %5.1f 万(前半 %5.1f / 後半 %5.1f)| 15 年の最大の落ち込み %4.1f 万 | 最悪の月 %5.1f 万 | 負けの月 %2.0f%%"%(nm,x.sum()/Y(ALL)/1e4,x[H1].sum()/Y(H1)/1e4,x[H2].sum()/Y(H2)/1e4,top/1e4,min(mon.values())/1e4,100*sum(v<0 for v in mon.values())/len(mon)))
    return top

ix={g:i for i,g in enumerate(G)}; AJ="AUDJPY02 下げた日"
def W(**kw):
    w=np.array([1.0 if g in BASE else 0.0 for g in G])
    for k,v in kw.items(): w[ix[AJ if k=="AJ02" else "候補 "+k]]=v
    return w
def stat(x,m):
    c=np.cumsum(x[m]); dd=float((np.maximum.accumulate(np.maximum(c,0))-c).max()); return float(x[m].sum())/Y(m),dd
print("== AUDJPY の時刻ごと(今の額 12,000 円相当、単独): 年の利益 前半 / 後半")
for g in [AJ]+["候補 AJ%02d"%h for h in (0,1,3,4,5)]:
    e=np.eye(len(G))[ix[g]]; a=pd_(e,H1); b=pd_(e,H2); print("  %-14s %5.1f / %5.1f 万 | 単独の DD(15 年)%.1f 万"%(g,a[0]/1e4,b[0]/1e4,pd_(e,ALL)[1]/1e4))
forms=[("(a) 今 = 02:00 の 1 本",W()),("(b) 3 本 00:00・02:00・05:00",W(AJ02=1/3,AJ00=1/3,AJ05=1/3)),("(b) 2 本 02:00・04:00",W(AJ02=.5,AJ04=.5)),("(b) 2 本 02:00・05:00",W(AJ02=.5,AJ05=.5)),
 ("(b) 6 本 毎正時",W(AJ02=1/6,AJ00=1/6,AJ01=1/6,AJ03=1/6,AJ04=1/6,AJ05=1/6)),("(c) 02:00 + 04:00 を半額",W(AJ04=.5)),("(c) 02:00 + 05:00 を半額",W(AJ05=.5)),("(c) 02:00 + 04:00・05:00 を 1/4 ずつ",W(AJ04=.25,AJ05=.25))]
base=None
for rule in (True,False):
    print("==","決まり込み(今の本番)" if rule else "決まりなし(向きの確認)")
    for nm,w in forms:
        x=with_rule(w) if rule else M@w; a=stat(x,H1); b=stat(x,H2); c=stat(x,ALL); r=(a[0]/a[1],b[0]/b[1],c[0]/c[1])
        if nm.startswith("(a)"): base=r
        v="" if nm.startswith("(a)") else (" → 提案" if r[0]>=base[0] and r[1]>=base[1] and r[2]>=1.03*base[2] else " → 見送り")
        print("  %-32s 年の利益 %5.1f 万(前半 %5.1f / 後半 %5.1f)| 15 年の最大 DD %4.1f 万 | 利益÷DD 前半 %.2f 後半 %.2f 15 年 %.2f(今の %+.0f%%)%s"%(nm,c[0]/1e4,a[0]/1e4,b[0]/1e4,c[1]/1e4,r[0],r[1],r[2],100*(r[2]/base[2]-1),v))

print("== v1.61(夜の EURJPY・GBPJPY を半額で上乗せ)を入れた形を元にした場合。決まり込み")
def W2(**kw):
    w=W(**kw); w[ix["候補 夜 EURJPY"]]=0.5; w[ix["候補 夜 GBPJPY"]]=0.5; return w
B2={}
for nm,w in (("(a') v1.61 = 02:00 の 1 本",W2()),("(b') 3 本 00:00・02:00・05:00",W2(AJ02=1/3,AJ00=1/3,AJ05=1/3)),("(c') 02:00 + 04:00 を半額",W2(AJ04=.5)),("(c') 02:00 + 05:00 を半額",W2(AJ05=.5)),("(c') 02:00 + 04:00・05:00 を 1/4 ずつ",W2(AJ04=.25,AJ05=.25))):
    for rule in (True,False):
        x=with_rule(w) if rule else M@w; a=stat(x,H1); b=stat(x,H2); c=stat(x,ALL); r=(a[0]/a[1],b[0]/b[1],c[0]/c[1])
        if nm.startswith("(a"): B2[rule]=r
        base=B2
        v="" if nm.startswith("(a") else (" → 提案" if r[0]>=base[rule][0] and r[1]>=base[rule][1] and r[2]>=1.03*base[rule][2] else " → 見送り")
        print("  %-32s %s 年の利益 %5.1f 万 | 15 年の最大 DD %4.1f 万 | 利益÷DD 前半 %.2f 後半 %.2f 15 年 %.2f(%+.0f%%)%s"%(nm,"決まり込み" if rule else "決まりなし",c[0]/1e4,c[1]/1e4,r[0],r[1],r[2],100*(r[2]/base[rule][2]-1),v))

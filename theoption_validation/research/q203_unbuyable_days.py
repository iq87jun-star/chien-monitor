"""Q203: 業者が売っていない日(クリスマス・年末・感謝祭)を外すと、今の形の 15 年の数字はどう変わるか。q178b_with_dd_rule.py の前半を再利用。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q178b_with_dd_rule.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q178b_with_dd_rule.py"); exec(src[:src.index('print("== 群ごと')])
K=2.23/1.34; w=np.array([1.0 if g in BASE else 0.5 for g in G])*K; D=[dt.date.fromisoformat(k) for k in days]
def tg(y):
    d=dt.date(y,11,1); d+=dt.timedelta(days=(3-d.weekday())%7); return d+dt.timedelta(days=21)
TG=set(); [TG.update((tg(y),tg(y)+dt.timedelta(days=1))) for y in range(2012,2027)]
closed=np.array([(d.month,d.day) in ((12,24),(12,25),(12,31),(1,1)) for d in D])
short=np.array([((d.month==12 and 23<=d.day<=30) or d in TG) for d in D])|closed
night=[i for i,g in enumerate(G) if ("夜" in g or "USDJPY" in g or "AUDJPY" in g or "EURAUD" in g) and "月末" not in g]
print("群:",G); print("夜・EURAUD とみなした群:",[G[i] for i in night])
X=M*w; mask=np.zeros_like(X,bool); mask[closed,:]=True
for i in night: mask[short,i]=True
def run(v,HALF=272000,REST=136000):
    cum=pk=0.0; half=False; real=rpk=top=0.0
    for a in v:
        real+=a*(0.5 if half else 1.0); rpk=max(rpk,real); top=max(top,rpk-real); cum+=a; pk=max(pk,cum); dd=pk-cum; half=True if dd>HALF else False if dd<=REST else half
    return top,real
x0=X.sum(1); x1=np.where(mask,0,X).sum(1); t0,r0=run(x0); t1,r1=run(x1)
print("そのまま: 年 %.1f 万・最大の落ち込み %.1f 万 | 外した後: 年 %.1f 万・落ち込み %.1f 万 | 年の利益の変化 %.1f%%"%(r0/Y(ALL)/1e4,t0/1e4,r1/Y(ALL)/1e4,t1/1e4,100*(r1/r0-1)))
def wr(sel):
    v=X[sel]; n=(v!=0).sum(); return (v>0).sum(),n,v.sum()
for lab,sel in (("外した分 全部",mask),("  うち終日休みの日",mask&closed[:,None]),("  うち短縮の日の夜・EURAUD",mask&~closed[:,None]),("残した分",~mask)):
    a,n,s=wr(sel); print("%s: %d 本(日×群) 勝ち %d = %.1f%% | 損益の合計 %.1f 万(年 %.2f 万)"%(lab,n,a,100*a/max(n,1),s/1e4,s/Y(ALL)/1e4))
for i,g in enumerate(G):
    v=X[:,i][mask[:,i]]; n=(v!=0).sum()
    if n: print("  %-22s 外した %3d 本 勝ち %.0f%% 損益 年 %+.2f 万"%(g,n,100*(v>0).sum()/n,v.sum()/Y(ALL)/1e4))
# 派生: 外した日の前後(12/15〜12/22、1/2〜1/8)は弱いか
near=np.array([(d.month==12 and 15<=d.day<=22) or (d.month==1 and 2<=d.day<=8) for d in D])
for lab,sel in (("年末の前(12/15〜22)と年始(1/2〜1/8)",near[:,None]&~mask),("それ以外",(~near)[:,None]&~mask)):
    a,n,s=wr(sel); v=np.where(sel,X,0).sum(1); v=v[v!=0]; print("%s: %d 本 %.1f%% | 日あたり %+.0f 円(日数 %d、日単位 t %.2f)"%(lab,n,100*a/max(n,1),v.mean(),len(v),v.mean()/v.std()*len(v)**.5))
for y in range(2012,2027):
    sel=near&((yr==y)|((yr==y)&False)); v=np.where(near[:,None]&~mask,X,0).sum(1)[(yr==y)]; print(y,"%+.1f 万"%(v.sum()/1e4),end=" | ")
print()

"""Q108: 配分の総当たり(Q107 と同じ 8 グループ・0.5〜1.5 倍)を、直近 5 年・3 年・1 年だけで最適にすると比率が変わるか。倍率は v1.40 の配分に対する比。
使い方: q105_full_with_new.py と同じ
"""
import sys,os,io,contextlib,itertools
import numpy as np
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q105_full_with_new.py"),encoding="utf-8").read(); src=src[:src.index('print("-- 既存グループ')]
__file__=os.path.join(here,"q105_full_with_new.py")
with contextlib.redirect_stdout(io.StringIO()): exec(src)
B={"月曜":0.5625,"仲値":1.25,"UJ00":1.25,"UJ02":1.25,"UJ05":1.25,"AUDJPY02":1,"EURGBP":1,"EURAUD":1,"月末3":1,"USDCHF":1,K:2.0,"直後UJ":2.0}
GR=[("月曜",("月曜",)),("仲値",("仲値",)),("USDJPY",("UJ00","UJ02","UJ05")),("AUDJPY02",("AUDJPY02",)),("EURGBP",("EURGBP",)),("EURAUD",("EURAUD",)),("月末の直前",("月末3","USDCHF")),("月末の直後",(K,"直後UJ"))]
X=np.array([[2.14*sum(B[k]*V[k][n] for k in ks) for n in range(len(days))] for _,ks in GR]); names=[g for g,_ in GR]
grid=(0.5,0.75,1.0,1.25,1.5); W=np.array(list(itertools.product(grid,repeat=8)))
def dd(P):
    c=np.cumsum(P,axis=1); pk=np.maximum.accumulate(np.maximum(c,0),axis=1); return (pk-c).max(axis=1)
def eff(lo,hi="9"):
    idx=[n for n,d_ in enumerate(days) if lo<=d_<hi]; Xs=X[:,idx]; out=[]
    for i in range(0,len(W),4000):
        P=W[i:i+4000]@Xs; out.append(P.sum(axis=1)/dd(P))
    return np.concatenate(out)
WIN=[("10 年","2016-12"),("5 年","2021-09"),("3 年","2023-09"),("1 年","2025-09")]; E={k:eff(lo) for k,lo in WIN}
OUT={"5 年":eff("2016-12","2021-09"),"3 年":eff("2016-12","2023-09"),"1 年":eff("2016-12","2025-09")}   # その窓より前の期間
ib=np.where((W==1.0).all(axis=1))[0][0]; adopted=np.array([0.5,1,1,1.5,0.5,1.5,1,1]); ia=np.where((W==adopted).all(axis=1))[0][0]
print("グループ: "+" / ".join(names))
for k,_ in WIN:
    j=int(np.argmax(E[k])); top=np.argsort(-E[k])[:200]
    print("%s で最良: %s | その窓での効率 v1.40 比 %+.0f%%"%(k," ".join("%.2f"%x for x in W[j]),100*(E[k][j]/E[k][ib]-1)),end="")
    if k in OUT: print(" | 窓より前の期間では %+.0f%%"%(100*(OUT[k][j]/OUT[k][ib]-1)),end="")
    print(); print("    上位 200 の平均: "+" ".join("%.2f"%x for x in W[top].mean(axis=0)))
print("v1.41(採用した配分)の効率、v1.40 比: "+" / ".join("%s %+.0f%%"%(k,100*(E[k][ia]/E[k][ib]-1)) for k,_ in WIN))
print("v1.41 の順位(390,625 通り中): "+" / ".join("%s %d 位"%(k,int((E[k]>E[k][ia]).sum())+1) for k,_ in WIN))
for k,_ in WIN:
    print("1 グループだけ動かす(%s、効率の変化 %%): "%k+" | ".join("%s %s"%(n,"/".join("%+.0f"%(100*(E[k][np.where((W==np.where(np.arange(8)==g,x,1.0)).all(axis=1))[0][0]]/E[k][ib]-1)) for x in (0.5,1.5))) for g,n in enumerate(names)))

"""Q130: 15 年の最悪の月を −50 万円以内に収める形。(1) 全体を同じ倍率で下げる、(2) 脚ごとの倍率(0 / 0.5 / 0.75 / 1.0)を総当たりして、最悪の月 −50 万円以内で月平均が最大の形。
q126_15y_portfolio.py の前半を再利用。賭け金の基準は v1.41 の額。(2) は 1 つの月(2013-05)に合わせた最適化になりやすいので、期間別の成績と落ち込みも並べる。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,itertools
import numpy as np
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
GR=[("仲値",("仲値",)),("USDJPY",("USDJPY",)),("AUDJPY 下げた日",("AUDJPY02 下げた日",)),("AUDJPY それ以外",("AUDJPY02 それ以外",)),("月曜",("月曜",)),("EURGBP",("EURGBP",)),("EURAUD",("EURAUD",)),("月末の直前",("月末の直前 3","月末 USDCHF")),("月末の直後",("月末の直後",))]
D=np.array([[sum(C[g].get(k,0.0) for g in gs) for k in days] for _,gs in GR]); months=sorted(set(k[:7] for k in days)); mi=np.array([months.index(k[:7]) for k in days])
M=np.zeros((len(GR),len(months)))
for j in range(len(days)): M[:,mi[j]]+=D[:,j]
def full(w,lo_="0",hi_="9"):
    sel=np.array([lo_<=k<hi_ for k in days]); P=(np.array(w)@D)[sel]; c=np.cumsum(P); dd=(np.maximum.accumulate(np.maximum(c,0))-c).max(); ms=np.array([lo_<=m+"-01"<hi_ or lo_<=m+"-31"<hi_ for m in months]); mm=(np.array(w)@M)[ms]
    return P.sum()/ms.sum(),dd,mm.min(),int((mm<0).sum()),int(ms.sum())
PERS=(("15 年","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9"))
def show(lab,w):
    print(lab); 
    for n,a,b in PERS:
        t=full(w,a,b); print("    %s: 月 %.1f 万 落ち込み %.1f 万 最悪の月 %.1f 万 マイナスの月 %d/%d"%(n,t[0]/1e4,t[1]/1e4,t[2]/1e4,t[3],t[4]))
one=[1.0]*len(GR); b=full(one); s1=50e4/-b[2]
show("今の形(v1.41)",one)
show("(1) 全体を × %.2f に下げる"%s1,[s1]*len(GR))
ten=[1,1,1,0,0,0,1,1,1]; t=full(ten); s2=50e4/-t[2]; show("(1') 合格の 10 本 × %.2f"%s2,[x*s2 for x in ten])
grid=(0,0.5,0.75,1.0); W=np.array(list(itertools.product(grid,repeat=len(GR)))); mm=W@M; worst=mm.min(axis=1); avg=mm.sum(axis=1)/len(months); ok=worst>=-50e4
print("(2) 総当たり %d 通りのうち最悪の月 −50 万円以内: %d 通り"%(len(W),ok.sum()))
idx=np.where(ok)[0]; idx=idx[np.argsort(-avg[idx])][:400]; res=[]
for i in idx:
    t=full(W[i]); res.append((t[0],t[1],i))
print("  月平均の上位 3 つ:")
for a_,d_,i in sorted(res,reverse=True)[:3]: print("   "," ".join("%s×%.2f"%(n,x) for (n,_),x in zip(GR,W[i])),"| 月 %.1f 万 落ち込み %.1f 万 最悪の月 %.1f 万"%(a_/1e4,d_/1e4,worst[i]/1e4))
bi=sorted(res,reverse=True)[0][2]; show("(2) 月平均が最大の形: "+" ".join("%s×%.2f"%(n,x) for (n,_),x in zip(GR,W[bi]) if x!=1.0),W[bi])
ei=max(res,key=lambda r:r[0]/r[1])[2]; show("(2') 上位 400 のうち効率(月平均 ÷ 落ち込み)が最大の形: "+" ".join("%s×%.2f"%(n,x) for (n,_),x in zip(GR,W[ei]) if x!=1.0),W[ei])
print("2013-05 の内訳(万円): "+" ".join("%s %.1f"%(n,M[j,months.index("2013-05")]/1e4) for j,(n,_) in enumerate(GR)))
print("基準の賭け金に掛けた額の例((1) の形): 仲値 %d、USDJPY %d、AUDJPY 02:00 %d / %d、EURAUD %d、月末の直後 %d"%tuple(round(x*s1,-2) for x in (23400,33400,24000,14400,40000,53400)))

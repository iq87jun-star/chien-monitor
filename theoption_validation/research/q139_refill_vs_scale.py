"""Q139: 「賭け金を固定し、足りなくなれば足す」と「足さずに、残高に合わせて賭け金を上下する」の比較。合格の 10 本(v1.48 = 倍率 1.0)、5 年 × 4,000 通り(3 か月のかたまりで並べ替え)。
 元手 100 万円で始める。形:
  A  固定・足す: 倍率は s0 のまま。利益は毎月引き出して残高を元手に戻す。残高が足りなくなれば足す(足した額の最大 = 追加の資金)
  B  残高に比例(下げるだけ): 倍率 = s0 × min(1, 残高 ÷ 元手)。元手を超えた分は引き出す。足さない
  C  残高に比例(複利): 倍率 = s0 × 残高 ÷ 元手(上限 4.0)。引き出さない。足さない
 s0 = 1.0 と 2.0。優位は計算の 100% / 75% / 50%。5 年の手取り(引き出し + 最後の残高 − 元手 − 足した額)。
 q126_15y_portfolio.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,random
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外"); SC=1.64/2.67
mon=collections.defaultdict(list)
for k in days: mon[k[:7]].append(SC*sum(C[g].get(k,0.0) for g in G if g not in OFF))
ms=sorted(mon); alld=[x for m in ms for x in mon[m]]; dm=statistics.mean(alld); blocks=[ms[i:i+3] for i in range(0,len(ms)-2)]
random.seed(11); N=4000; H=60; F0=100e4
paths=[]
for _ in range(N):
    p=[]; n=0
    while n<H:
        for m in random.choice(blocks): p.append(mon[m]); n+=1
    paths.append(p[:H])
def pct(v,q): v=sorted(v); return v[int(q*(len(v)-1))]
def A(path,s0,edge):
    bal=F0; out=0.0; added=0.0; need=0.0
    for month in path:
        for x in month:
            bal+=s0*(x-(1-edge)*dm)
            if bal<0: added+=-bal; bal=0.0     # 残高が尽きたら、その分を足す
        if bal>F0: out+=bal-F0; bal=F0
        elif bal<F0*0.3: add=F0*0.3-bal; added+=add; bal+=add   # 残高が元手の 3 割を割ったら 3 割まで足す(発注に必要な額)
    return out+bal-F0-added,added,None
def B(path,s0,edge):
    bal=F0; out=0.0; low=bal
    for month in path:
        for x in month:
            bal+=s0*min(1.0,bal/F0)*(x-(1-edge)*dm); low=min(low,bal)
        if bal>F0: out+=bal-F0; bal=F0
    return out+bal-F0,0.0,low
def Cc(path,s0,edge):
    bal=F0; low=bal
    for month in path:
        for x in month:
            bal+=min(4.0,s0*bal/F0)*(x-(1-edge)*dm); low=min(low,bal)
    return bal-F0,0.0,low
print("元手 100 万円、5 年。手取り = 引き出し + 最後の残高 − 元手 − 足した額(万円)")
for edge in (1.0,0.75,0.5):
    print("== 優位が計算の %d%%"%(100*edge))
    for s0 in (1.0,2.0):
        for lab,f in (("A 固定・足す",A),("B 残高に比例(下げるだけ)",B),("C 残高に比例(複利、上限 4 倍)",Cc)):
            r=[f(p,s0,edge) for p in paths]; net=[x[0] for x in r]; add=[x[1] for x in r]; low=[x[2] for x in r if x[2] is not None]
            print("  倍率 %.1f %s: 手取り 中央 %.0f / 悪い 5%% %.0f / 良い 5%% %.0f | "%(s0,lab.ljust(20),pct(net,.5)/1e4,pct(net,.05)/1e4,pct(net,.95)/1e4)+("足した額 中央 %.0f / 悪い 5%% %.0f / 悪い 1%% %.0f、足した割合 %.0f%%"%(pct(add,.5)/1e4,pct(add,.95)/1e4,pct(add,.99)/1e4,100*sum(a>0 for a in add)/N) if not low else "残高の底 中央 %.0f / 悪い 5%% %.0f / 悪い 1%% %.0f"%(pct(low,.5)/1e4,pct(low,.05)/1e4,pct(low,.01)/1e4)))

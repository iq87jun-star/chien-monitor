"""Q138: 残高が無くなれば足す前提で、全体の倍率をどこまで上げられるか。合格の 10 本(v1.48 = 倍率 1.0)の 15 年の日次損益を、3 か月のかたまりで並べ替えて 5 年分を 4,000 通り作る。
 見るもの: 5 年の利益(中央・悪いほうから 5%)、途中の最大の落ち込み(中央・悪いほうから 5%・1%)= 足す資金の必要額、5 年でマイナスに終わる割合。
 優位が計算より小さい場合(利益の平均が 75% / 50% / 25% / 0%)も並べる。上限: 1 本 200,000 円(倍率 2.0 以上の日は 1.5 倍になるので、最大の脚 32,800 × 1.5 × s ≤ 200,000 → s ≤ 4.0)。
 q126_15y_portfolio.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,random
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外"); SC=1.64/2.67
mon=collections.defaultdict(list)
for k in days: mon[k[:7]].append(SC*sum(C[g].get(k,0.0) for g in G if g not in OFF))
ms=sorted(mon); mv=[sum(mon[m]) for m in ms]; mu=statistics.mean(mv); sd=statistics.pstdev(mv)
print("v1.48(倍率 1.0)の月の損益: 平均 %.1f 万、標準偏差 %.1f 万、月数 %d"%(mu/1e4,sd/1e4,len(ms)))
random.seed(7); N=4000; H=60; blocks=[ms[i:i+3] for i in range(0,len(ms)-2)]
def sim(edge):
    """edge = 利益の平均を何倍に見るか。1 日ごとの損益から (1 − edge) × 日平均 を引く"""
    alld=[x for m in ms for x in mon[m]]; dm=statistics.mean(alld); out=[]
    for _ in range(N):
        cum=pk=dd=0.0; n=0
        while n<H:
            for m in random.choice(blocks):
                for x in mon[m]:
                    cum+=x-(1-edge)*dm; pk=max(pk,cum); dd=max(dd,pk-cum)
                n+=1
        out.append((cum,dd,min(0,cum)))
    return out
def pct(v,q): v=sorted(v); return v[int(q*(len(v)-1))]
for edge in (1.0,0.75,0.5,0.25,0.0):
    r=sim(edge); prof=[x[0] for x in r]; dd=[x[1] for x in r]
    print("== 優位が計算の %d%% の場合(倍率 1.0、5 年): 利益 中央 %.0f 万 / 悪い 5%% %.0f 万 | 途中の落ち込み 中央 %.0f 万 / 悪い 5%% %.0f 万 / 悪い 1%% %.0f 万 | 5 年でマイナス %.1f%%"%(100*edge,pct(prof,.5)/1e4,pct(prof,.05)/1e4,pct(dd,.5)/1e4,pct(dd,.95)/1e4,pct(dd,.99)/1e4,100*sum(p<0 for p in prof)/N))
    if edge in (1.0,0.75,0.5):
        for s in (1,1.5,2,3,4): print("     倍率 %.1f: 月平均 %.0f 万 | 5 年の利益 中央 %.0f 万 | 用意する資金(悪い 5%% の落ち込み)%.0f 万 / (悪い 1%%)%.0f 万 | 資金 1 万円あたりの年の利益 %.2f 万"%(s,edge*mu*s/1e4,pct(prof,.5)*s/1e4,pct(dd,.95)*s/1e4,pct(dd,.99)*s/1e4,(edge*mu*12)/pct(dd,.99)))

"""Q129: 15 年で合格した 10 本だけ(月曜・EURGBP 夜・AUDJPY 02:00 の下げていない日を外す)の成績。q126_15y_portfolio.py の前半を再利用。賭け金は v1.41 の額のまま。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外")
def series(wt): return [(k,sum(wt.get(g,1.0)*C[g].get(k,0.0) for g in G)) for k in days]
def summ(S,lo_="0",hi_="9"):
    cum=pk=dd=0.0; mon=collections.defaultdict(float); ep=[]; cur=0.0
    for k,x in S:
        if not lo_<=k<hi_: continue
        cum+=x; mon[k[:7]]+=x
        if cum>=pk:
            if cur: ep.append(cur); cur=0.0
            pk=cum
        else: cur=max(cur,pk-cum)
        dd=max(dd,pk-cum)
    if cur: ep.append(cur)
    yr=collections.defaultdict(float)
    for m,v in mon.items(): yr[m[:4]]+=v
    return dict(avg=cum/len(mon),dd=dd,worst=min(mon.values()),neg=sum(v<0 for v in mon.values()),n=len(mon),e50=sum(e>50e4 for e in ep),e70=sum(e>70e4 for e in ep),e30=sum(e>30e4 for e in ep),negy=sum(v<0 for v in yr.values()))
A=series({}); B=series({g:0.0 for g in OFF})
print("期間 | 形 | 月平均 | 最大の落ち込み | 最悪の月 | マイナスの月 | 30 / 50 / 70 万円超の落ち込みの回数")
for n,a,b in (("15 年","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9"),("直近 3 年","2023-09","9"),("直近 1 年","2025-09","9")):
    for lab,S in (("今の形",A),("合格の 10 本",B)):
        t=summ(S,a,b); print("%s | %s | %.1f 万 | %.1f 万 | %.1f 万 | %d/%d | %d / %d / %d"%(n,lab,t["avg"]/1e4,t["dd"]/1e4,t["worst"]/1e4,t["neg"],t["n"],t["e30"],t["e50"],t["e70"]))
ta,tb=summ(A),summ(B); print("15 年の効率(月平均 ÷ 最大の落ち込み): 今の形 %.3f / 合格の 10 本 %.3f(%+.0f%%)"%(ta["avg"]/ta["dd"],tb["avg"]/tb["dd"],100*(tb["avg"]/tb["dd"]/(ta["avg"]/ta["dd"])-1)))
print("落ち込みを今の形(15 年 %.1f 万)に揃えると: 合格の 10 本 × %.2f で 月 %.1f 万"%(ta["dd"]/1e4,ta["dd"]/tb["dd"],tb["avg"]*ta["dd"]/tb["dd"]/1e4))
print("1 日に使う額の目安(平日 1 日あたりの賭け金の合計は別途)。外した 3 本の 15 年の月平均: "+" ".join("%s %.1f 万"%(g,sum(C[g].values())/ta["n"]/1e4) for g in OFF))
ya=collections.defaultdict(float); yb=collections.defaultdict(float)
for (k,x),(_,y) in zip(A,B): ya[k[:4]]+=x; yb[k[:4]]+=y
print("年ごとの損益(万円、今の形 → 合格の 10 本): "+" ".join("%s %.0f→%.0f"%(y,ya[y]/1e4,yb[y]/1e4) for y in sorted(ya)))

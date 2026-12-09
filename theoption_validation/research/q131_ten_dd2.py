"""Q131: 合格の 10 本で、落ち込みの 2 位を 50 万円に合わせた場合の成績。落ち込みの 1 回 = 最高値から次の最高値更新まで。q126_15y_portfolio.py の前半を再利用。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外")
def series(off): return [(k,sum(C[g].get(k,0.0) for g in G if g not in off)) for k in days]
def eps(S):
    ep=[]; cum=pk=0.0; pkd=S[0][0]; cur=None
    for k,x in S:
        cum+=x
        if cum>=pk:
            if cur: cur[3]=k; ep.append(cur); cur=None
            pk=cum; pkd=k
        else:
            if cur is None: cur=[pkd,0.0,k,None]
            if pk-cum>cur[1]: cur[1]=pk-cum; cur[2]=k
    if cur: ep.append(cur)
    return sorted(ep,key=lambda e:-e[1])
def summ(S,sc,lo_="0",hi_="9"):
    cum=pk=dd=0.0; mon=collections.defaultdict(float)
    for k,x in S:
        if lo_<=k<hi_: cum+=x*sc; pk=max(pk,cum); dd=max(dd,pk-cum); mon[k[:7]]+=x*sc
    return cum/len(mon)/1e4,dd/1e4,min(mon.values())/1e4,sum(v<0 for v in mon.values()),len(mon)
for lab,off in (("合格の 10 本",OFF),("今の形(13 本)",())):
    S=series(off); E=eps(S); print("== %s: 落ち込みの上位 6 回(万円): "%lab+" / ".join("%s %.1f"%(e[0][:7],e[1]/1e4) for e in E[:6]))
    for nm,sc in (("そのまま",1.0),("2 位を 50 万円に",50e4/E[1][1]),("1 位を 50 万円に",50e4/E[0][1])):
        print("  %s(全体 × %.2f)"%(nm,sc))
        for n,a,b in (("15 年","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9")):
            print("     %s: 月 %.1f 万 落ち込み %.1f 万 最悪の月 %.1f 万 マイナスの月 %d/%d"%((n,)+summ(S,sc,a,b)))
        EE=[e[1]*sc for e in E]; print("     50 万円超の落ち込み %d 回、40 万円超 %d 回、30 万円超 %d 回"%(sum(x>50e4+1 for x in EE),sum(x>40e4 for x in EE),sum(x>30e4 for x in EE)))
        if lab.startswith("合格") and nm.startswith("2 位"): print("     賭け金: 仲値 %d、USDJPY %d、AUDJPY 02:00(下げた日)%d、EURAUD %d、月末の直前 %d・USDCHF %d、月末の直後 %d"%tuple(round(x*sc,-2) for x in (23400,33400,24000,40000,26700,40000,53400)))

"""Q146: Q145 で再現した EURJPY 02:00(下げた日)と仲値の AUDJPY を、合格の 10 本(v1.48 の賭け金)に足した 15 年の成績。q126_15y_portfolio.py の前半を再利用。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外"); SC=1.64/2.67; N=collections.defaultdict(lambda: collections.defaultdict(float)); both=collections.Counter()
d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    wd=d.weekday(); ds=str(d)
    if wd<4:
        b,q,c=at("EURJPY",T(d,17)),at("EURJPY",T(d,13)),last("EURJPY",d)
        if b and q and c and b<q:
            w=hi("EURJPY",b,c); N["EJ02"][ds]+=24000*0.95 if w else -24000
            ab,aq,ac=at("AUDJPY",T(d,17)),at("AUDJPY",T(d,13)),last("AUDJPY",d)
            if ab and aq and ac and ab<aq: both[(w,hi("AUDJPY",ab,ac))]+=1
    if wd<5 and L.is_gotobi(d):
        s=spx_up(d); km=L.GOTOBI_MULT.get(L.gotobi_kind(d),1.0); b,c,q=at("AUDJPY",T(d,0,55)),at("AUDJPY",T(d,1,5)),at("AUDJPY",T(d,0,30))
        if b and c and q and s is not None:
            n=int(b>q)+int(s)
            if n: st=23400*km*(1.5 if n==2 else 1.0); N["NKAUD"][ds]+=st*0.85 if lo("AUDJPY",b,c) else -st
    d+=dt.timedelta(days=1)
alld=sorted(set(days)|set(N["EJ02"])|set(N["NKAUD"]))
def stat(add,lo_="0",hi_="9"):
    cum=pk=dd=0.0; mon=collections.defaultdict(float)
    for k in alld:
        if not lo_<=k<hi_: continue
        x=SC*(sum(C[g].get(k,0.0) for g in G if g not in OFF)+sum(m*N[t].get(k,0.0) for t,m in add.items())); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[k[:7]]+=x
    return cum/len(mon),dd,min(mon.values()),sum(v<0 for v in mon.values())
PERS=(("15 年","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9"))
b0={n:stat({},a,b) for n,a,b in PERS}
print("AUDJPY 02:00 と同じ日の勝ち負け(両方が下げた日): 両方勝ち %d / EURJPY だけ %d / AUDJPY だけ %d / 両方負け %d"%(both[(True,True)],both[(True,False)],both[(False,True)],both[(False,False)]))
for lab,add in (("今の形(v1.48)",{}),("+ EURJPY 02:00(同額 14,800)",{"EJ02":1.0}),("+ EURJPY 02:00(半額 7,400)",{"EJ02":0.5}),("+ 仲値の AUDJPY(同額 14,400)",{"NKAUD":1.0}),("+ 仲値の AUDJPY(半額)",{"NKAUD":0.5}),("+ 両方(同額)",{"EJ02":1.0,"NKAUD":1.0}),("+ 両方(半額)",{"EJ02":0.5,"NKAUD":0.5})):
    t=stat(add); ef=[100*((stat(add,a,b)[0]/stat(add,a,b)[1])/(b0[n][0]/b0[n][1])-1) for n,a,b in PERS]; ok=all(e>=0 for e in ef) and ef[0]>=3
    print("%s | 月 %.1f 万 落ち込み %.1f 万 最悪月 %.1f 万 負 %d | 効率 %s%s"%(lab,t[0]/1e4,t[1]/1e4,t[2]/1e4,t[3]," / ".join("%+.0f%%"%e for e in ef)," ★" if ok else ""))

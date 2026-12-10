"""Q148: 仲値 × 直近のふだんの日の同じ時刻(09:55 → 10:05)の向き。ゴトー日以外の日に、5 通貨がこの 10 分で上げた割合を直近 N 日で平均し、
 上げ優勢(> しきい値)なら仲値の賭け金を減らす / 見送る。合格の 10 本(v1.48 の賭け金)の 15 年の全体の効率で比べる。境目(N = 20 / 30 / 60 日、しきい値 0.52 / 0.55 / 0.60)を動かして確かめる。
 q126_15y_portfolio.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外"); SC=1.64/2.67
hist=[]; NKD={}; d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    if d.weekday()<5 and not L.is_gotobi(d):
        u=[]
        for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
            b,c=at(p,T(d,0,55)),at(p,T(d,1,5))
            if b and c: u.append(c>b)
        if u: hist.append((d,sum(u)/len(u)))
    d+=dt.timedelta(days=1)
def drift(d,N):
    r=[u for dd,u in hist if 0<(d-dd).days<=N]; return None if len(r)<N*0.4 else sum(r)/len(r)
base=[(k,SC*sum(C[g].get(k,0.0) for g in G if g not in OFF)) for k in days]; nk={k:SC*C["仲値"].get(k,0.0) for k in days}
def stat(S_,lo_="0",hi_="9"):
    cum=pk=dd=0.0; mon=collections.defaultdict(float)
    for k,x in S_:
        if lo_<=k<hi_: cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[k[:7]]+=x
    return cum/len(mon),dd,min(mon.values())
PERS=(("15 年","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9"))
b0={n:stat(base,a,b) for n,a,b in PERS}
print("今の形: 月 %.1f 万 落ち込み %.1f 万"%(b0["15 年"][0]/1e4,b0["15 年"][1]/1e4))
for N in (20,30,60):
    for th in (0.52,0.55,0.60):
        for m in (0.5,0.0):
            S_=[]; nset=0
            for k,x in base:
                dr=drift(dt.date.fromisoformat(k),N) if nk.get(k) else None
                if dr is not None and dr>th: x=x-(1-m)*nk[k]; nset+=1
                S_.append((k,x))
            t=stat(S_); ef=[100*((stat(S_,a,b)[0]/stat(S_,a,b)[1])/(b0[n][0]/b0[n][1])-1) for n,a,b in PERS]; ok=all(e>=0 for e in ef) and ef[0]>=3
            print("N=%d しきい値 %.2f 仲値 ×%.1f(該当 %d 日): 月 %.1f 万 落ち込み %.1f 万 最悪月 %.1f 万 | 効率 %s%s"%(N,th,m,nset,t[0]/1e4,t[1]/1e4,t[2]/1e4," / ".join("%+.0f%%"%e for e in ef)," ★" if ok else ""))

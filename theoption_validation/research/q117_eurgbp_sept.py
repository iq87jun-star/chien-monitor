"""Q117: EURGBP 夜の 9 月を外す(v1.41 の形で全体の成績を比べる)。比較のため、他の月・曜日を 1 つずつ外した場合も並べる。
基準: 月平均 ÷ 最大の落ち込み(効率)が全体・前半・後半とも +3% 以上。使い方: q105_full_with_new.py と同じ
"""
import sys,os,io,contextlib,datetime as dt
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q105_full_with_new.py"),encoding="utf-8").read(); src=src[:src.index('print("-- 既存グループ')]
__file__=os.path.join(here,"q105_full_with_new.py")
with contextlib.redirect_stdout(io.StringIO()): exec(src)
SC=2.14*1.248
W={"月曜":0.5625*0.5,"仲値":1.25,"UJ00":1.25,"UJ02":1.25,"UJ05":1.25,"AUDJPY02":1.5,"EURGBP":0.5,"EURAUD":1.5,"月末3":1,"USDCHF":1,K:2.0,"直後UJ":2.0}
def run(skip,lo="0",hi="9"):
    cum=pk=dd=0.0; mon={}
    for n,d_ in enumerate(days):
        if not lo<=d_<hi: continue
        x=SC*sum(w*V[k][n] for k,w in W.items() if not (k=="EURGBP" and skip(d_))); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[d_[:7]]=mon.get(d_[:7],0)+x
    return cum/len(mon),dd,min(mon.values()),sum(v<0 for v in mon.values())
def rep(lab,skip):
    t,a,b,r=run(skip),run(skip,"0",h),run(skip,h,"9"),run(skip,"2023-09","9")
    e=[x[0]/x[1] for x in (t,a,b,r)]; print("%s | 月 %.1f 万 落ち込み %.1f 万 最悪月 %.1f 万 マイナス月 %d | 効率 %s"%(lab,t[0]/1e4,t[1]/1e4,t[2]/1e4,t[3]," / ".join("%+.1f%%"%(100*(x/y-1)) for x,y in zip(e,E0)) if E0 else "基準")); return e
E0=None; E0=rep("今の形(v1.41)",lambda d_:False)
print("効率は 全体 / 前半 / 後半 / 直近 3 年 の順(今の形との差)")
rep("9 月を外す",lambda d_:d_[5:7]=="09")
for m in (1,4,5,7,8,10,11): rep("(比較)%d 月を外す"%m,lambda d_,m=m:int(d_[5:7])==m)
wd=lambda d_:dt.date.fromisoformat(d_).weekday()
for w_,nm in ((0,"月"),(1,"火"),(2,"水"),(4,"金")): rep("(比較)%s曜を外す"%nm,lambda d_,w_=w_:wd(d_)==w_)
rep("9 月と月曜・金曜を外す",lambda d_:d_[5:7]=="09" or wd(d_) in (0,4))
rep("EURGBP を全部外す",lambda d_:True)
# 9 月の年別(1 万円あたり)
ys={}
for n,d_ in enumerate(days):
    if d_[5:7]=="09" and V["EURGBP"][n]: ys.setdefault(d_[:4],[]).append(V["EURGBP"][n]>0)
print("9 月の年別 勝ち/本数:"," ".join("%s %d/%d"%(y,sum(v),len(v)) for y,v in sorted(ys.items())))

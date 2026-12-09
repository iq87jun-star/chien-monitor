"""Q133: 落ち込みが深くなる時期の特徴。合格の 10 本(v1.48 の賭け金)の月ごとの損益を、その月の USDJPY の向き・値動きの大きさ・米国株で分ける。前の月の状態で次の月が分かるかも見る。
q126_15y_portfolio.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外"); SC=1.64/2.67
GRP={"仲値":("仲値",),"USDJPY の夜":("USDJPY",),"その他":("AUDJPY02 下げた日","EURAUD","月末の直前 3","月末 USDCHF","月末の直後")}
mon=collections.defaultdict(lambda: collections.defaultdict(float))
for gn,gs in GRP.items():
    for g in gs:
        for k,v in C[g].items(): mon[k[:7]][gn]+=v*SC; mon[k[:7]]["全体"]+=v*SC
# USDJPY の日足(20:59 UTC)
px={}; d=dt.date(2011,12,1)
while d<=dt.date(2026,8,31):
    if d.weekday()<5:
        v=last("USDJPY",d)
        if v: px[str(d)]=v
    d+=dt.timedelta(days=1)
ds=sorted(px); F={}
for m in sorted(mon):
    dd=[k for k in ds if k[:7]==m]; pv=[k for k in ds if k<m+"-01"]
    if len(dd)<10 or not pv: continue
    seq=[px[pv[-1]]]+[px[k] for k in dd]; ret=seq[-1]/seq[0]-1; vol=statistics.mean(abs(b/a-1) for a,b in zip(seq,seq[1:])); up=sum(b>a for a,b in zip(seq,seq[1:]))/len(dd)
    sp=[x for x in sd_ if str(x)[:7]==m]; spv=[x for x in sd_ if str(x)<m+"-01"]; sret=spx[sp[-1]]/spx[spv[-1]]-1 if sp and spv else None
    F[m]=dict(ret=ret,vol=vol,eff=abs(ret)/(vol*len(dd)) if vol else 0,sret=sret)
ms=sorted(F)
def tab(title,key,cuts,labs,lag=0):
    print(title)
    for i,lab in enumerate(labs):
        sel=[m for j,m in enumerate(ms) if j>=lag and cuts[i](F[ms[j-lag]][key])]
        if not sel: continue
        print("  %s: %d か月 | 全体 月 %.1f 万(マイナス %d 回、最悪 %.1f)| 仲値 %.1f | USDJPY の夜 %.1f | その他 %.1f"%(lab,len(sel),statistics.mean(mon[m]["全体"] for m in sel)/1e4,sum(mon[m]["全体"]<0 for m in sel),min(mon[m]["全体"] for m in sel)/1e4,statistics.mean(mon[m]["仲値"] for m in sel)/1e4,statistics.mean(mon[m]["USDJPY の夜"] for m in sel)/1e4,statistics.mean(mon[m]["その他"] for m in sel)/1e4))
R3=[lambda x:x<=-0.03,lambda x:-0.03<x<=-0.01,lambda x:-0.01<x<0.01,lambda x:0.01<=x<0.03,lambda x:x>=0.03]; L3=["円高 3% 以上","円高 1〜3%","横ばい(±1%)","円安 1〜3%","円安 3% 以上"]
tab("(1) その月の USDJPY の騰落","ret",R3,L3)
vs=sorted(F[m]["vol"] for m in ms); q1,q2=vs[len(vs)//3],vs[2*len(vs)//3]
V3=[lambda x:x<q1,lambda x:q1<=x<q2,lambda x:x>=q2]; LV=["値動きが小さい月","中くらいの月","値動きが大きい月"]
tab("(2) その月の値動きの大きさ(日々の変化率の平均)","vol",V3,LV)
es=sorted(F[m]["eff"] for m in ms); e1,e2=es[len(es)//3],es[2*len(es)//3]
tab("(3) 一方向に進んだ度合い(月の騰落 ÷ 日々の動きの合計)","eff",[lambda x:x<e1,lambda x:e1<=x<e2,lambda x:x>=e2],["行ったり来たりの月","中くらい","一方向に進んだ月"])
tab("(4) その月の S&P500","sret",[lambda x:x is not None and x<=-0.03,lambda x:x is not None and -0.03<x<0.03,lambda x:x is not None and x>=0.03],["株安 3% 以上","±3% 以内","株高 3% 以上"])
print("--- 前の月の状態で、次の月を分ける(先に分かる特徴かどうか)")
tab("(5) 前の月の USDJPY の騰落","ret",R3,L3,lag=1)
tab("(6) 前の月の値動きの大きさ","vol",V3,LV,lag=1)
tab("(7) 前の月が一方向だったか","eff",[lambda x:x<e1,lambda x:e1<=x<e2,lambda x:x>=e2],["行ったり来たり","中くらい","一方向"],lag=1)
# 前の月の損益
print("(8) 前の月の損益で分ける")
for lab,f in (("前の月がマイナス",lambda x:x<0),("前の月がプラス",lambda x:x>=0)):
    sel=[m for j,m in enumerate(ms) if j>0 and f(mon[ms[j-1]]["全体"])]; print("  %s: %d か月 | 月 %.1f 万(マイナス %d 回)"%(lab,len(sel),statistics.mean(mon[m]["全体"] for m in sel)/1e4,sum(mon[m]["全体"]<0 for m in sel)))
import math
def corr(a,b):
    ma,mb=statistics.mean(a),statistics.mean(b); return sum((x-ma)*(y-mb) for x,y in zip(a,b))/math.sqrt(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))
for g in ("全体","仲値","USDJPY の夜"): print("相関(%s の月の損益): USDJPY の騰落 %.2f / 値動きの大きさ %.2f / 一方向の度合い %.2f"%(g,corr([mon[m][g] for m in ms],[F[m]["ret"] for m in ms]),corr([mon[m][g] for m in ms],[F[m]["vol"] for m in ms]),corr([mon[m][g] for m in ms],[F[m]["eff"] for m in ms])))
print("仲値と USDJPY の夜の月次の相関 %.2f"%corr([mon[m]["仲値"] for m in ms],[mon[m]["USDJPY の夜"] for m in ms]))
worst=sorted(ms,key=lambda m:mon[m]["全体"])[:10]; print("悪い月 10 個の状態: "+" / ".join("%s %.0f 万(USDJPY %+.1f%%、仲値 %.0f、夜 %.0f)"%(m,mon[m]["全体"]/1e4,100*F[m]["ret"],mon[m]["仲値"]/1e4,mon[m]["USDJPY の夜"]/1e4) for m in worst))

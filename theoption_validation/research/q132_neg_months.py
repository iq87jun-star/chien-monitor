"""Q132: v1.48(合格の 10 本・全体 × 0.616)の 15 年のマイナスの月。q126_15y_portfolio.py の前半を再利用。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外"); SC=1.64/2.67; mon=collections.defaultdict(float)
for g in G:
    if g in OFF: continue
    for k,v in C[g].items(): mon[k[:7]]+=v*SC
ms=sorted(mon); neg=[m for m in ms if mon[m]<0]
print("マイナスの月 %d / %d(%.0f%%)"%(len(neg),len(ms),100*len(neg)/len(ms)))
for a,b,n in (("2012","2016-12","2012〜16"),("2016-12","2021-12","2016〜21"),("2021-12","9999","2021〜26")):
    x=[m for m in ms if a<=m<b]; print("  %s: %d / %d"%(n,sum(mon[m]<0 for m in x),len(x)))
for lo,hi in ((0,5),(5,10),(10,20),(20,30),(30,99)): print("  −%d〜−%d 万円: %d 回"%(lo,hi,sum(-hi*1e4<=mon[m]<-lo*1e4 for m in neg)))
print("マイナスの月の一覧(万円): "+" ".join("%s %.1f"%(m,mon[m]/1e4) for m in neg))
flags=[mon[m]<0 for m in ms]; best=run=0; pairs=0
for i,f in enumerate(flags):
    run=run+1 if f else 0; best=max(best,run); pairs+=int(f and i>0 and flags[i-1])
print("連続のマイナス: 最長 %d か月、2 か月続いた回数 %d"%(best,pairs))
v=sorted(mon.values()); print("月の損益の分布(万円): 最悪 %.1f / 下位 10%% %.1f / 中央 %.1f / 上位 10%% %.1f / 最良 %.1f / 平均 %.1f"%(v[0]/1e4,v[len(v)//10]/1e4,v[len(v)//2]/1e4,v[-len(v)//10]/1e4,v[-1]/1e4,sum(v)/len(v)/1e4))
yr=collections.defaultdict(float)
for m in ms: yr[m[:4]]+=mon[m]
print("年ごとの損益(万円): "+" ".join("%s %.0f"%(y,yr[y]/1e4) for y in sorted(yr))+" | マイナスの年 %d"%sum(x<0 for x in yr.values()))

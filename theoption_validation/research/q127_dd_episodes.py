"""Q127: 15 年(v1.41 の賭け金)の落ち込みを 1 回ごとに数える。1 回 = 残高の最高値を付けてから、次に最高値を更新するまで。q126_15y_portfolio.py の前半を再利用。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
ep=[]; cum=pk=0.0; pkd=days[0]; cur=None
for k in days:
    cum+=sum(C[g].get(k,0.0) for g in G)
    if cum>=pk:
        if cur: cur["end"]=k; ep.append(cur); cur=None
        pk=cum; pkd=k
    else:
        if cur is None: cur={"start":pkd,"depth":0.0,"bottom":k,"end":None,"g":collections.defaultdict(float)}
        if pk-cum>cur["depth"]: cur["depth"]=pk-cum; cur["bottom"]=k
if cur: ep.append(cur)
for e in ep:
    for g in G: e["g"][g]=sum(v for k,v in C[g].items() if e["start"]<k<=e["bottom"])
for th in (30,50,70,100): print("落ち込み %d 万円超: %d 回(2012〜16: %d / 2016-12〜: %d)"%(th,sum(e["depth"]>th*1e4 for e in ep),sum(e["depth"]>th*1e4 and e["start"]<"2016-12" for e in ep),sum(e["depth"]>th*1e4 and e["start"]>="2016-12" for e in ep)))
print("30 万円超の一覧: 始まり → 底 → 回復 | 深さ | 底までの日数・回復までの日数 | 主な内訳")
D=lambda a,b:(dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days
for e in sorted(ep,key=lambda e:e["start"]):
    if e["depth"]>30e4:
        top=sorted(e["g"].items(),key=lambda x:x[1])[:3]
        print("  %s → %s → %s | %.1f 万 | %d 日・%s | %s"%(e["start"],e["bottom"],e["end"] or "未回復",e["depth"]/1e4,D(e["start"],e["bottom"]),("%d 日"%D(e["start"],e["end"])) if e["end"] else "-"," ".join("%s %.1f"%(g,v/1e4) for g,v in top)))

"""Q140: 落ち込み(最高値からの下げ)が 50 万円を超えた日と、その間の負けの内訳。直近 5 年(2021-09〜2026-08)。v1.47(13 本・全体 2.67)と v1.48(合格の 10 本・全体 1.64)。
 q126_15y_portfolio.py の前半を再利用(1 本ごとの記録を足す)。日付は判定日(UTC)。夜の脚は日本時間ではその翌日の 00:00〜05:00 建て。使い方: q125_legs_15y.py と同じ引数 [しきい値 万円]
"""
import sys,os
TH=float(sys.argv.pop()) if len(sys.argv)>7 else 50.0
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); src=src[:src.index("PER=((")]
a='def add(g,ds,stake,w,po): C[g][ds]+=stake*(po-1) if w else -stake'; assert a in src; TR=[]
exec(src.replace(a,'def add(g,ds,stake,w,po):\n    C[g][ds]+=stake*(po-1) if w else -stake; TR.append((ds,g,stake,bool(w),po))'))
OFF=("月曜","EURGBP","AUDJPY02 それ以外")
def report(lab,off,sc):
    daily=collections.defaultdict(float)
    for ds,g,st,w,po in TR:
        if g not in off: daily[ds]+=sc*(st*(po-1) if w else -st)
    ks=sorted(daily); cum=pk=0.0; pkd=ks[0]; dd={}; peak_of={}
    for k in ks:
        cum+=daily[k]
        if cum>=pk: pk=cum; pkd=k
        dd[k]=pk-cum; peak_of[k]=pkd
    win=[k for k in ks if k>="2021-09"]; over=[k for k in win if dd[k]>TH*1e4]
    print("==== %s: 直近 5 年の最大の落ち込み %.1f 万円(%s)。%.0f 万円を超えた日は %d 日"%(lab,max(dd[k] for k in win)/1e4,max(win,key=lambda k:dd[k]),TH,len(over)))
    eps=collections.OrderedDict()
    for k in over: eps.setdefault(peak_of[k],[]).append(k)
    for p0,dayso in eps.items():
        bottom=max(dayso,key=lambda k:dd[k]); print("-- 最高値 %s の後。%.0f 万円超の日: %s(%d 日)。底 %s(%.1f 万円)"%(p0,TH," ".join("%s(%.1f)"%(k[5:],dd[k]/1e4) for k in dayso[:12])+(" …" if len(dayso)>12 else ""),len(dayso),bottom,dd[bottom]/1e4))
        seg=[t for t in TR if p0<t[0]<=bottom and t[1] not in off]; g=collections.defaultdict(lambda:[0,0,0.0])
        for ds,gn,st,w,po in seg: x=g[gn]; x[0]+=w; x[1]+=not w; x[2]+=sc*(st*(po-1) if w else -st)
        print("   脚ごとの合計(最高値の翌日 〜 底): "+" / ".join("%s %d 勝 %d 敗 %+.1f 万"%(gn,x[0],x[1],x[2]/1e4) for gn,x in sorted(g.items(),key=lambda kv:kv[1][2])))
        print("   負けた日の内訳(1 日で −5 万円以上):")
        for k in ks:
            if p0<k<=bottom and daily[k]<=-5e4:
                dg=collections.defaultdict(lambda:[0,0,0.0])
                for ds,gn,st,w,po in seg:
                    if ds==k: x=dg[gn]; x[0]+=w; x[1]+=not w; x[2]+=sc*(st*(po-1) if w else -st)
                print("     %s(%s)%+.1f 万: "%(k,"月火水木金土日"[dt.date.fromisoformat(k).weekday()],daily[k]/1e4)+"、".join("%s %d 本中 %d 本負け(%+.1f 万)"%(gn,x[0]+x[1],x[1],x[2]/1e4) for gn,x in dg.items() if x[1]))
report("v1.47(今まで動かしていた形。13 本・全体 2.67)",(),1.0)
report("v1.48(合格の 10 本・全体 1.64)",OFF,1.64/2.67)

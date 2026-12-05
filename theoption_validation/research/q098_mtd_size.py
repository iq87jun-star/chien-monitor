"""Q098: S&P500 の月間上昇の大きさで、月末の値決めの直前(本番の月末脚)・直後(Q091)を分ける。q094_fix_pairs.py の前半を再利用。
使い方: python3 -I q098_mtd_size.py <q094 と同じ 5 つの引数>
"""
import sys,os,collections,statistics
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"q094_fix_pairs.py"),encoding="utf-8").read(); g={}; exec(src[:src.index('print("== Q094')],g)
UPM,USD,at,fixt,won,rep,dt=[g[k] for k in ("UPM","USD","at","fixt","won","rep","dt")]
xs=[x for _,x in UPM]; print("株高の月 %d 回、月間上昇の中央値 %.2f%%(四分位 %.2f / %.2f)"%(len(xs),100*statistics.median(xs),100*statistics.quantiles(xs,n=4)[0],100*statistics.quantiles(xs,n=4)[2]))
def run(lab,thr):
    PRE={True:[],False:[]}; POST={True:[],False:[]}; B23={True:[],False:[]}; hm=[]; yen=collections.defaultdict(float)
    for d,x in UPM:
        big=(None if len(hm)<10 else x>statistics.median(hm)) if thr is None else x>thr; hm.append(x)
        if big is None: continue
        fx=fixt(d)
        for p in USD:
            a,b,c=at(p,fx-dt.timedelta(hours=1)),at(p,fx,0),at(p,fx+dt.timedelta(hours=1))
            if a and b: PRE[big].append((str(d),won(p,a,b,low=False)))
            if b and c:
                w=won(p,b,c); POST[big].append((str(d),w))
                if big: yen[str(d)]+=20200*(0.9 if w else -1)
    print("--",lab)
    rep("直前(本番)大きい月",PRE[True],1/1.9); rep("直前(本番)小さい月",PRE[False],1/1.9); rep("直後 大きい月",POST[True],1/1.9); rep("直後 小さい月",POST[False],1/1.9)
    v=list(yen.values()); cum=pk=dd=0
    for z in v: cum+=z; pk=max(pk,cum); dd=max(dd,pk-cum)
    yr=collections.defaultdict(float)
    for k,z in yen.items(): yr[k[:4]]+=z
    print("   直後・大きい月だけ・4 本 × 20,200 円: %d 回、月平均(119 か月)%.0f 円、負けの回 %d、1 回の最悪 %.0f、最大の落ち込み %.0f、マイナスの年 %s"%(len(v),sum(v)/119,sum(z<0 for z in v),min(v),dd,[k for k,z in sorted(yr.items()) if z<0]))
run("しきい値 = それまでの中央値(Q095 と同じ)",None)
for t in (0.015,0.02,0.025,0.03): run("固定のしきい値 %.1f%%"%(100*t),t)

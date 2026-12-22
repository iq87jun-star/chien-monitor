"""Q199 (4): 今の全体(夜の EURJPY・GBPJPY は半額)の日ごとの損益を 20 営業日のかたまりで並べ替え、落ち込みで半分にする決まり込みの最大の落ち込みの分布を出す。額は 50 万円版(×2.23)。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q178b_with_dd_rule.py"),encoding="utf-8").read(); src=src[:src.index("w0=np.array")].replace('print("== 群ごと','0 and print("== 群ごと').replace("for i,g in enumerate(G):\n    e=np.eye","for i,g in enumerate(G[:0]):\n    e=np.eye"); exec(src)
K=2.23/1.34; w=np.array([1.0 if g in BASE else 0.5 for g in G])*K; x=M@w; HALF,REST=272000,136000; per=int(round(len(days)/Y(ALL)))
def run(v):
    cum=pk=0.0; half=False; real=rpk=0.0; top=0.0
    for a in v:
        real+=a*(0.5 if half else 1.0); rpk=max(rpk,real); top=max(top,rpk-real); cum+=a; pk=max(pk,cum); dd=pk-cum; half=True if dd>HALF else False if dd<=REST else half
    return top,real
t,r=run(x); print("15 年そのまま: 年の利益 %.0f 万 | 最大の落ち込み %.0f 万 | 1 年の営業日 %d"%(r/Y(ALL)/1e4,t/1e4,per))
rng=np.random.default_rng(199); B=20; nb=len(x)-B+1
for label,shift in (("計算どおり",0.0),("毎日の損益を一律に下げ、年の利益を 3 分の 2 にした場合",-x.mean()/3),("年の利益を半分にした場合",-x.mean()/2)):
    for yrs in (1,3):
        n=per*yrs; R=[]
        for _ in range(5000):
            st=rng.integers(0,nb,size=n//B+1); v=np.concatenate([x[s:s+B] for s in st])[:n]+shift; R.append(run(v))
        d=np.array([a for a,_ in R])/1e4; p=np.array([b for _,b in R])/1e4
        print("%s / %d 年: 最大の落ち込み 中央 %.0f 万・上位 25%% %.0f 万・上位 5%% %.0f 万・上位 1%% %.0f 万 | 50 万を超える %.1f%%・80 万を超える %.1f%% | 利益 中央 %.0f 万・下位 5%% %.0f 万 | 赤字で終わる %.1f%%"%(label,yrs,np.median(d),np.percentile(d,75),np.percentile(d,95),np.percentile(d,99),100*(d>50).mean(),100*(d>80).mean(),np.median(p),np.percentile(p,5),100*(p<0).mean()))

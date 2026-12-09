"""Q126: 15 年(2012-01〜2026-08)の全体の成績で、前の 5 年に再現しなかった脚を減らす・やめる案を比べる。q125_legs_15y.py の前半(読み込みと関数)を再利用。
賭け金は v1.41 の本番の額(円): 仲値 23,400(条件 2 つ ×1.5、25 日 ×1.5、月末 ×0.75)、月曜 2 通貨 × 23,500(本番 3 通貨の合計 47,000 を 2 通貨に割る。強弱なし)、EURGBP 13,400、
 AUDJPY 02:00 下げた日 24,000 / それ以外 14,400、USDJPY 3 本 33,400(円高が主因 ×1.25 / ドル安 ×0.75)、EURAUD 40,000、月末の直前 3 通貨 26,700・USDCHF 40,000、月末の直後 5 本 53,400。
 倍率は 23H 1.95・1H 1.90・15M 1.85 の固定。1 日の上限・拒否・倍率の変動は入れない。効率 = 月平均 ÷ 最大の落ち込み。
使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q125_legs_15y.py"),encoding="utf-8").read(); exec(src[:src.index("R=collections.defaultdict(list)")])
C=collections.defaultdict(lambda: collections.defaultdict(float)); T=lambda d,h,m=0: dt.datetime(d.year,d.month,d.day,h,m)
def add(g,ds,stake,w,po): C[g][ds]+=stake*(po-1) if w else -stake
d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    wd=d.weekday(); ds=str(d)
    if wd<5:
        if L.is_gotobi(d):
            s=spx_up(d); km=L.GOTOBI_MULT.get(L.gotobi_kind(d),1.0)
            for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
                b,c,q=at(p,T(d,0,55)),at(p,T(d,1,5)),at(p,T(d,0,30))
                if b and c and q and s is not None:
                    n=int(b>q)+int(s)
                    if n: add("仲値",ds,23400*km*(1.5 if n==2 else 1.0),lo(p,b,c),1.85)
        if wd==0:
            for p in ("EURJPY","AUDJPY"):
                b,c=at(p,T(d,0)-dt.timedelta(hours=2),6),last(p,d)
                if b and c: add("月曜",ds,23500,hi(p,b,c),1.95)
        if wd in (0,1,2,4) and d.month in (1,4,5,7,8,9,10,11):
            b,c=at("EURGBP",T(d,14)),last("EURGBP",d)
            if b and c: add("EURGBP",ds,13400,lo("EURGBP",b,c),1.95)
        if wd<4:
            b,c,q=at("AUDJPY",T(d,17)),last("AUDJPY",d),at("AUDJPY",T(d,13))
            if b and c and q:
                if b<q: add("AUDJPY02 下げた日",ds,24000,hi("AUDJPY",b,c),1.95)
                else: add("AUDJPY02 それ以外",ds,14400,hi("AUDJPY",b,c),1.95)
            c=last("USDJPY",d)
            for h_ in (15,17,20):
                b,q=at("USDJPY",T(d,h_)),at("USDJPY",T(d,h_-4))
                if b and q and c and b<q:
                    dr=driver(T(d,h_-4),T(d,h_)); add("USDJPY",ds,33400*(1.0 if dr is None else 1.25 if dr[0] else 0.75),hi("USDJPY",b,c),1.95)
        if wd in (1,2,3):
            t1=T(d,21)-dt.timedelta(hours=22); t0=t1-dt.timedelta(hours=4); p_,q_,j=at("EURAUD",t1),at("EURAUD",t0),last("EURAUD",d); a1,a0=at("AUDUSD",t1),at("AUDUSD",t0)
            if p_ and q_ and j and a1 and a0 and p_>q_ and a1<a0: add("EURAUD",ds,40000,lo("EURAUD",p_,j),1.95)
        lastd=dt.date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
        while lastd.weekday()>=5: lastd-=dt.timedelta(days=1)
        if d==lastd:
            prev=[x for x in sd_ if x<d and (x.year,x.month)==(d.year,d.month)]; pm=[x for x in sd_ if x<dt.date(d.year,d.month,1)]
            if prev and pm:
                x=spx[prev[-1]]/spx[pm[-1]]-1; fx=fixt(d)
                for p in ("EURUSD","GBPUSD","AUDUSD"):
                    b,c,e=at(p,fx-dt.timedelta(hours=1)),at(p,fx),at(p,fx+dt.timedelta(hours=1))
                    if b and c and x>0: add("月末の直前 3",ds,26700,hi(p,b,c),1.9)
                    if c and e and x>0.025: add("月末の直後",ds,53400,lo(p,c,e),1.9)
                b,c,e=at("USDCHF",fx-dt.timedelta(hours=1)),at("USDCHF",fx),at("USDCHF",fx+dt.timedelta(hours=1))
                if b and c and x!=0: add("月末 USDCHF",ds,40000,lo("USDCHF",b,c) if x>0 else hi("USDCHF",b,c),1.9)
                if c and e and x>0.025: add("月末の直後",ds,53400,hi("USDCHF",c,e),1.9)
                c,e=at("USDJPY",fx),at("USDJPY",fx+dt.timedelta(hours=1))
                if c and e and x>0.025: add("月末の直後",ds,53400,hi("USDJPY",c,e),1.9)
    d+=dt.timedelta(days=1)
G=list(C); days=sorted(set(k for g in G for k in C[g]))
def stat(wt,lo_="0",hi_="9"):
    cum=pk=dd=0.0; mon=collections.defaultdict(float)
    for k in days:
        if not lo_<=k<hi_: continue
        x=sum(wt.get(g,1.0)*C[g].get(k,0.0) for g in G); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[k[:7]]+=x
    return cum/len(mon),dd,min(mon.values()),sum(v<0 for v in mon.values()),len(mon)
PER=(("15 年","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9"))
print("脚ごとの単独の成績(万円): 脚 | "+" | ".join(n for n,_,_ in PER))
for g in G: print("  %s | "%g+" | ".join("月 %.1f DD %.1f"%(stat({k:(1.0 if k==g else 0.0) for k in G},a,b)[0]/1e4,stat({k:(1.0 if k==g else 0.0) for k in G},a,b)[1]/1e4) for _,a,b in PER))
base={n:stat({},a,b) for n,a,b in PER}
def line(lab,wt):
    out=[]
    for n,a,b in PER:
        t=stat(wt,a,b); e=(t[0]/t[1])/(base[n][0]/base[n][1])-1; out.append("月 %.1f DD %.1f 最悪 %.1f 負 %d/%d 効率 %+.0f%%"%(t[0]/1e4,t[1]/1e4,t[2]/1e4,t[3],t[4],100*e))
    print("%s\n    "%lab+"\n    ".join("%s: %s"%(n,o) for (n,_,_),o in zip(PER,out)))
print("\n案ごとの全体の成績(万円。効率は今の形との差)")
V=[("今の形(v1.41)",{}),("月曜を半分",{"月曜":0.5}),("月曜をやめる",{"月曜":0}),("EURGBP をやめる",{"EURGBP":0}),("AUDJPY 02:00 は下げた日だけ",{"AUDJPY02 それ以外":0}),("AUDJPY 02:00 のそれ以外を半分",{"AUDJPY02 それ以外":0.5}),
   ("EURAUD を等倍(26,700)",{"EURAUD":26700/40000}),("EURAUD を半分",{"EURAUD":0.5}),("月末 USDCHF を半分",{"月末 USDCHF":0.5}),
   ("月曜・EURGBP をやめる",{"月曜":0,"EURGBP":0}),("月曜・EURGBP をやめ、AUDJPY は下げた日だけ",{"月曜":0,"EURGBP":0,"AUDJPY02 それ以外":0}),
   ("上に加えて EURAUD を等倍",{"月曜":0,"EURGBP":0,"AUDJPY02 それ以外":0,"EURAUD":26700/40000}),
   ("月曜をやめ、AUDJPY は下げた日だけ(EURGBP は残す)",{"月曜":0,"AUDJPY02 それ以外":0}),
   ("仲値を 0.75 倍",{"仲値":0.75}),("仲値を半分",{"仲値":0.5}),("仲値を 0.75 倍、AUDJPY は下げた日だけ",{"仲値":0.75,"AUDJPY02 それ以外":0}),("仲値を半分、USDJPY を 0.75 倍",{"仲値":0.5,"USDJPY":0.75})]
for lab,wt in V: line(lab,wt)

# 最悪の月と最大の落ち込みの内訳
mon=collections.defaultdict(lambda: collections.defaultdict(float))
for g in G:
    for k,v in C[g].items(): mon[k[:7]][g]+=v
tot={m:sum(v.values()) for m,v in mon.items()}
print("\n最悪の月 5 つ(万円): "+" / ".join("%s %.1f(仲値 %.1f)"%(m,tot[m]/1e4,mon[m]["仲値"]/1e4) for m in sorted(tot,key=tot.get)[:5]))
cum=pk=dd=0; pkd=None; best=None
for k in days:
    x=sum(C[g].get(k,0) for g in G); cum+=x
    if cum>pk: pk=cum; pkd=k
    if pk-cum>dd: dd=pk-cum; best=(pkd,k)
a,b=best; print("最大の落ち込み %.1f 万: %s → %s | 内訳: "%(dd/1e4,a,b)+" ".join("%s %.1f"%(g,sum(v for k,v in C[g].items() if a<k<=b)/1e4) for g in G))
print("年別の月平均(万円): "+" ".join("%s %.1f"%(y,sum(v for m,v in tot.items() if m[:4]==y)/sum(1 for m in tot if m[:4]==y)/1e4) for y in sorted(set(m[:4] for m in tot))))

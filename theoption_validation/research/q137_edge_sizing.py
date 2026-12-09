"""Q137: 勝率と本数から賭け金の倍率を決める(ケリーの考え方)。合格の 10 本を 9 つの単位に分け、単位ごとに
   勝率 p を本数で割り引く(p' = (勝ち + m × 損益分岐) ÷ (本数 + m)。本数が少ないほど損益分岐に寄せる)→ 取り分 f = p' − (1 − p') ÷ (倍率 − 1) に比例した賭け金にする。
 形: (K1) f に比例、(K2) f ÷ 同時に買う本数(仲値 5・夜 3・月末の直後 5・直前 3。一緒に負けるため)、(K3) K2 の平方根(今の形との中間)。m = 100 / 300。
 (1) 15 年の全部で倍率を決めた場合(答えを見て決めるので良く出る)、(2) 毎年 1 月に、それまでのデータだけで決め直す場合(2015 年〜。実際に使える形)。
 比べ方: 最大の落ち込みを今の形(v1.48)に揃えたときの月平均。q126_15y_portfolio.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,math
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
U=collections.OrderedDict(); 
def unit(name,cur,po,cl): U[name]=dict(cur=cur,po=po,cl=cl,tr=[])   # tr = (日, 勝ち, 掛け目)
unit("仲値・条件 2 つ",21600,1.85,5); unit("仲値・条件 1 つ",14400,1.85,5); unit("夜・円高が主因",25600,1.95,3); unit("夜・ドル安が主因",15400,1.95,3); unit("AUDJPY 02:00",14800,1.95,1)
unit("EURAUD 08:00",24600,1.95,1); unit("月末の直前 3 通貨",16400,1.9,3); unit("月末の直前 USDCHF",24600,1.9,1); unit("月末の直後 5 本",32800,1.9,5)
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
                    if n: U["仲値・条件 2 つ" if n==2 else "仲値・条件 1 つ"]["tr"].append((ds,lo(p,b,c),km))
        if wd<4:
            b,c,q=at("AUDJPY",T(d,17)),last("AUDJPY",d),at("AUDJPY",T(d,13))
            if b and c and q and b<q: U["AUDJPY 02:00"]["tr"].append((ds,hi("AUDJPY",b,c),1.0))
            c=last("USDJPY",d)
            for h_ in (15,17,20):
                b,q=at("USDJPY",T(d,h_)),at("USDJPY",T(d,h_-4))
                if b and q and c and b<q:
                    dr=driver(T(d,h_-4),T(d,h_))
                    if dr is not None: U["夜・円高が主因" if dr[0] else "夜・ドル安が主因"]["tr"].append((ds,hi("USDJPY",b,c),1.0))
        if wd in (1,2,3):
            t1=T(d,21)-dt.timedelta(hours=22); t0=t1-dt.timedelta(hours=4); p_,q_,j=at("EURAUD",t1),at("EURAUD",t0),last("EURAUD",d); a1,a0=at("AUDUSD",t1),at("AUDUSD",t0)
            if p_ and q_ and j and a1 and a0 and p_>q_ and a1<a0: U["EURAUD 08:00"]["tr"].append((ds,lo("EURAUD",p_,j),1.0))
        lastd=dt.date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
        while lastd.weekday()>=5: lastd-=dt.timedelta(days=1)
        if d==lastd:
            prev=[x for x in sd_ if x<d and (x.year,x.month)==(d.year,d.month)]; pm=[x for x in sd_ if x<dt.date(d.year,d.month,1)]
            if prev and pm:
                x=spx[prev[-1]]/spx[pm[-1]]-1; fx=fixt(d)
                for p in ("EURUSD","GBPUSD","AUDUSD"):
                    b,c,e=at(p,fx-dt.timedelta(hours=1)),at(p,fx),at(p,fx+dt.timedelta(hours=1))
                    if b and c and x>0: U["月末の直前 3 通貨"]["tr"].append((ds,hi(p,b,c),1.0))
                    if c and e and x>0.025: U["月末の直後 5 本"]["tr"].append((ds,lo(p,c,e),1.0))
                b,c,e=at("USDCHF",fx-dt.timedelta(hours=1)),at("USDCHF",fx),at("USDCHF",fx+dt.timedelta(hours=1))
                if b and c and x!=0: U["月末の直前 USDCHF"]["tr"].append((ds,lo("USDCHF",b,c) if x>0 else hi("USDCHF",b,c),1.0))
                if c and e and x>0.025: U["月末の直後 5 本"]["tr"].append((ds,hi("USDCHF",c,e),1.0))
                c,e=at("USDJPY",fx),at("USDJPY",fx+dt.timedelta(hours=1))
                if c and e and x>0.025: U["月末の直後 5 本"]["tr"].append((ds,hi("USDJPY",c,e),1.0))
    d+=dt.timedelta(days=1)
names=list(U)
def kelly(tr,po,m):
    n=len(tr); be=1/po; p=(sum(w for _,w,_ in tr)+m*be)/(n+m) if n+m else be; return max(0.0,p-(1-p)/(po-1)),p,n
def weights(cut,m,mode):
    out={}
    for nm in names:
        u=U[nm]; f,_,_=kelly([t for t in u["tr"] if t[0]<cut],u["po"],m); out[nm]=f if mode=="K1" else f/u["cl"] if mode=="K2" else math.sqrt(f/u["cl"])
    return out
def run(wfun,lo_,hi_="9"):
    """wfun(年) → 単位ごとの賭け金。日次の損益の列を返す"""
    day=collections.defaultdict(float)
    for nm in names:
        u=U[nm]
        for ds,w,km in u["tr"]:
            if lo_<=ds<hi_:
                st=wfun(ds[:4])[nm]*km; day[ds]+=st*(u["po"]-1) if w else -st
    return [day[k] for k in sorted(day)],sorted(day)
def summ(P,K):
    cum=pk=dd=0.0; mon=collections.defaultdict(float)
    for x,k in zip(P,K): cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[k[:7]]+=x
    return cum/len(mon),dd,min(mon.values()),sum(v<0 for v in mon.values()),len(mon)
cur={nm:U[nm]["cur"] for nm in names}
print("単位ごとの勝率と取り分(15 年、m = 100): 単位 | 本数 | 勝率 | 割り引いた勝率 | 取り分 f | 今の賭け金")
for nm in names:
    u=U[nm]; f,p,n=kelly(u["tr"],u["po"],100); print("  %s | %d | %.1f%% | %.1f%% | %.3f | %d"%(nm,n,100*sum(w for _,w,_ in u["tr"])/n,100*p,f,u["cur"]))
def compare(title,lo_,mk):
    P0,K0=run(lambda y:cur,lo_); b=summ(P0,K0); print(title); print("  今の形: 月 %.1f 万 落ち込み %.1f 万 最悪月 %.1f 万 負 %d/%d"%(b[0]/1e4,b[1]/1e4,b[2]/1e4,b[3],b[4]))
    for mode in ("K1","K2","K3"):
        for m in (100,300):
            wf=mk(mode,m); P,K=run(wf,lo_); t=summ(P,K); sc=b[1]/t[1]
            subs=[]
            for a_,b_ in (("0","2016-12"),("2016-12","2021-12"),("2021-12","9")):
                i=[j for j,k in enumerate(K) if max(a_,lo_)<=k<b_]; i0=[j for j,k in enumerate(K0) if max(a_,lo_)<=k<b_]
                if len(i)<50: subs.append("-"); continue
                x=summ([P[j] for j in i],[K[j] for j in i]); y=summ([P0[j] for j in i0],[K0[j] for j in i0]); subs.append("%+.0f%%"%(100*((x[0]/x[1])/(y[0]/y[1])-1)))
            print("  %s m=%d: 落ち込みを揃えた月平均 %.1f 万(%+.0f%%)最悪月 %.1f 万 負 %d | 期間別の効率 %s"%(mode,m,t[0]*sc/1e4,100*(t[0]*sc/b[0]-1),t[2]*sc/1e4,t[3]," / ".join(subs)))
compare("== (1) 15 年の全部で倍率を決める(答えを見て決めた場合)","0",lambda mode,m:(lambda y,w=weights("9",m,mode):w))
def wfmk(mode,m):
    cache={}
    def f(y):
        if y not in cache: cache[y]=weights(y+"-01-01",m,mode)
        return cache[y]
    return f
compare("== (2) 毎年 1 月に、それまでのデータだけで決め直す(2015 年〜)","2015",wfmk)
w15=weights("9",100,"K2"); tot=sum(w15[n]*len(U[n]["tr"]) for n in names); totc=sum(cur[n]*len(U[n]["tr"]) for n in names)
print("K2(m=100、15 年)の賭け金の比(総額を今に揃えた円): "+" / ".join("%s %d"%(n,round(w15[n]*totc/tot,-2)) for n in names))
w3=weights("9",100,"K3"); tot=sum(w3[n]*len(U[n]["tr"]) for n in names); print("K3(m=100、15 年): "+" / ".join("%s %d"%(n,round(w3[n]*totc/tot,-2)) for n in names))

"""Q136: Q134・Q135 と同じ見方を残りの脚に。発注の前に分かる区分ごとに、3 期間の勝率と「その区分を見送った場合の全体の効率」を出す。
 脚: AUDJPY 02:00(下げた日)/ EURAUD 08:00 / 仲値(通貨別・条件別)/ 月末の直前・直後。合格の 10 本(v1.48 の賭け金)。
 基準: 区分の勝率が 3 期間とも損益分岐未満の向きで、見送ると効率が 15 年と 3 期間のすべてで今の形以上(15 年 +3% 以上)。
 q126_15y_portfolio.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外"); SC=1.64/2.67
PX=collections.defaultdict(lambda: collections.defaultdict(float)); W=collections.defaultdict(list); BEOF={}
def put(tags,ds,st,w,po):
    for t in tags: PX[t][ds]+=st*(po-1) if w else -st; W[t].append((ds,w)); BEOF[t]=1/po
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
                    if n: put(["仲値 通貨: "+p,"仲値 条件: "+("2 つ" if n==2 else "上げだけ" if b>q else "株高だけ")],ds,23400*km*(1.5 if n==2 else 1.0),lo(p,b,c),1.85)
        if wd<4:
            b,c,q=at("AUDJPY",T(d,17)),last("AUDJPY",d),at("AUDJPY",T(d,13)); q8=at("AUDJPY",T(d,9)); a1,a0,u1,u0=at("AUDUSD",T(d,17)),at("AUDUSD",T(d,13)),at("USDJPY",T(d,17)),at("USDJPY",T(d,13))
            if b and c and q and b<q:
                f=(q/b-1)*10000; tg=["AUDJPY 下げ幅: "+("0.05% 未満" if f<5 else "0.05〜0.15%" if f<15 else "0.15〜0.30%" if f<30 else "0.30% 以上"),"AUDJPY 曜日: "+"月火水木"[wd]]
                if q8: tg.append("AUDJPY "+("下げ続き" if q8>q else "直前だけ下げた"))
                if a1 and a0 and u1 and u0: tg.append("AUDJPY 主因: "+("円高(USDJPY も下げ)" if u1<u0 and (u0/u1)>(a0/a1) else "豪ドル安"))
                put(tg,ds,24000,hi("AUDJPY",b,c),1.95)
        if wd in (1,2,3):
            t1=T(d,21)-dt.timedelta(hours=22); t0=t1-dt.timedelta(hours=4); p_,q_,j=at("EURAUD",t1),at("EURAUD",t0),last("EURAUD",d); a1,a0=at("AUDUSD",t1),at("AUDUSD",t0); e1,e0=at("EURUSD",t1),at("EURUSD",t0)
            if p_ and q_ and j and a1 and a0 and p_>q_ and a1<a0:
                f=(p_/q_-1)*10000; tg=["EURAUD 上げ幅: "+("0.05% 未満" if f<5 else "0.05〜0.15%" if f<15 else "0.15〜0.30%" if f<30 else "0.30% 以上"),"EURAUD 曜日: "+"月火水木金"[wd]]
                if e1 and e0: tg.append("EURAUD ユーロ: "+("ユーロも上げ" if e1>e0 else "ユーロは下げ(豪ドル安だけ)"))
                put(tg,ds,40000,lo("EURAUD",p_,j),1.95)
        lastd=dt.date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
        while lastd.weekday()>=5: lastd-=dt.timedelta(days=1)
        if d==lastd:
            prev=[x for x in sd_ if x<d and (x.year,x.month)==(d.year,d.month)]; pm=[x for x in sd_ if x<dt.date(d.year,d.month,1)]
            if prev and pm:
                x=spx[prev[-1]]/spx[pm[-1]]-1; fx=fixt(d); sz="株高 2.5% 超" if x>0.025 else "株高 2.5% 以下"; qe="四半期末" if d.month%3==0 else "それ以外の月末"
                for p in ("EURUSD","GBPUSD","AUDUSD"):
                    b,c,e=at(p,fx-dt.timedelta(hours=1)),at(p,fx),at(p,fx+dt.timedelta(hours=1))
                    if b and c and x>0: put(["月末の直前 通貨: "+p,"月末の直前 3 通貨: "+sz,"月末の直前 3 通貨: "+qe],ds,26700,hi(p,b,c),1.9)
                    if c and e and x>0.025: put(["月末の直後 通貨: "+p,"月末の直後: "+qe],ds,53400,lo(p,c,e),1.9)
                b,c,e=at("USDCHF",fx-dt.timedelta(hours=1)),at("USDCHF",fx),at("USDCHF",fx+dt.timedelta(hours=1))
                if b and c and x!=0: put(["月末の直前 USDCHF: "+("株高の月" if x>0 else "株安の月")],ds,40000,lo("USDCHF",b,c) if x>0 else hi("USDCHF",b,c),1.9)
                if c and e and x>0.025: put(["月末の直後 通貨: USDCHF","月末の直後: "+qe],ds,53400,hi("USDCHF",c,e),1.9)
                c,e=at("USDJPY",fx),at("USDJPY",fx+dt.timedelta(hours=1))
                if c and e and x>0.025: put(["月末の直後 通貨: USDJPY","月末の直後: "+qe],ds,53400,hi("USDJPY",c,e),1.9)
    d+=dt.timedelta(days=1)
PERS=(("15 年","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9"))
base=[(k,SC*sum(C[g].get(k,0.0) for g in G if g not in OFF)) for k in days]
def stat(adj,lo_="0",hi_="9"):
    cum=pk=dd=0.0; n=set()
    for k,x in base:
        if not lo_<=k<hi_: continue
        x+=SC*sum(m*PX[t].get(k,0.0) for t,m in adj.items()); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); n.add(k[:7])
    return cum/len(n),dd
b0={n:stat({},a,b) for n,a,b in PERS}
print("区分 | 勝率 15 年(本数)| 2012〜16 | 2016〜21 | 2021〜26 | 見送った場合の効率(15 年 / 3 期間)| 15 年の月平均と落ち込み(万円)")
for t in sorted(W):
    wr=[(100*sum(w for k,w in W[t] if a<=k<b)/max(1,sum(1 for k,w in W[t] if a<=k<b)),sum(1 for k,w in W[t] if a<=k<b)) for n,a,b in PERS]
    ef=[]; 
    for n,a,b in PERS:
        s_=stat({t:-1},a,b); ef.append(100*((s_[0]/s_[1])/(b0[n][0]/b0[n][1])-1))
    s15=stat({t:-1}); ok=all(e>=0 for e in ef) and ef[0]>=3
    print("%s | %.1f%%(%d)| %s | %s | %.1f / %.1f"%(t.ljust(30),wr[0][0],wr[0][1]," | ".join("%.1f(%d)"%x for x in wr[1:])," / ".join("%+.0f%%"%e for e in ef)+(" ★" if ok else ""),s15[0]/1e4,s15[1]/1e4))
print("今の形: 月 %.1f 万、落ち込み %.1f 万"%(b0["15 年"][0]/1e4,b0["15 年"][1]/1e4))

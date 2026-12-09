"""Q135: Q134 の 2 候補を 3 つの期間で確かめる。(A) 月末のゴトー日の仲値を見送る、(B) USDJPY の夜を直前 4 時間の下げ幅で分ける(小さすぎる 0.05% 未満 / 大きすぎる 0.5% 超を減らす・やめる)、
 参考 (C) 円高で来た朝の仲値、(D) 下げ続きかどうか。合格の 10 本(v1.48 の賭け金)の全体の効率(月平均 ÷ 最大の落ち込み)で比べる。
 基準: 勝率の差が 3 期間とも同じ向き、かつ全体の効率が 15 年と 3 期間のすべてで今の形以上(15 年で +3% 以上)。
 q126_15y_portfolio.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); exec(src[:src.index("PER=((")])
OFF=("月曜","EURGBP","AUDJPY02 それ以外"); SC=1.64/2.67
PX=collections.defaultdict(lambda: collections.defaultdict(float)); W=collections.defaultdict(list)   # 部分の系列と勝敗
def spx_ret(d_):
    prev=[x for x in sd_ if x<d_][-2:]; return None if len(prev)<2 else spx[prev[1]]/spx[prev[0]]-1
d=dt.date(2012,1,2)
while d<=dt.date(2026,8,28):
    wd=d.weekday(); ds=str(d)
    if wd<5 and L.is_gotobi(d):
        s=spx_up(d); kind=L.gotobi_kind(d); km=L.GOTOBI_MULT.get(kind,1.0); pvd=max(x for x in (d-dt.timedelta(days=i) for i in range(1,5)) if x.weekday()<5); pv=last("USDJPY",pvd); u=at("USDJPY",T(d,0,55)); yen_am=bool(pv and u and u/pv-1<-0.0004)
        for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"):
            b,c,q=at(p,T(d,0,55)),at(p,T(d,1,5)),at(p,T(d,0,30))
            if b and c and q and s is not None:
                n=int(b>q)+int(s)
                if n:
                    st=23400*km*(1.5 if n==2 else 1.0); w=lo(p,b,c); v=st*0.85 if w else -st
                    for tag in (["仲値:"+{"25":"25 日","eom":"月末","other":"その他"}[kind]]+(["仲値:円高で来た朝"] if yen_am else ["仲値:それ以外の朝"])): PX[tag][ds]+=v; W[tag].append((ds,w))
    if wd<4:
        c=last("USDJPY",d)
        for h_ in (15,17,20):
            b,q=at("USDJPY",T(d,h_)),at("USDJPY",T(d,h_-4)); q8=at("USDJPY",T(d,h_-8) if h_>=8 else T(d,0))
            if b and q and c and b<q:
                dr=driver(T(d,h_-4),T(d,h_)); st=33400*(1.0 if dr is None else 1.25 if dr[0] else 0.75); w=hi("USDJPY",b,c); v=st*0.95 if w else -st; f=(q/b-1)*10000
                tg="夜:下げ 0.05% 未満" if f<5 else "夜:下げ 0.05〜0.12%" if f<12 else "夜:下げ 0.12〜0.24%" if f<24 else "夜:下げ 0.24〜0.5%" if f<50 else "夜:下げ 0.5% 超"
                for tag in (tg,"夜:下げ続き" if (q8 and q8>q) else "夜:直前だけ下げた"): PX[tag][ds]+=v; W[tag].append((ds,w))
                for th in (2,3,4,6,8,10):
                    if f<th: PX["th%d"%th][ds]+=v; W["th%d"%th].append((ds,w))
                PX["h%d"%h_][ds]+=v if f<5 else 0
    d+=dt.timedelta(days=1)
PERS=(("15 年","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9"))
print("== 勝率(期間別)")
for tag in sorted(t for t in W if not t.startswith("th")):
    BE=1/1.85 if tag.startswith("仲値") else 1/1.95
    print("  %s | "%tag+" | ".join("%s %.1f%%(%d)"%(n,100*sum(w for k,w in W[tag] if a<=k<b)/max(1,sum(1 for k,w in W[tag] if a<=k<b)),sum(1 for k,w in W[tag] if a<=k<b)) for n,a,b in PERS)+" | 損益分岐 %.2f"%(100*BE))
base=[(k,SC*sum(C[g].get(k,0.0) for g in G if g not in OFF)) for k in days]
def stat(adj,lo_="0",hi_="9"):
    cum=pk=dd=0.0; mon=collections.defaultdict(float)
    for k,x in base:
        if not lo_<=k<hi_: continue
        x+=SC*sum(m*PX[tag].get(k,0.0) for tag,m in adj.items()); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[k[:7]]+=x
    return cum/len(mon),dd,min(mon.values()),sum(v<0 for v in mon.values())
b0={n:stat({},a,b) for n,a,b in PERS}
print("== 全体の成績(万円。adj = その区分の賭け金の増減。−1 で見送り、−0.5 で半分)")
def line(lab,adj):
    out=[]
    for n,a,b in PERS:
        t=stat(adj,a,b); out.append("%s 月 %.1f 落ち込み %.1f 最悪月 %.1f 負 %d 効率 %+.0f%%"%(n,t[0]/1e4,t[1]/1e4,t[2]/1e4,t[3],100*((t[0]/t[1])/(b0[n][0]/b0[n][1])-1)))
    print("  "+lab+"\n      "+"\n      ".join(out))
line("今の形(v1.48)",{})
line("(A) 月末のゴトー日の仲値を見送る",{"仲値:月末":-1})
line("(A') 月末のゴトー日の仲値を半分",{"仲値:月末":-0.5})
line("(B1) 夜: 下げ 0.05% 未満を見送る",{"夜:下げ 0.05% 未満":-1})
line("(B2) 夜: 下げ 0.5% 超を見送る",{"夜:下げ 0.5% 超":-1})
line("(B3) 夜: 0.05% 未満と 0.5% 超を見送る",{"夜:下げ 0.05% 未満":-1,"夜:下げ 0.5% 超":-1})
line("(B4) 夜: 0.05% 未満と 0.5% 超を半分",{"夜:下げ 0.05% 未満":-0.5,"夜:下げ 0.5% 超":-0.5})
line("(C) 円高で来た朝の仲値を半分",{"仲値:円高で来た朝":-0.5})
line("(D) 夜: 直前だけ下げた日を半分",{"夜:直前だけ下げた":-0.5})
line("(A)+(B1)",{"仲値:月末":-1,"夜:下げ 0.05% 未満":-1})
print("== (B1) の境目を動かす(下げが境目より小さい日を見送る)")
for th in (2,3,4,6,8,10):
    r=W["th%d"%th]; line("境目 0.%02d%%(見送る本数 %d、その勝率 %.1f%%)"%(th,len(r),100*sum(w for _,w in r)/len(r)),{"th%d"%th:-1})
print("== (B1) を時刻ごとに(0.05% 未満を見送る)")
for h_,nm in ((15,"00:00"),(17,"02:00"),(20,"05:00")): line(nm+" だけ",{"h%d"%h_:-1})

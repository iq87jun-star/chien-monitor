"""Q144: 今動いている v1.47(13 本・全体 2.67)と、候補(合格の 10 本・全体 1.64 × 1.36 = 2.23・落ち込み 27.2 万円で半分 / 13.6 万円で戻す)の成績の比較と、直近 3 年の月次。参考に v1.48。
 計算の終わりを 2026-12-04 まで延ばす(2026 年の 18〜31 週 = 5〜7 月ごろは分足が無い)。q141_stop_rules.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,io,contextlib
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q141_stop_rules.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q141_stop_rules.py"); src=src[:src.index('print("N1 仲値')]
a='exec(src.replace(a,'; assert a in src; src=src.replace(a,'exec(src.replace("dt.date(2026,8,28)","dt.date(2026,12,4)").replace(a,')
with contextlib.redirect_stdout(io.StringIO()): exec(src)
K=1.36
v147=collections.defaultdict(float)
for ds,g,st,w,po in TR: v147[ds]+=st*(po-1) if w else -st
S147=sorted(v147.items()); S148=base
half_days=collections.defaultdict(int); tot_days=collections.defaultdict(int)
def d1(X_):
    def r(s,k,g):
        if g!="全体": return 1.0
        dd=s["paper_pk"]-s["paper_cum"]
        if dd>X_*1e4: s["half"]=True
        elif dd<X_*0.5e4: s["half"]=False
        tot_days[k[:7]]+=1; half_days[k[:7]]+=s["half"]
        return 0.5 if s["half"] else 1.0
    return r
SN=[(k,x*K) for k,x in run(d1(20))]
def eps(S_,lo_="0",hi_="9"):
    out=[]; cum=pk=0.0; cur=0.0
    for k,x in S_:
        if not lo_<=k<hi_: continue
        cum+=x
        if cum>=pk:
            if cur: out.append(cur)
            cur=0.0; pk=cum
        else: cur=max(cur,pk-cum)
    if cur: out.append(cur)
    return sorted(out,reverse=True)+[0,0]
P2=(("全期間(2012-01〜2026-12)","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9"),("直近 3 年(2023-12〜)","2023-12","9"),("直近 1 年(2025-12〜)","2025-12","9"))
for lab,S_ in (("v1.47(今動いている形)",S147),("v1.48(参考)",S148),("候補: 10 本 × 1.36 + 落ち込みで半分",SN)):
    print("== "+lab)
    for n,a_,b_ in P2:
        t=summ(S_,a_,b_); e=eps(S_,a_,b_); nm=len(set(k[:7] for k,_ in S_ if a_<=k<b_))
        print("   %s: 月 %.1f 万 | 落ち込み 1 位 %.1f / 2 位 %.1f 万 | 最悪月 %.1f 万 | マイナスの月 %d/%d | 30 万超 %d 回・50 万超 %d 回"%(n,t[0]/1e4,e[0]/1e4,e[1]/1e4,t[2]/1e4,t[3],nm,sum(v>30e4 for v in e),sum(v>50e4 for v in e)))
def monthly(S_):
    m=collections.defaultdict(float)
    for k,x in S_: m[k[:7]]+=x
    return m
m1,m2,m3=monthly(S147),monthly(S148),monthly(SN); nd=collections.Counter(k[:7] for k,_ in S148)
print("== 月次(万円): 月 | v1.47 | v1.48 | 候補 | 候補が半分だった日 / 取引のあった日")
c1=c2=c3=0.0
for m in sorted(m1):
    if m<"2023-12": continue
    c1+=m1[m]; c2+=m2.get(m,0); c3+=m3.get(m,0)
    print("  %s | %+.1f | %+.1f | %+.1f | %d / %d%s"%(m,m1[m]/1e4,m2.get(m,0)/1e4,m3.get(m,0)/1e4,half_days.get(m,0),nd.get(m,0)," ※データが一部" if nd.get(m,0)<12 else ""))
print("  3 年の合計 | %+.0f | %+.0f | %+.0f"%(c1/1e4,c2/1e4,c3/1e4))
ys=collections.defaultdict(lambda:[0.0,0.0,0.0])
for m in m1: ys[m[:4]][0]+=m1[m]; ys[m[:4]][1]+=m2.get(m,0); ys[m[:4]][2]+=m3.get(m,0)
print("== 年次(万円): "+" / ".join("%s %.0f・%.0f・%.0f"%(y,v[0]/1e4,v[1]/1e4,v[2]/1e4) for y,v in sorted(ys.items())))

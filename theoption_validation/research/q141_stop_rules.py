"""Q141: 今の倍率(v1.48)のまま、止める・減らす決まりで落ち込みを防げるか。前の日までの結果だけで判断する決まりを 15 年で試す。止めている間も紙の上の勝敗は数え続ける。
 決まり:
  N1 仲値: 全敗に近い日(勝ち 1 本以下)が K 回続いたら、次の M 回を休む
  N2 仲値: 直近 L 回(日)の紙の上の損益の合計がマイナスなら休む(プラスに戻るまで)
  N3 仲値: 直近 L 回の紙の上の損益がマイナスなら半分
  U1 夜: 全敗の夜(買った 2〜3 本が全部負け)の次の夜を休む / 2 回続いたら次を休む
  U2 夜: 直近 L 夜の紙の上の損益がマイナスなら休む
  M1 全体: その月の損益が −X 万円を割ったら、月末まで全部休む
  D1 全体: 最高値からの落ち込みが X 万円を超えたら、落ち込みが X の半分に戻るまで全体を半分(紙の上の残高で判断)
 比べ方: 月平均・最大の落ち込み・効率(月平均 ÷ 落ち込み)を 15 年と 3 期間で。基準 = 効率が全期間で今の形以上、15 年 +3% 以上。
 q126_15y_portfolio.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q126_15y_portfolio.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q126_15y_portfolio.py"); src=src[:src.index("PER=((")]
a='def add(g,ds,stake,w,po): C[g][ds]+=stake*(po-1) if w else -stake'; assert a in src; TR=[]
exec(src.replace(a,'def add(g,ds,stake,w,po):\n    C[g][ds]+=stake*(po-1) if w else -stake; TR.append((ds,g,stake,bool(w),po))'))
OFF=("月曜","EURGBP","AUDJPY02 それ以外"); SC=1.64/2.67
D=collections.defaultdict(lambda: collections.defaultdict(lambda:[0,0,0.0]))   # 日 → 群 → [勝ち, 本数, 損益]
for ds,g,st,w,po in TR:
    if g in OFF: continue
    gg="仲値" if g=="仲値" else "夜" if g=="USDJPY" else "他"; x=D[ds][gg]; x[0]+=w; x[1]+=1; x[2]+=SC*(st*(po-1) if w else -st)
ks=sorted(D)
def run(rule):
    """rule(state, 日, 群) → その日のその群の掛け目(0〜1)。state は紙の上の履歴"""
    st=dict(nk=[],uj=[],mon=collections.defaultdict(float),real_mon=collections.defaultdict(float),paper_cum=0.0,paper_pk=0.0,half=False); out=[]
    for k in ks:
        day=0.0; allm=rule(st,k,"全体")
        for gg,x in D[k].items():
            m=allm*rule(st,k,gg); day+=m*x[2]
        out.append((k,day)); st["real_mon"][k[:7]]+=day
        if "仲値" in D[k]: x=D[k]["仲値"]; st["nk"].append((x[0]<=1,x[2]))
        if "夜" in D[k]: x=D[k]["夜"]; st["uj"].append((x[0]==0 and x[1]>=2,x[2]))
        p=sum(x[2] for x in D[k].values()); st["paper_cum"]+=p; st["paper_pk"]=max(st["paper_pk"],st["paper_cum"])
    return out
def summ(S,lo_="0",hi_="9"):
    cum=pk=dd=0.0; mon=collections.defaultdict(float)
    for k,x in S:
        if lo_<=k<hi_: cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[k[:7]]+=x
    return cum/len(mon),dd,min(mon.values()),sum(v<0 for v in mon.values())
PERS=(("15 年","0","9"),("2012〜16","0","2016-12"),("2016〜21","2016-12","2021-12"),("2021〜26","2021-12","9"))
base=run(lambda s,k,g:1.0); b0={n:summ(base,a,b) for n,a,b in PERS}
print("今の形(v1.48): "+" | ".join("%s 月 %.1f 落ち込み %.1f 最悪月 %.1f"%(n,b0[n][0]/1e4,b0[n][1]/1e4,b0[n][2]/1e4) for n,_,_ in PERS))
res=[]
def test(lab,rule):
    S_=run(rule); t=summ(S_); ef=[100*((summ(S_,a,b)[0]/summ(S_,a,b)[1])/(b0[n][0]/b0[n][1])-1) for n,a,b in PERS]; ok=all(e>=0 for e in ef) and ef[0]>=3
    y5=summ(S_,"2021-09","9"); res.append((ef[0],lab)); print("  %s | 月 %.1f 万 落ち込み %.1f 万 最悪月 %.1f 万 負 %d | 効率 %s%s | 直近 5 年の落ち込み %.1f 万"%(lab.ljust(34),t[0]/1e4,t[1]/1e4,t[2]/1e4,t[3]," / ".join("%+.0f%%"%e for e in ef)," ★" if ok else "",y5[1]/1e4))
def tail_bad(h,K): return len(h)>=K and all(b for b,_ in h[-K:])
def since_streak(h,K,M):
    """直近 M 回のどこかで「K 連続の悪い日」が終わっていれば休み"""
    for j in range(1,M+1):
        hh=h[:len(h)-j+1]
        if len(hh)>=K and all(b for b,_ in hh[-K:]): return True
    return False
print("N1 仲値: 全敗に近い日が K 回続いたら次の M 回を休む")
for K in (1,2,3):
    for M in (1,2,3): test("K=%d M=%d"%(K,M),lambda s,k,g,K=K,M=M:0.0 if g=="仲値" and since_streak(s["nk"],K,M) else 1.0)
print("N2 / N3 仲値: 直近 L 回の紙の上の損益がマイナスなら 休む / 半分")
for L_ in (3,5,8,12):
    test("L=%d 休む"%L_,lambda s,k,g,L_=L_:0.0 if g=="仲値" and len(s["nk"])>=L_ and sum(p for _,p in s["nk"][-L_:])<0 else 1.0)
    test("L=%d 半分"%L_,lambda s,k,g,L_=L_:0.5 if g=="仲値" and len(s["nk"])>=L_ and sum(p for _,p in s["nk"][-L_:])<0 else 1.0)
print("U1 夜: 全敗の夜が K 回続いたら次を休む")
for K in (1,2): test("K=%d"%K,lambda s,k,g,K=K:0.0 if g=="夜" and tail_bad(s["uj"],K) else 1.0)
print("U2 夜: 直近 L 夜の紙の上の損益がマイナスなら休む")
for L_ in (3,5,10): test("L=%d"%L_,lambda s,k,g,L_=L_:0.0 if g=="夜" and len(s["uj"])>=L_ and sum(p for _,p in s["uj"][-L_:])<0 else 1.0)
print("M1 全体: その月の損益が −X 万円を割ったら月末まで休む")
for X_ in (10,15,20,30): test("X=%d"%X_,lambda s,k,g,X_=X_:(0.0 if s["real_mon"][k[:7]]<-X_*1e4 else 1.0) if g=="全体" else 1.0)
print("D1 全体: 落ち込みが X 万円を超えたら、半分に戻るまで全体を半分")
def d1(X_):
    def r(s,k,g):
        if g!="全体": return 1.0
        dd=s["paper_pk"]-s["paper_cum"]
        if dd>X_*1e4: s["half"]=True
        elif dd<X_*0.5e4: s["half"]=False
        return 0.5 if s["half"] else 1.0
    return r
for X_ in (15,20,30,40): test("X=%d"%X_,d1(X_))
print("効率(15 年)の上位 5: "+" / ".join("%s %+.0f%%"%(l,e) for e,l in sorted(res,reverse=True)[:5]))

print("== D1 を細かく: 落ち込みが X 万円を超えたら掛け目 f にし、落ち込みが X × r に戻ったら元に戻す")
def d2(X_,f,r):
    def rule(s,k,g):
        if g!="全体": return 1.0
        dd=s["paper_pk"]-s["paper_cum"]
        if dd>X_*1e4: s["half"]=True
        elif dd<=X_*r*1e4: s["half"]=False
        return f if s["half"] else 1.0
    return rule
for f in (0.5,0.25,0.0):
    for r in (0.0,0.5,0.75):
        print(" 掛け目 %.2f、戻す線 X × %.2f%s"%(f,r,"(最高値の更新まで)" if r==0 else ""))
        for X_ in (10,15,20,25,30,35):
            test("   X=%d"%X_,d2(X_,f,r))
# 半分にしていた日数の割合
def frac(X_,f,r):
    rule=d2(X_,f,r); st=dict(nk=[],uj=[],mon=None,real_mon=collections.defaultdict(float),paper_cum=0.0,paper_pk=0.0,half=False); n=0
    for k in ks:
        n+=rule(st,k,"全体")<1.0; p=sum(x[2] for x in D[k].values()); st["paper_cum"]+=p; st["paper_pk"]=max(st["paper_pk"],st["paper_cum"])
    return 100*n/len(ks)
print("減らしていた日の割合: "+" / ".join("X=%d %.0f%%"%(X_,frac(X_,0.5,0.5)) for X_ in (15,20,25,30)))

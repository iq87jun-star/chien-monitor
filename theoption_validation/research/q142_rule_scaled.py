"""Q142: 落ち込みで半分にする決まり(X = 20 万円、戻す線 10 万円。追補266)を入れた上で、15 年の最大の落ち込みが 50 万円になるまで全体の倍率を上げた場合。
 q141_stop_rules.py の前半を再利用。使い方: q125_legs_15y.py と同じ引数
"""
import sys,os,io,contextlib
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q141_stop_rules.py"),encoding="utf-8").read(); __file__=os.path.join(here,"q141_stop_rules.py")
with contextlib.redirect_stdout(io.StringIO()): exec(src[:src.index('print("N1 仲値')])
def d1(X_):
    def r(s,k,g):
        if g!="全体": return 1.0
        dd=s["paper_pk"]-s["paper_cum"]
        if dd>X_*1e4: s["half"]=True
        elif dd<X_*0.5e4: s["half"]=False
        return 0.5 if s["half"] else 1.0
    return r
def eps(S_,sc,lo_="0"):
    out=[]; cum=pk=0.0; cur=0.0
    for k,x in S_:
        if k<lo_: continue
        cum+=x*sc
        if cum>=pk:
            if cur: out.append(cur)
            cur=0.0; pk=cum
        else: cur=max(cur,pk-cum)
    if cur: out.append(cur)
    return out
for lab,S_ in (("今の形(v1.48、決まりなし)",base),("決まりあり(X = 20 万円)",run(d1(20)))):
    t=summ(S_); 
    for nm,sc in (("そのまま",1.0),("落ち込み 50 万円まで上げる",50e4/t[1])):
        if lab.startswith("今") and nm!="そのまま": continue
        print("== %s・%s(全体 × %.2f、STAKE_SCALE %.2f)"%(lab,nm,sc,1.64*sc))
        for n,a,b in PERS+(("直近 5 年","2021-09","9"),("直近 1 年","2025-09","9")):
            x=summ(S_,a,b); print("   %s: 月 %.1f 万 落ち込み %.1f 万 最悪月 %.1f 万 マイナスの月 %d"%(n,x[0]*sc/1e4,x[1]*sc/1e4,x[2]*sc/1e4,x[3]))
        e=eps(S_,sc); print("   落ち込みの回数: 30 万円超 %d / 40 万円超 %d / 50 万円超 %d | 半分にする線 %.1f 万円、戻す線 %.1f 万円"%(sum(v>30e4 for v in e),sum(v>40e4 for v in e),sum(v>50e4+1 for v in e),20*sc,10*sc))
        if sc!=1.0: print("   賭け金(等倍のとき): 仲値 %d、USDJPY の夜 %d、AUDJPY 02:00 %d、EURAUD %d、月末の直前 %d・USDCHF %d、月末の直後 %d"%tuple(round(v*sc,-2) for v in (14400,20500,14800,24600,16400,24600,32800)))

print("==== 2 位を基準にする(v1.48 を決めたときと同じ物差し)")
for lab,S_ in (("今の形(v1.48、決まりなし)",base),("決まりあり(X = 20 万円)",run(d1(20)))):
    e=sorted(eps(S_,1.0),reverse=True); print("%s の落ち込みの上位 5(万円): %s"%(lab," / ".join("%.1f"%(v/1e4) for v in e[:5])))
    sc=50e4/e[1]; print("  2 位を 50 万円に: 全体 × %.2f(STAKE_SCALE %.2f)"%(sc,1.64*sc))
    for n,a,b in PERS+(("直近 5 年","2021-09","9"),("直近 1 年","2025-09","9")):
        x=summ(S_,a,b); print("   %s: 月 %.1f 万 落ち込み %.1f 万 最悪月 %.1f 万 マイナスの月 %d"%(n,x[0]*sc/1e4,x[1]*sc/1e4,x[2]*sc/1e4,x[3]))
    ee=[v*sc for v in e]; print("   落ち込みの回数: 30 万円超 %d / 40 万円超 %d / 50 万円超 %d | 半分にする線 %.1f 万円、戻す線 %.1f 万円"%(sum(v>30e4 for v in ee),sum(v>40e4 for v in ee),sum(v>50e4+1 for v in ee),20*sc,10*sc))
    print("   賭け金(等倍のとき): 仲値 %d、USDJPY の夜 %d、AUDJPY 02:00 %d、EURAUD %d、月末の直前 %d・USDCHF %d、月末の直後 %d"%tuple(round(v*sc,-2) for v in (14400,20500,14800,24600,16400,24600,32800)))

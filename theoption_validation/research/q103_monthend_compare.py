"""月末の値決め直後の戻り(Q091〜Q098)を実口座に入れた場合の比較。今の形(v1.34 以降、×2.02)の 10 年の日次損益に足す。
使い方: python3 -I q103_monthend_compare.py <q094 の 5 引数> -- <q076_fine_reweight.py の 7 引数>
"""
import sys,os,collections,statistics,math
i=sys.argv.index("--"); A1=sys.argv[:i]; A2=sys.argv[i+1:]; here=os.path.dirname(os.path.abspath(__file__))
sys.argv=A1; g={}; exec(open(os.path.join(here,"q094_fix_pairs.py"),encoding="utf-8").read().split('print("== Q094')[0],g)
ME,USD,at,fixt,won,dt,close=[g[k] for k in ("ME","USD","at","fixt","won","dt","close")]
sys.argv=[A1[0]]+A2; q={}; src=open(os.path.join(here,"q076_fine_reweight.py"),encoding="utf-8").read(); exec(src[:src.index("days=sorted(")],q); C=q["C"]
# EURAUD 08:00(v1.34)を q082 と同じ作りで足す
import io,contextlib
EA_ARGS=os.environ["EA_ARGS"].split(); sys.argv=["x"]+EA_ARGS; e={}; s82=open(os.path.join(here,"q082_filters.py"),encoding="utf-8").read()
with contextlib.redirect_stdout(io.StringIO()): exec(s82[:s82.index("# (B)(b1) を v1.33")],e)
C["EURAUD"]=collections.defaultdict(float)
for dd,w,a,_ in e["rows"]:
    if a is True and dd<="2026-08-28": C["EURAUD"][dd]+=10000*(0.95 if w else -1)
hm=[]; N=collections.Counter()
for k in ("1H 条件なし","1H 中央値超","1H 2.5%超","23H 条件なし","23H 2.5%超","1H 2.5%超(USDCHF 抜き)"): C[k]=collections.defaultdict(float)
for d,x in ME:
    if x<=0 or str(d)>"2026-08-31": continue
    med=None if len(hm)<10 else x>statistics.median(hm); hm.append(x); fx=fixt(d); ds=str(d)
    for p in USD:
        b,c,cl=at(p,fx,0),at(p,fx+dt.timedelta(hours=1)),close(p,d)
        if b and c:
            v=10000*(0.9 if won(p,b,c) else -1); C["1H 条件なし"][ds]+=v
            if med: C["1H 中央値超"][ds]+=v
            if x>0.025:
                C["1H 2.5%超"][ds]+=v
                if p!="USDCHF": C["1H 2.5%超(USDCHF 抜き)"][ds]+=v
        if b and cl:
            v=10000*(0.95 if won(p,b,cl) else -1); C["23H 条件なし"][ds]+=v
            if x>0.025: C["23H 2.5%超"][ds]+=v
G=list(C); days=sorted(set(d_ for k in G for d_ in C[k] if "2016-12"<=d_<"2026-09")); V={k:[C[k].get(d_,0.0) for d_ in days] for k in G}; h="2021-12"
def stat(wt,lo="0",hi="9"):
    cum=pk=dd=0.0; mon=collections.defaultdict(float)
    for n,d_ in enumerate(days):
        if not lo<=d_<hi: continue
        x=2.02*sum(w*V[k][n] for k,w in wt.items() if w); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); mon[d_[:7]]+=x
    return cum/len(mon),dd,min(mon.values()),sum(v<0 for v in mon.values()),mon
BASE={"月曜":0.75,"EURGBP":1,"AUDJPY02":1,"仲値":1.25,"UJ00":1,"UJ02":1,"UJ05":1,"月末3":1,"USDCHF":1,"EURAUD":1}
b=stat(BASE); print("今の形: 月 %d / 落ち込み %d / 最悪月 %d / マイナスの月 %d"%b[:4]); l3=stat(BASE,"2023-09","9"); print("  直近 3 年: 月 %d"%l3[0])
print("案 | 賭け金 | 回数 | 単独: 月平均・落ち込み | 足した全体: 月・落ち込み・最悪月・マイナスの月 | 月の増分(前半/後半/直近 3 年) | 1 回の最悪")
for k in ("1H 条件なし","1H 中央値超","1H 2.5%超","1H 2.5%超(USDCHF 抜き)","23H 条件なし","23H 2.5%超"):
    for w in (0.5,1.0,2.0):
        if w!=1.0 and k not in ("1H 2.5%超","1H 条件なし"): continue
        s=stat({k:w}); wt=dict(BASE); wt[k]=w; t=stat(wt); a=stat(wt,"0",h)[0]-stat(BASE,"0",h)[0]; c=stat(wt,h,"9")[0]-stat(BASE,h,"9")[0]; r3=stat(wt,"2023-09","9")[0]-l3[0]
        n=sum(1 for v in V[k] if v); nl=4 if "抜き" not in k else 3
        print("%s | %d | %d | %d・%d | %d・%d・%d・%d | %+d(%+d/%+d/%+d)| %d"%(k,20200*w,n,s[0],s[1],t[0],t[1],t[2],t[3],t[0]-b[0],a,c,r3,-20200*w*nl))
# 同じ夜の月末脚(直前)との関係
pre=V["月末3"]; po=V["1H 2.5%超"]; both=[(x,y) for x,y in zip(pre,po) if y]
print("直前の脚と同じ夜(2.5%%超の月 %d 回): 直前が勝ち越し & 直後も勝ち越し %d / 直前勝ち・直後負け %d / 直前負け・直後勝ち %d / 両方負け %d"%(len(both),sum(x>0 and y>0 for x,y in both),sum(x>0 and y<=0 for x,y in both),sum(x<=0 and y>0 for x,y in both),sum(x<=0 and y<=0 for x,y in both)))

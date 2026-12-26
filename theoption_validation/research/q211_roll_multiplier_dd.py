"""Q211: ロールの組の賭け金を 7 本の何倍にするかで、落ち込みがどう変わるか(診断)。7 本の 1 脚を固定して比べる。
使い方: python3 -I q211_roll_multiplier_dd.py <q209 と同じ 6 つの引数> [7 本の 1 脚の円=7000]
"""
import sys,io,os,runpy,random,datetime as dt,contextlib
here=os.path.dirname(os.path.abspath(__file__)); ST=float(sys.argv[8]) if len(sys.argv)>8 else 7000.0; sys.argv=sys.argv[:8]
with contextlib.redirect_stdout(io.StringIO()): G=runpy.run_path(os.path.join(here,"q209_portfolio_all_rolls.py"))
SEVEN,R=G["SEVEN"],G["R"]
def series(m,rolls=None):
    day={}
    for _,_,_,du,g in SEVEN.values():
        b=0.819 if du==240 else 0.786
        for d,w in g.items(): day[d]=day.get(d,0)+(b if w else -1)
    for p,g in R.items():
        if rolls and p not in rolls: continue
        for d,w in g.items(): day[d]=day.get(d,0)+m*(0.785 if w else -1)
    return day
def stat(day,lo,hi):
    ds=sorted(d for d in day if lo<=d<hi); cum=pk=dd=0.0; worst=0.0; c=[]
    for d in ds: x=day[d]; cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); worst=min(worst,x); c.append((d,cum))
    w12=0.0; j=0
    for i,(d,v) in enumerate(c):
        while c[j][0]<d-dt.timedelta(days=365): j+=1
        w12=min(w12,v-(c[j-1][1] if j else 0.0))
    return cum/((hi-lo).days/365.25),dd,worst,w12
def boot(day,q=0.95,n=500,seed=1,lo=None):
    wk={}
    for d,x in day.items():
        if lo is None or d>=lo: wk.setdefault(d.isocalendar()[:2],[]).append((d,x))
    bl=[[x for _,x in sorted(v)] for v in wk.values()]; rnd=random.Random(seed); out=[]
    for _ in range(n):
        cum=pk=dd=0.0
        for _ in range(15*52):
            for x in rnd.choice(bl): cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum)
        out.append(dd)
    return sorted(out)[int(q*n)]
A=dt.date(2012,1,1); Z=dt.date(2027,1,1); G2=dt.date(2022,7,1); man=lambda u:u*ST/1e4
print("7 本の 1 脚 = %.0f 円に固定。ロールは全部 7 本(金利差がある時だけ)。単位 万円"%ST)
print("倍率 | ロール 1 脚 | 年の利益 通し / 2022-07〜 | 過去の最大の落ち込み 通し / 2022-07〜 | 入れ替えの 95% 点(通しの週 / 2022-07〜の週)| 最悪の 12 か月 | 最悪の夜(実績)| ロールの朝が全部負け(今出る 5 本)")
for m in (0,1,1.25,1.5,2,3):
    day=series(m); f=stat(day,A,Z); g=stat(day,G2,Z)
    print(" x%-4s | %5.0f 円 | %4.0f / %4.0f | %4.1f / %4.1f | %4.1f / %4.1f | %5.1f | %5.1f | %5.1f"%(m,m*ST,man(f[0]),man(g[0]),man(f[1]),man(g[1]),man(boot(day)),man(boot(day,lo=G2)),man(f[3]),man(f[2]),man(-5*m)))
ro={}
for p in ("USDJPY","GBPJPY","AUDJPY","USDCHF","GBPCHF"):
    for d,w in R[p].items(): ro[d]=ro.get(d,0)+(0.785 if w else -1)
print("ロールだけ(今出る 5 本・倍率 1): 落ち込み 通し %.1f / 2022-07〜 %.1f 万円、2022-07〜の入れ替え 95%% 点 %.1f 万円"%(man(stat(ro,A,Z)[1]),man(stat(ro,G2,Z)[1]),man(boot(ro,lo=G2))))
# 落ち込み 30 万円(通しの入れ替え 95% 点)にそろえた時の 7 本の 1 脚と年の利益
print("入れ替えの 95% 点を 30 万円にそろえた場合:")
for m in (0,1,1.5,2,3):
    day=series(m); b=boot(day); s=300000/b; f=stat(day,A,Z); g=stat(day,G2,Z); print("  x%s: 7 本の 1 脚 %.0f 円・ロール %.0f 円 / 年の利益 通し %.0f・2022-07〜 %.0f 万円 / ロール 5 本が全部負けの朝 −%.1f 万円"%(m,s,m*s,f[0]*s/1e4,g[0]*s/1e4,5*m*s/1e4))

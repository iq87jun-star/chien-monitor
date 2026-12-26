"""Q210: Q209 の 14 本の賭け金を、勝率と本数で重みづけする(縮めたケリー / 下限のケリー)。あと知恵の重みと、毎年それまでの成績だけで決める重みを比べる(診断)。
使い方: python3 -I q210_weighted_portfolio.py <q209 と同じ 6 つの引数>
"""
import sys,io,os,runpy,math,random,datetime as dt,contextlib
here=os.path.dirname(os.path.abspath(__file__)); buf=io.StringIO()
with contextlib.redirect_stdout(buf): G=runpy.run_path(os.path.join(here,"q209_portfolio_all_rolls.py"))
SEVEN,R=G["SEVEN"],G["R"]; BE=1/1.785
LEGS={k:(g,(0.819 if du==240 else 0.786)) for k,(_,_,_,du,g) in SEVEN.items()}; LEGS.update({"R_"+p:(g,0.785) for p,g in R.items()})
A=dt.date(2012,1,1); Z=dt.date(2027,1,1)
def kelly(p,b): return max(0.0,(p*(1+b)-1)/b)
def wB(w,n,b): return kelly((w+100/(1+b))/(n+100),b) if n else 0.0          # 分岐 = 1/(1+b) に縮める
def wC(w,n,b):
    if not n: return 0.0
    z=1.2816; ph=w/n; lo=(ph+z*z/(2*n)-z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n)))/(1+z*z/n); return kelly(lo,b)
def weights(fn,before=None,minn=0):
    out={}
    for k,(g,b) in LEGS.items():
        v=[x for d,x in g.items() if before is None or d<before]; out[k]=fn(sum(v),len(v),b) if len(v)>=minn else 0.0
    return out
def series(wof):   # wof(年) → 重み
    day={}
    for k,(g,b) in LEGS.items():
        for d,w in g.items():
            x=wof(d.year).get(k,0.0)
            if x: day[d]=day.get(d,0)+x*(b if w else -1)
    return day
def stat(day,lo,hi):
    ds=sorted(d for d in day if lo<=d<hi); cum=pk=dd=0.0; worst=0.0; yr={}
    for d in ds: x=day[d]; cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); worst=min(worst,x); yr[d.year]=yr.get(d.year,0)+x
    return cum/((hi-lo).days/365.25),dd,worst,yr
def boot95(day,n=500,seed=1):
    wk={}
    for d,x in day.items(): wk.setdefault(d.isocalendar()[:2],[]).append((d,x))
    blocks=[[x for _,x in sorted(v)] for v in wk.values()]; nb=int(15*52); rnd=random.Random(seed); dds=[]
    for _ in range(n):
        cum=pk=dd=0.0
        for _ in range(nb):
            for x in rnd.choice(blocks): cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum)
        dds.append(dd)
    return sorted(dds)[int(0.95*n)]
def norm(w): s=sum(w.values()); return {k:v*len([1 for x in w.values() if x>0])/s for k,v in w.items()} if s else w   # 出る脚の平均を 1 に
eq={k:1.0 for k in LEGS}
SCH=[("A 同じ賭け金",lambda y:eq)]
for nm,fn in (("B 縮めたケリー",wB),("C 下限のケリー",wC)):
    wi=norm(weights(fn)); SCH.append((nm+"(あと知恵)",lambda y,wi=wi:wi))
    wy={y:norm(weights(fn,dt.date(y,1,1),30)) for y in range(2012,2027)}; SCH.append((nm+"(毎年それまでの成績で)",lambda y,wy=wy:wy[y]))
    if nm.startswith("B"): WI,WY=wi,wy
print("脚ごとの成績と重み(出る脚の平均 = 1)")
for k,(g,b) in LEGS.items():
    n=len(g); w=sum(g.values()); print("  %-9s 勝率 %.1f%%(n%d)分岐 %.1f%% | B あと知恵 %.2f / C あと知恵 %.2f | B の 2027 年の重み(全部の成績)%.2f"%(k,100*w/n,n,100/(1+b),norm(weights(wB))[k],norm(weights(wC))[k],norm(weights(wB,dt.date(2027,1,1),30))[k]))
PER=(("通し",A,Z),("2020〜",dt.date(2020,1,1),Z),("2023〜",dt.date(2023,1,1),Z))
for nm,wof in SCH:
    day=series(wof); f=stat(day,A,Z); b95=boot95(day)
    for lab,ddu in (("過去の落ち込み 30 万円",f[1]),("入れ替えの 95% 点 30 万円",b95)):
        st=300000/ddu; row=[]
        for pn,lo,hi in PER: r=stat(day,lo,hi); row.append("%s %.0f"%(pn,r[0]*st/1e4))
        ys=f[3]; print(" [%s | %s] 平均の 1 脚 %.0f 円 / 年の利益(万円) %s / 最悪の年 %.0f(%d)/ 最悪の夜 %.1f / 利益÷落ち込み %.2f"%(nm,lab,st," ・ ".join(row),min(ys.values())*st/1e4,min(ys,key=ys.get),f[2]*st/1e4,f[0]/ddu))
print("毎年の重み(B・それまでの成績で): ")
for y in (2016,2019,2022,2023,2024,2025,2026): print("  %d:"%y," ".join("%s %.2f"%(k.replace("R_","r"),v) for k,v in WY[y].items() if v>0))

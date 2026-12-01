"""Q047: 月末の値決め前 1H の USDCHF(Q046 から)。株高の月は LOW、株安の月は HIGH(S&P の月間騰落と逆向きにドルを売買)。建ての遅れ・年別・現行への足し込み。
使い方: python3 -I q047_usdchf_monthend.py <FXCM の置き場>
"""
import sys,os,csv,gzip,glob,json,datetime as dt,collections,math
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
F=sys.argv[1]; D=os.path.join(HERE,"data"); OFF=(0,1,2,5)
M=json.load(open(f"{D}/trades_newlegs_10y.json"))["M"]; days={r[1]:r[3] for r in M}
def bst(d):
    def ls(y,m):
        x=dt.date(y,m,31)
        while x.weekday()!=6: x-=dt.timedelta(days=1)
        return x
    return ls(d.year,3)<=d<ls(d.year,10)
T={}
for ds in days:
    d=dt.date.fromisoformat(ds); e=dt.datetime(d.year,d.month,d.day,15-(1 if bst(d) else 0)); T[ds]=([(e+dt.timedelta(minutes=o)).strftime("%m/%d/%Y %H:%M") for o in OFF],(e+dt.timedelta(hours=1)).strftime("%m/%d/%Y %H:%M"))
want={x for v in T.values() for x in v[0]}|{v[1] for v in T.values()}; PX={}
for p in ("USDCHF","GBPUSD"):
    for f in glob.glob(f"{F}/{p}_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(f,"rt")):
                if r[0][:16] in want: PX[(p,r[0][:16])]=(float(r[1])+float(r[5]))/2
        except Exception: pass
res=[]
for ds,s in sorted(days.items()):
    es=[PX.get(("USDCHF",t)) for t in T[ds][0]]; j=PX.get(("USDCHF",T[ds][1]))
    if j is None or None in es: continue
    res.append((ds,s>0,[(j<a) if s>0 else (j>a) for a in es]))
def show(lab,sub):
    n=len(sub); print(lab.ljust(14),n,*[("%.1f"%(100*sum(r[2][k] for r in sub)/n)).rjust(6) for k in range(len(OFF))])
print("USDCHF(株高の月 LOW / 株安の月 HIGH)。損益分岐 52.63 / 合格線 55.63。建て +0 / +1 / +2 / +5 分")
show("全体",res); show("前半",[r for r in res if r[0]<"2021-12"]); show("後半",[r for r in res if r[0]>="2021-12"]); show("株高の月",[r for r in res if r[1]]); show("株安の月",[r for r in res if not r[1]])
w=[r[2][1] for r in res]; q=1/1.9; print("+1 分建て z(対 損益分岐) %.2f"%((sum(w)/len(w)-q)/math.sqrt(q*(1-q)/len(w))))
by=collections.defaultdict(list)
for r in res: by[r[0][:4]].append(r[2][1])
print("年別(+1 分)",{y:"%d/%d"%(sum(v),len(v)) for y,v in sorted(by.items())})
rows,me=pf.load(); cur=pf.series(rows,me,sizing=True); a=pf.compare("現行",cur); B=a["最大DD"]
for st,both in ((10000,True),(10000,False),(20000,True)):
    ex={r[0]:(st*0.9 if r[2][1] else -st) for r in res if both or r[1]}
    pf.compare("現行 + USDCHF %d(%s)"%(st,"両方の月" if both else "株高の月だけ"),pf.series(rows,me,sizing=True,extra=ex),B)
print("\n組み合わせ(月末脚 3 本の倍率 × USDCHF の基準額)")
for k,st in ((1.0,0),(1.5,0),(1.0,10000),(1.5,15000),(1.0,15000),(2.0,20000)):
    ex={r[0]:(st*0.9 if r[2][1] else -st) for r in res}
    d=pf.series(rows,me,sizing=True,me_stake=10000*k,extra=ex); a=pf.stats(d)
    worst_day=min(sum((10000*k*0.9 if w else -10000*k) for p,dd,w,m in me if dd==day)+ex.get(day,0) for day in {r[1] for r in me}|set(ex))
    print("月末脚 ×%.1f + USDCHF %5d: 月 %d DD %d 最悪月 %d | DD を揃えた月平均 %d | 月末の日の最大損失 %d"%(k,st,a["月平均"],a["最大DD"],a["最悪月"],a["月平均"]*B/a["最大DD"],worst_day))

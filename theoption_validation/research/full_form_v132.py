import sys,os,csv,gzip,json,math,datetime as dt,collections,glob
HERE=sys.argv[4]; sys.path.insert(0,HERE); import portfolio as pf
def rd(f): return {dt.datetime.strptime(r["timestamp"][:19],"%Y-%m-%d %H:%M:%S"):float(r["open"]) for r in csv.DictReader(gzip.open(f,"rt")) if float(r["volume"])>0}
B=rd(sys.argv[1]); A=rd(sys.argv[2]); M={k:(B[k]+A[k])/2 for k in B if k in A}; Fq=json.load(open(sys.argv[3])); FX=sys.argv[5]
def fx(b,t): return Fq[b].get(t.strftime("%m/%d/%Y %H:%M"))
def driver(t0,t1):
    v=[[fx(b,t) for b in ("USDJPY","EURJPY","GBPJPY","AUDUSD")] for t in (t0,t1)]
    if None in v[0] or None in v[1]: return None
    u,e,g,a=[math.log(y/x) for x,y in zip(v[0],v[1])]
    return -(e+g+a+u)/3 > ((e-u)+(g-u)+a)/3
UJ=collections.defaultdict(float); d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        x=dt.datetime(d.year,d.month,d.day,21); j=M.get(x)
        if j:
            for k in (1,4,6):
                e=x-dt.timedelta(hours=k); p=M.get(e); q=M.get(e-dt.timedelta(hours=4))
                if p and q and p<q and j!=p:
                    dr=driver(e-dt.timedelta(hours=4),e); m=1.0 if dr is None else (1.25 if dr else 0.75)
                    UJ[str((e+dt.timedelta(hours=9)).date())]+=10000*m*(0.95 if j>p else -1)
    d+=dt.timedelta(days=1)
# USDCHF 月末(q047 の計算を再利用)
s47=open(os.path.join(HERE,"q047_usdchf_monthend.py"),encoding="utf-8").read(); _argv=sys.argv; sys.argv=[sys.argv[0],FX]
g={"__file__":os.path.join(HERE,"q047_usdchf_monthend.py")}; exec(s47[:s47.index("def show")],g); sys.argv=_argv; CHF={r[0]:r[2][1] for r in g["res"]}
# S&P 前日の騰落
y=json.load(open(sys.argv[6]))["chart"]["result"][0]; cl=[(str(dt.datetime.fromtimestamp(t,dt.timezone.utc).date()),c) for t,c in zip(y["timestamp"],y["indicators"]["quote"][0]["close"]) if c]
def spx_up(day):
    prev=[i for i,(dd,c) in enumerate(cl) if dd<day]
    if len(prev)<2: return None
    i=prev[-1]; return cl[i][1]>cl[i-1][1]
rows,me=pf.load()
def build(tier3=False,early=False,chf=0):
    day=collections.defaultdict(float)
    for i,dd,w,st,po,c in rows:
        k=1.0
        if c is not None:
            if i.endswith("_N6"): k=1.25 if c else 0.75
            if i.endswith("_NK"):
                k=1.4 if c else 0.4
                if tier3:
                    s=spx_up(dd)
                    if s is not None: k={2:1.5,1:1.0,0:0.0}[int(bool(c))+int(bool(s))]
        elif tier3 and i.endswith("_NK"):
            pass
        s_=st*k; day[dd]+=s_*(po-1) if w else -s_
        if early and i.endswith("_NK"): day[dd]+=s_*po*0.025   # 4 秒早い開始: 勝率 +2.5pt 分の期待値(見積もり。追補141)
    for p,dd,w,m in me: day[dd]+=10000*0.9 if w else -10000
    for dd,v in UJ.items(): day[dd]+=v
    for dd,w in CHF.items(): day[dd]+=chf*0.9 if w else -chf
    return day
base=build(); b=pf.stats(base,1.67,"2016-12","2026-09"); DD0=b["最大DD"]
print("形 | ×1.67 のまま: 月平均 / 最大DD / 最悪月 / マイナス月 | 最大DD を現行(%d)に揃える: 倍率・月平均(前半/後半) | 月 30 万円にする倍率と最大DD"%DD0)
for name,kw in (("現行 v1.31(計算どおり)",{}),("+ 仲値 3 段階",{"tier3":True}),("+ 仲値 3 段階 + 4 秒早い開始",{"tier3":True,"early":True}),("+ 上の 2 つ + 月末 USDCHF",{"tier3":True,"early":True,"chf":15000})):
    dy=build(**kw); a=pf.stats(dy,1.67,"2016-12","2026-09"); one=pf.stats(dy,1,"2016-12","2026-09"); sc=DD0/one["最大DD"]; c=pf.stats(dy,sc,"2016-12","2026-09"); h1=pf.stats(dy,sc,"2016-12","2021-12"); h2=pf.stats(dy,sc,"2021-12","2026-09")
    s30=300000/one["月平均"]; e=pf.stats(dy,s30,"2016-12","2026-09")
    print("%s | %d / %d / %d / %d | ×%.2f %d(%d/%d) 最悪月 %d | ×%.2f DD %d 最悪月 %d"%(name,a["月平均"],a["最大DD"],a["最悪月"],a["マイナス月"],sc,c["月平均"],h1["月平均"],h2["月平均"],c["最悪月"],s30,e["最大DD"],e["最悪月"]))
dy=build(tier3=True,early=True,chf=15000); mon=collections.defaultdict(float)
for dd,v in dy.items(): mon[dd[:7]]+=v
for sc in (1.67,):
    v=[mon[m]*sc for m in sorted(mon) if "2023-09"<=m<="2026-08"]; print("直近 3 年 ×%.2f: 月平均 %d マイナス月 %d 最悪 %d"%(sc,sum(v)/len(v),sum(x<0 for x in v),min(v)))
def ddinfo(day,sc=1.67):
    cum=pk=0; best=(0,None,None); pkd=None; out=[]
    for dd in sorted(day):
        if not "2016-12"<=dd<"2026-09": continue
        cum+=day[dd]*sc
        if cum>pk: pk=cum; pkd=dd
        out.append((pk-cum,pkd,dd))
    top=[]; 
    for x in sorted(out,reverse=True):
        if all(x[1]!=t[1] for t in top): top.append(x)
        if len(top)==3: break
    return top
for name,kw in (("現行",{}),("3 段階",{"tier3":True}),("全部",{"tier3":True,"early":True,"chf":15000})):
    print(name,[(round(a),b,c) for a,b,c in ddinfo(build(**kw))])

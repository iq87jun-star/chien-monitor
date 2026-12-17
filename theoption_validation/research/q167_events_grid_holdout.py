"""Q167: 経済指標・中央銀行の会合の前後の形を、見つける期間と答え合わせの期間に分ける。中値、同値は負け、幅の広い回は除く。
使い方: python3 -I q167_events_grid_holdout.py <FXCM(2016〜)> <FXCM(2012〜2016)> <キャッシュ json> <empsit.txt> <cpi.txt> <cb_meetings.csv>
"""
import sys,os,csv,gzip,glob,json,math,re,datetime as dt,collections,statistics
F1,F0,CACHE,EMP,CPI,CB=sys.argv[1:7]; P7=("USDJPY","EURJPY","GBPJPY","EURUSD","GBPUSD","AUDUSD","USDCHF")
def us_dst(d):
    def ns(y,m,n): a=dt.date(y,m,1); return a+dt.timedelta(days=(6-a.weekday())%7+7*(n-1))
    return ns(d.year,3,2)<=d<ns(d.year,11,1)
def bls(fn,tag):
    out=set()
    for m in re.finditer(tag+r"_(\d\d)(\d\d)(\d{4})",open(fn,encoding="utf-8",errors="ignore").read()):
        d=dt.date(int(m.group(3)),int(m.group(1)),int(m.group(2)))
        if dt.date(2012,1,1)<=d<=dt.date(2026,12,4): out.add(d)
    return [dt.datetime(d.year,d.month,d.day,12 if us_dst(d) else 13,30) for d in sorted(out)]
EV={"雇用統計":(bls(EMP,"empsit"),P7,dt.date(2020,1,1)),"CPI":(bls(CPI,"cpi"),P7,dt.date(2020,1,1))}
CBP={"FOMC":P7,"BOJ":("USDJPY","EURJPY","GBPJPY"),"ECB":("EURUSD","EURJPY"),"BOE":("GBPUSD","GBPJPY"),"RBA":("AUDUSD",)}
cb=collections.defaultdict(list)
for r in csv.DictReader(open(CB)):
    try: cb[r["bank"]].append(dt.datetime.strptime(r["utc"],"%Y-%m-%d %H:%M"))
    except Exception: pass
for k,v in cb.items():
    if k in CBP: EV[k]=(sorted(t for t in v if t.date()<=dt.date(2026,12,4)),CBP[k],dt.date(2022,1,1))
print({k:(len(v[0]),str(v[0][0].date()),str(v[0][-1].date())) for k,v in EV.items()})
need=collections.defaultdict(set)   # pair -> {YYYYMMDDHH}
for name,(ts,pairs,_) in EV.items():
    for t in ts:
        for p in pairs:
            for off in range(-2,4): need[p].add((t+dt.timedelta(hours=off)).strftime("%Y%m%d%H"))
            need[p].add(t.strftime("%Y%m%d")+"20"); need[p].add(t.strftime("%Y%m%d")+"21")
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={p:{} for p in P7}
    for p in P7:
        for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if not r or not r[0][:2].isdigit(): continue
                    k=r[0][6:10]+r[0][0:2]+r[0][3:5]+r[0][11:13]
                    if k in need[p]: X[p][k+r[0][14:16]]=(float(r[1]),float(r[5]))
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
def at(p,t,n=2):
    for i in range(n+1):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
def z(w): n=len(w); return (sum(w)/n-0.5)/math.sqrt(0.25/n) if n else 0
def pc(w): return 100*sum(w)/len(w) if w else float("nan")
MED={p:statistics.median([v[1]-v[0] for v in X[p].values()]) for p in P7}
res={}
for name,(ts,pairs,D1) in EV.items():
    for t in ts:
        for p in pairs:
            dg=3 if "JPY" in p else 5; lim=3*MED[p]; mid=lambda q:(q[0]+q[1])/2
            ref=at(p,t-dt.timedelta(minutes=2),1)
            for e in (5,15,30):
                a=at(p,t+dt.timedelta(minutes=e))
                if not ref or not a or a[1]-a[0]>lim or round(mid(a),dg)==round(mid(ref),dg): continue
                up0=mid(a)>mid(ref); ex21=dt.datetime(t.year,t.month,t.day,21)
                for form,te in (("15M",t+dt.timedelta(minutes=e+15)),("1H",t+dt.timedelta(minutes=e+60)),("23H",ex21-dt.timedelta(minutes=2))):
                    if te<=t+dt.timedelta(minutes=e+10): continue
                    b=at(p,te)
                    if not b or (form!="23H" and b[1]-b[0]>lim): continue
                    cont=(round(mid(b),dg)>round(mid(a),dg)) if up0 else (round(mid(b),dg)<round(mid(a),dg)); rev=(round(mid(b),dg)<round(mid(a),dg)) if up0 else (round(mid(b),dg)>round(mid(a),dg))
                    res.setdefault((name,p,"発表の %d 分後"%e,form,"続き"),[]).append((t.date(),cont,D1)); res.setdefault((name,p,"発表の %d 分後"%e,form,"戻り"),[]).append((t.date(),rev,D1))
            a=at(p,t-dt.timedelta(minutes=65)); b=at(p,t-dt.timedelta(minutes=5))
            if a and b and a[1]-a[0]<=lim and b[1]-b[0]<=lim:
                res.setdefault((name,p,"発表の 65 分前","1H","HIGH"),[]).append((t.date(),round(mid(b),dg)>round(mid(a),dg),D1)); res.setdefault((name,p,"発表の 65 分前","1H","LOW"),[]).append((t.date(),round(mid(b),dg)<round(mid(a),dg),D1))
cand=[]; nc=0; nf=0; top=[]
for k,g in res.items():
    D1=g[0][2]; w1=[x for d,x,_ in g if d<D1]; w2=[x for d,x,_ in g if d>=D1]
    if len(w1)<40 or len(w2)<30: continue
    nc+=1; top.append((pc(w1+w2),len(w1+w2),k))
    if pc(w1)>=62 and z(w1)>=2.3: nf+=1; cand.append((pc(w2)>=58 and z(w2)>=2.0,k,pc(w1),len(w1),z(w1),pc(w2),len(w2),z(w2)))
print("セルの数(両方向)",nc,"見つける期間を通った数",nf)
for ok,k,p1,n1,z1,p2,n2,z2 in sorted(cand,key=lambda c:(not c[0],-c[5])): print("候補" if ok else "落ち"," ".join(k),"| 見つける %.1f%%(n%d,z%.1f) | 答え合わせ %.1f%%(n%d,z%.1f)"%(p1,n1,z1,p2,n2,z2))
print("全期間の上位(参考、合否には使わない):")
for v,n,k in sorted(top,reverse=True)[:8]: print("  %.1f%%(n%d)"%(v,n)," ".join(k))

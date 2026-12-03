"""Q081: 05:00 JST 建て・06:00 判定の 23H。建ての前 4 時間に下げた → HIGH / 上げた → LOW を、円以外のドル通貨(EURUSD・GBPUSD・AUDUSD・USDCHF・USDCAD)で。火〜金。
FXCM 1 分足の中値(建て 20:00 UTC、基準 16:00 UTC、判定 20:55〜20:59 の最後の値)。隣の 04:00 建て(19:00 / 15:00)も並べる。USDJPY は照合(Q063: FXCM 62.9%)。
事前登録: 全体・前半・後半とも 54.28% 超、z ≥ 3.0、年度別 7/10、直近 12 か月が損益分岐以上。
使い方: python3 -I q081_usd_0500.py <FXCM の置き場> <キャッシュ json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F,CACHE=sys.argv[1:3]; BE=1/1.95; h="2021-12"; P=("USDJPY","EURUSD","GBPUSD","AUDUSD","USDCHF","USDCAD")
want={"15:00","16:00","19:00","20:00","20:55","20:56","20:57","20:58","20:59"}
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    X={}
    for p in P:
        m={}
        for fn in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: m[r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
        X[p]=m
    json.dump(X,open(CACHE,"w"))
T=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<4:
        ds=d.strftime("%m/%d/%Y")
        for p in P:
            j=next((X[p][ds+" 20:%02d"%m] for m in (59,58,57,56,55) if ds+" 20:%02d"%m in X[p]),None)
            if not j: continue
            for e,q,lab in (("20:00","16:00","05:00"),("19:00","15:00","04:00")):
                a=X[p].get(ds+" "+e); b=X[p].get(ds+" "+q)
                if a and b and a!=b and j!=a: T[(p,lab,"下げ→HIGH" if a<b else "上げ→LOW")].append((str(d),(j>a) if a<b else (j<a)))
    d+=dt.timedelta(days=1)
def st(v):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; n=len(w); r12=[x[1] for x in v if x[0]>="2025-12"]; yrs=collections.defaultdict(list)
    for dd,x in v: yrs[dd[:4]].append(x)
    return dict(wr=100*sum(w)/n,a=100*sum(a)/len(a),b=100*sum(b)/len(b),z=(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n),n=n,yr=sum(sum(y)/len(y)>BE for k,y in yrs.items() if "2017"<=k<="2026"),r12=100*sum(r12)/max(1,len(r12)))
print("勝率(前半/後半) z n 年 直近 12 か月 | 損益分岐 51.28 / 合格線 54.28")
for p in P:
    for lab in ("05:00","04:00"):
        print(p,lab," | ".join("%s %.1f(%.1f/%.1f) z%.1f n%d %d/10 直近 %.1f"%(dn,s["wr"],s["a"],s["b"],s["z"],s["n"],s["yr"],s["r12"]) for dn in ("下げ→HIGH","上げ→LOW") for s in [st(T[(p,lab,dn)])]))
u=dict(T[("USDJPY","05:00","下げ→HIGH")])
for p in P[1:]:
    for dn in ("下げ→HIGH","上げ→LOW"):
        m=dict(T[(p,"05:00",dn)]); both=[x for x in m if x in u]
        print("  %s %s と USDJPY 05:00: 同じ日に両方 %d 日(%.0f%%)、勝ち負けの一致 %.0f%%"%(p,dn,len(both),100*len(both)/len(m),100*sum(m[x]==u[x] for x in both)/max(1,len(both))))
json.dump({"|".join(k):v for k,v in T.items()},open(CACHE.replace(".json","_trades.json"),"w"))

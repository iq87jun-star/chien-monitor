"""Q111: 仲値の直後(09:55 → 10:05 JST)にドルストレートでドル安の向き(EURUSD・GBPUSD・AUDUSD HIGH)。ゴトー日。FXCM 1 分足の中値、同値は負け。
使い方: python3 -I q111_nakane_usd_pairs.py <FXCM の置き場> <キャッシュ json> <to_live.py のある場所>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections,statistics
F,CACHE,OPS=sys.argv[1:4]; P=("EURUSD","GBPUSD","AUDUSD","USDJPY"); BE=1/1.85; h="2021-12"
if os.path.exists(CACHE): X=json.load(open(CACHE))
else:
    want={"00:55","00:56","00:57","01:05","01:06","01:07","00:30","00:31"}; X={p:{} for p in P}
    for p in P:
        for fn in glob.glob(f"{F}/{p}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(fn,"rt")):
                    if r[0][11:16] in want: X[p][r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
    json.dump(X,open(CACHE,"w"))
sys.path.insert(0,OPS); import to_live as L
def at(p,d,hm):
    for k in range(3):
        v=X[p].get(d.strftime("%m/%d/%Y")+" %02d:%02d"%(hm[0],hm[1]+k))
        if v: return v
def rep(lab,rows):
    if len(rows)<30: print("  ",lab,"本数不足",len(rows)); return
    D=collections.defaultdict(list)
    for d_,w in rows: D[d_].append(w)
    dm=[sum(v)/len(v) for v in D.values()]; n=len(rows); sd=statistics.pstdev(dm) or 1; z=(statistics.mean(dm)-BE)/(sd/math.sqrt(len(dm)))
    a=[w for d_,w in rows if d_<h]; b=[w for d_,w in rows if d_>=h]; r12=[w for d_,w in rows if d_>="2025-12"]; yrs=collections.defaultdict(list)
    for d_,w in rows: yrs[d_[:4]].append(w)
    print("  %s %.1f%%(前半 %.1f / 後半 %.1f)本 %d 日 %d z %.2f 年 %d/10 直近 12 か月 %.1f(%d)"%(lab.ljust(22),100*sum(w for _,w in rows)/n,100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),n,len(dm),z,sum(sum(v)/len(v)>BE for k,v in yrs.items() if "2017"<=k<="2026"),100*sum(r12)/max(1,len(r12)),len(r12)))
G=collections.defaultdict(list); N=collections.defaultdict(list); both=collections.Counter(); d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<5:
        go=L.is_gotobi(d); uj=None
        a,b=at("USDJPY",d,(0,55)),at("USDJPY",d,(1,5))
        if a and b: uj=round(b,3)<round(a,3)
        for p in P[:3]:
            a,b,q=at(p,d,(0,55)),at(p,d,(1,5)),at(p,d,(0,30))
            if a and b:
                w=round(b,5)>round(a,5); (G if go else N)[p].append((str(d),w)); (G if go else N)["全部"].append((str(d),w))
                if go and uj is not None: both[(uj,w)]+=1
                if go and q: G["直前にドル高(%s が下げ)"%("通貨") if a<q else "直前にドル安"].append((str(d),w))
        if go and uj is not None: G["参考: USDJPY LOW"].append((str(d),uj))
    d+=dt.timedelta(days=1)
print("== ゴトー日 09:55 → 10:05、ドルストレート HIGH(損益分岐 54.05、基準 57.05)")
for k in ("全部","EURUSD","GBPUSD","AUDUSD","直前にドル高(通貨 が下げ)","直前にドル安","参考: USDJPY LOW"): rep(k,G[k])
print("== ゴトー日以外の同じ窓"); rep("全部",N["全部"])
print("USDJPY LOW との同じ日の関係(本数): 両方勝ち %d / USDJPY だけ %d / ドルストレートだけ %d / 両方負け %d"%(both[(True,True)],both[(True,False)],both[(False,True)],both[(False,False)]))

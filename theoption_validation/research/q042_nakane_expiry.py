"""Q042: 仲値(v1.25 の時刻割り −4,−3,−1,0,+1 秒で建て)の判定時刻を 10:00 / 10:05(現行)/ 10:10 / 10:15 で比べる。ティックの中値。
使い方: python3 -I q042_nakane_expiry.py <ティックの置き場>
"""
import sys,os,glob,lzma,struct,bisect,collections,statistics
D=sys.argv[1]; PAIRS=("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"); SCH=(-4,-3,-1,0,1); J=(0,2,5,7,10,15,20,30)
def load(f):
    b=open(f,"rb").read()
    if not b: return [],[]
    try: b=lzma.decompress(b)
    except Exception: return None,None
    ts=[];mid=[]
    for i in range(0,len(b),20):
        ms,a,bd,_,_=struct.unpack(">IIIff",b[i:i+20]); ts.append(ms); mid.append((a+bd)/2000)
    return ts,mid
def at(ts,mid,ms,maxage=60000):
    i=bisect.bisect_right(ts,ms)-1
    if i<0 or ms-ts[i]>maxage: return None
    return mid[i]
rows=[]
for d in sorted({os.path.basename(f).split("_")[1] for f in glob.glob(D+"/*_0.bi5")}):
    for k,p in enumerate(PAIRS):
        f0,f1=f"{D}/{p}_{d}_0.bi5",f"{D}/{p}_{d}_1.bi5"
        if not(os.path.exists(f0) and os.path.exists(f1)): continue
        t0,m0=load(f0); t1,m1=load(f1)
        if not t0 or not t1: continue
        e=at(t0,m0,55*60000+SCH[k]*1000)
        js=[]
        for j in J:
            v=at(t1,m1,j*60000) if j>0 else None
            if j==0 or (v is None and j<=2): v=m0[-1] if 3600000-t0[-1]<60000 and j==0 else v
            js.append(v)
        if e is None or None in js: continue
        rows.append((d,p,[x<e-1e-9 for x in js]))
ds=sorted({r[0] for r in rows}); h=ds[len(ds)//2]
print("本数",len(rows),"日数",len(ds),"| 損益分岐 54.05(倍率 1.85 の場合)")
print("判定".ljust(8),"全体".rjust(6),"前半".rjust(6),"後半".rjust(6),"日単位 se")
for i,j in enumerate(J):
    w=[r[2][i] for r in rows]; a=[r[2][i] for r in rows if r[0]<h]; b=[r[2][i] for r in rows if r[0]>=h]
    by=collections.defaultdict(list)
    for r in rows: by[r[0]].append(r[2][i])
    x=[100*sum(v)/len(v) for v in by.values()]
    print(("10:%02d"%j).ljust(8),("%.1f"%(100*sum(w)/len(w))).rjust(6),("%.1f"%(100*sum(a)/len(a))).rjust(6),("%.1f"%(100*sum(b)/len(b))).rjust(6),"%.1f"%(statistics.stdev(x)/len(x)**.5))

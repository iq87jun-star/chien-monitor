"""Q172: 仲値の拒否(213)の模型 — 直前 5 秒の値幅が大きい時に拒否されるとして、粘る時間 T ごとの約定の割合・勝率・期待値。10 年のティック(中値)、判定 10:05、同値は負け。
使い方: python3 -I q172_nakane_reject_model.py <ティックの置き場> <gspc.json>
"""
import sys,os,glob,lzma,struct,bisect,json,math,collections,datetime as dt,statistics
D=sys.argv[1]; PAIRS=("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"); SCH=(-8,-6.8,-5.6,-4.4,-3.2); LAT=0.9; STEP=2.4; PAY=1.85
y=json.load(open(sys.argv[2]))["chart"]["result"][0]; cl=[(str(dt.datetime.fromtimestamp(t,dt.timezone.utc).date()),c) for t,c in zip(y["timestamp"],y["indicators"]["quote"][0]["close"]) if c]
def spx_up(day):
    i=max((i for i,(dd,c) in enumerate(cl) if dd<day),default=None); return None if i is None or i<1 else cl[i][1]>cl[i-1][1]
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
    return None if i<0 or ms-ts[i]>maxage else mid[i]
def rng(ts,mid,ms,w=5000):
    i=bisect.bisect_right(ts,ms-w)-1; j=bisect.bisect_right(ts,ms)
    v=mid[max(i,0):j]
    return (max(v)-min(v))*100 if v else 0.0
T0=55*60000; R=[]
for d in sorted({os.path.basename(f).split("_")[1] for f in glob.glob(D+"/*_0.bi5")}):
    for n,p in enumerate(PAIRS):
        f0,f1=f"{D}/{p}_{d}_0.bi5",f"{D}/{p}_{d}_1.bi5"
        if not(os.path.exists(f0) and os.path.exists(f1)): continue
        t0,m0=load(f0); t1,m1=load(f1)
        if not t0 or not t1: continue
        j=at(t1,m1,5*60000); r0=at(t0,m0,30*60000); pre=at(t0,m0,54*60000+35000); su=spx_up(d)
        if None in (j,r0,pre) or su is None: continue
        if not (pre>r0 or su): continue   # 本番: 条件 1 つ以上
        base=T0+int((SCH[n]+LAT)*1000)
        ent={off:at(t0,m0,T0+off*1000) for off in (-5,2,5,10,15,20,30,45,60)}
        tries=[]   # 巡回: base, base+STEP, ... 定刻 +60 秒まで
        k=0
        while base+int(k*STEP*1000)<=T0+60000:
            ms=base+int(k*STEP*1000); tries.append((ms,at(t0,m0,ms),rng(t0,m0,ms))); k+=1
        R.append(dict(d=d,p=p,j=j,base=tries[0],tries=tries,ent=ent))
days=sorted({r["d"] for r in R}); half=days[len(days)//2]
win=lambda j,e: round(j,3)<round(e,3)
def wr(v): return "%.1f%%(%d)"%(100*sum(v)/len(v),len(v)) if v else "-"
print("本数",len(R),"日数",len(days))
print("== (1) 本番の時刻の建ての直前 5 秒の値幅")
for th in (0.5,1.0):
    hi=[r for r in R if r["base"][2]>=th]; lo=[r for r in R if r["base"][2]<th]
    g={0:collections.defaultdict(list),1:collections.defaultdict(list)}
    for r in R: g[r["base"][2]>=th][r["d"]].append(win(r["j"],r["base"][1]))
    a=[sum(v)/len(v) for v in g[1].values()]; b=[sum(v)/len(v) for v in g[0].values()]
    z=(sum(a)/len(a)-sum(b)/len(b))/math.sqrt(statistics.pvariance(a)/len(a)+statistics.pvariance(b)/len(b))
    print("  値幅 %.1f pip 以上"%th,wr([win(r["j"],r["base"][1]) for r in hi]),"(全体の %.0f%%)"%(100*len(hi)/len(R)),"/ 未満",wr([win(r["j"],r["base"][1]) for r in lo]),"| 日単位の差の z %+.1f"%z,"| 前半",wr([win(r["j"],r["base"][1]) for r in hi if r["d"]<half]),"対",wr([win(r["j"],r["base"][1]) for r in lo if r["d"]<half]),"後半",wr([win(r["j"],r["base"][1]) for r in hi if r["d"]>=half]),"対",wr([win(r["j"],r["base"][1]) for r in lo if r["d"]>=half]))
print("== (2) 建てる時刻ごとの勝率(判定は 10:05)")
print("  "," / ".join("%+d 秒 %s"%(o,wr([win(r["j"],r["ent"][o]) for r in R if r["ent"][o]])) for o in (-5,2,5,10,15,20,30,45,60)))
hi=[r for r in R if r["base"][2]>=0.5]
print("  本番の時刻に値幅 0.5 pip 以上だった回だけ:"," / ".join("%+d 秒 %s"%(o,wr([win(r["j"],r["ent"][o]) for r in hi if r["ent"][o]])) for o in (-5,2,5,10,15,20,30,45,60)))
print("== (3) 拒否の模型(直前 5 秒の値幅がしきい値以上なら拒否、2.4 秒おきに再試行、定刻 +T 秒まで)")
for th in (0.5,1.0):
    print("  しきい値 %.1f pip"%th)
    for T in (5,10,20,30,60):
        out=[]; late=[]
        for r in R:
            f=None
            for ms,px,rg in r["tries"]:
                if ms>T0+T*1000: break
                if px is not None and rg<th: f=(ms,px); break
            out.append((r["d"],None if f is None else win(r["j"],f[1])))
            if f and f[0]>T0+5000: late.append((r["d"],win(r["j"],f[1])))
        fl=[w for _,w in out if w is not None]; ev=sum((PAY-1) if w else -1 for w in fl)/len(out)
        ev1=sum(((PAY-1) if w else -1) for d,w in out if w is not None and d<half)/max(1,sum(1 for d,_ in out if d<half)); ev2=sum(((PAY-1) if w else -1) for d,w in out if w is not None and d>=half)/max(1,sum(1 for d,_ in out if d>=half))
        print("    T=%2d 秒: 約定 %.0f%% 勝率 %s 予定 1 本あたりの期待値 %+.3f(前半 %+.3f / 後半 %+.3f)| +5 秒より後に約定した回 %s"%(T,100*len(fl)/len(out),wr(fl),ev,ev1,ev2,wr([w for _,w in late])))

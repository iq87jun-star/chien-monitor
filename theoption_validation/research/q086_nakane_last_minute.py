"""Q086: 仲値(ゴトー日 LOW、判定 10:05)× 発注の直前 50 秒(09:54:00 → 09:54:50)の自身の値動き。建ては v1.37 の時刻割り(−8.0〜−3.2 秒 + 約定 0.9 秒)。同値は負け。
使い方: python3 -I q086_nakane_last_minute.py <ティックの置き場> <gspc.json>
"""
import sys,os,glob,lzma,struct,bisect,json,math,collections,datetime as dt,statistics
D=sys.argv[1]; PAIRS=("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"); BE=1/1.85; SCH=(-8,-6.8,-5.6,-4.4,-3.2); LAT=0.9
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
    if i<0 or ms-ts[i]>maxage: return None
    return mid[i]
rows=[]
for d in sorted({os.path.basename(f).split("_")[1] for f in glob.glob(D+"/*_0.bi5")}):
    for n,p in enumerate(PAIRS):
        f0,f1=f"{D}/{p}_{d}_0.bi5",f"{D}/{p}_{d}_1.bi5"
        if not(os.path.exists(f0) and os.path.exists(f1)): continue
        t0,m0=load(f0); t1,m1=load(f1)
        if not t0 or not t1: continue
        j=at(t1,m1,5*60000); e=at(t0,m0,55*60000+int((SCH[n]+LAT)*1000)); a=at(t0,m0,54*60000); b=at(t0,m0,54*60000+50000); r0=at(t0,m0,30*60000); pre=at(t0,m0,54*60000+35000)
        if None in (j,e,a,b,r0,pre): continue
        rows.append((d,p,round(j,3)<round(e,3),(b-a)*100,pre>r0,spx_up(d)))
half=sorted({r[0] for r in rows})[len({r[0] for r in rows})//2]
def wr(v): return "%.1f%%(%d)"%(100*sum(v)/len(v),len(v)) if v else "-"
def daydiff(rs):
    g={True:collections.defaultdict(list),False:collections.defaultdict(list)}
    for r in rs:
        if r[3]!=0: g[r[3]>0][r[0]].append(r[2])
    a=[sum(v)/len(v) for v in g[True].values()]; b=[sum(v)/len(v) for v in g[False].values()]
    da=sum(a)/len(a)-sum(b)/len(b); se=math.sqrt(statistics.pvariance(a)/len(a)+statistics.pvariance(b)/len(b)); return 100*da,da/se
print("本数",len(rows),"日数",len({r[0] for r in rows}),"全体",wr([r[2] for r in rows]))
for lab,rs in (("全体",rows),("前半",[r for r in rows if r[0]<half]),("後半",[r for r in rows if r[0]>=half])):
    dfp,z=daydiff(rs); print(lab,"直前 50 秒に上げた",wr([r[2] for r in rs if r[3]>0]),"/ 下げた",wr([r[2] for r in rs if r[3]<0]),"/ 動かず",wr([r[2] for r in rs if r[3]==0]),"| 日単位の差 %+.1fpt z %.2f"%(dfp,z))
print("下げ幅別: 0.5 pip 以上下げ",wr([r[2] for r in rows if r[3]<=-0.5]),"/ 1 pip 以上下げ",wr([r[2] for r in rows if r[3]<=-1]),"/ 2 pip 以上下げ",wr([r[2] for r in rows if r[3]<=-2]),"| 1 pip 以上上げ",wr([r[2] for r in rows if r[3]>=1]),"/ 2 pip 以上上げ",wr([r[2] for r in rows if r[3]>=2]))
for name,fn in (("信号 2 つ(上げ + 株高)",lambda r:r[4] and r[5]),("信号 1 つ",lambda r:r[5] is not None and (bool(r[4])+bool(r[5]))==1),("信号なし(見送りの日)",lambda r:r[5] is not None and not r[4] and not r[5])):
    s=[r for r in rows if fn(r)]; print(" ",name,"上げた",wr([r[2] for r in s if r[3]>0]),"/ 下げた",wr([r[2] for r in s if r[3]<0]))
for p in PAIRS: s=[r for r in rows if r[1]==p]; print(" ",p,"上げた",wr([r[2] for r in s if r[3]>0]),"/ 下げた",wr([r[2] for r in s if r[3]<0]))

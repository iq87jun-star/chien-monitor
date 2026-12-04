"""Q087(Q086 の派生): 窓を 09:54:10 → 09:54:48 にし、3 段階の上に ×1.2 / ×0.8 を掛けた形を比べる。
Q086: 仲値(ゴトー日 LOW、判定 10:05)× 発注の直前 50 秒(09:54:00 → 09:54:50)の自身の値動き。建ては v1.37 の時刻割り(−8.0〜−3.2 秒 + 約定 0.9 秒)。同値は負け。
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
        j=at(t1,m1,5*60000); e=at(t0,m0,55*60000+int((SCH[n]+LAT)*1000)); a=at(t0,m0,54*60000+10000); b=at(t0,m0,54*60000+48000); r0=at(t0,m0,30*60000); pre=at(t0,m0,54*60000+35000)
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
for lab,rs in (("全体",rows),("前半",[r for r in rows if r[0]<half]),("後半",[r for r in rows if r[0]>=half])):
    dfp,z=daydiff(rs); print(lab,"09:54:10→48 に上げた",wr([r[2] for r in rs if r[3]>0]),"/ 下げた",wr([r[2] for r in rs if r[3]<0]),"| 日単位の差 %+.1fpt z %.2f"%(dfp,z))
def tier(r):
    if r[5] is None: return 1.4 if r[4] else 0.4
    return {2:1.5,1:1.0,0:0.0}[int(bool(r[4]))+int(bool(r[5]))]
def run(rs,up_m,dn_m,stake=17700):
    day=collections.defaultdict(float); st=0; pn=0
    for r in rs:
        m=tier(r)*(up_m if r[3]>0 else dn_m if r[3]<0 else 1.0); s=stake*m; x=s*0.85 if r[2] else -s; day[r[0]]+=x; st+=s; pn+=x
    cum=pk=dd=0; mon=collections.defaultdict(float)
    for d_ in sorted(day): cum+=day[d_]; pk=max(pk,cum); dd=max(dd,pk-cum); mon[d_[:7]]+=day[d_]
    return 100*pn/st, pn/len(mon), dd, min(mon.values()), st/len(mon)
for name,(u,dn) in (("3 段階のみ(現行)",(1.0,1.0)),("× 上げ 1.2 / 下げ 0.8",(1.2,0.8)),("× 上げ 1.25 / 下げ 0.75",(1.25,0.75)),("× 上げ 1.0 / 下げ 0.5",(1.0,0.5))):
    a=run(rows,u,dn); b=run([r for r in rows if r[0]<half],u,dn); c=run([r for r in rows if r[0]>=half],u,dn)
    print("%s | 賭け金あたり %+.1f%%(前半 %+.1f / 後半 %+.1f)| ティックのある月の平均 %d 円(賭け金 月 %d)最大DD %d 最悪月 %d"%(name.ljust(22),a[0],b[0],c[0],a[1],a[4],a[2],a[3]))

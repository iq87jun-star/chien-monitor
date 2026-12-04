"""Q085: 仲値の発注の時刻割り。5 本とも定刻(09:55:00)の前に出し終える形(開始 −8 秒など)の勝率を、現行(開始 −4 秒)と比べる。Dukascopy のティック、判定 10:05:00、同値は負け。
約定は発注の約 0.9 秒後(実測)なので、約定時刻 = 発注時刻 + 0.9 秒で建て値を読む。使い方: python3 -I q085_nakane_earlier.py <ティックの置き場>
"""
import sys,os,glob,lzma,struct,bisect
D=sys.argv[1]; PAIRS=("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"); BE=100/1.85; LAT=0.9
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
OFFS=[-20,-15,-12,-10,-8,-6.8,-5.6,-4.4,-4,-3.2,-2.8,-1.6,-0.4,0.8,2,3,5,8,10,15,20,25]
rows=[]; days=sorted({os.path.basename(f).split("_")[1] for f in glob.glob(D+"/*_0.bi5")})
for d in days:
    for p in PAIRS:
        f0,f1=f"{D}/{p}_{d}_0.bi5",f"{D}/{p}_{d}_1.bi5"
        if not(os.path.exists(f0) and os.path.exists(f1)): continue
        t0,m0=load(f0); t1,m1=load(f1)
        if not t0 or not t1: continue
        j=at(t1,m1,5*60000)
        if j is None: continue
        w={}
        for o in OFFS:
            e=at(t0,m0,55*60000+int((o+LAT)*1000)); w[o]=None if e is None else (round(j,3)<round(e,3))
        if None in w.values(): continue
        rows.append((d,p,w))
print("日数",len({r[0] for r in rows}),"本数",len(rows)); half=sorted({r[0] for r in rows})[len({r[0] for r in rows})//2]
def wr(rs,f): v=[f(r) for r in rs]; return 100*sum(v)/len(v)
S=[("全体",rows),("前半",[r for r in rows if r[0]<half]),("後半",[r for r in rows if r[0]>=half])]
print("発注の時刻(定刻からの秒)ごとの勝率(5 通貨合計)")
print(" ".join("%+g:%.1f"%(o,wr(rows,lambda r:r[2][o])) for o in OFFS))
def sched(offs): return lambda r:r[2][offs[PAIRS.index(r[1])]]
for name,offs in (("現行 開始 −4 秒(全部が 1 回で約定した場合)",(-4,-2.8,-1.6,-0.4,0.8)),("開始 −8 秒",(-8,-6.8,-5.6,-4.4,-3.2)),("開始 −10 秒(1.2 秒刻みに近い値)",(-10,-8,-6.8,-5.6,-4.4)),("開始 −12 秒",(-12,-10,-8,-6.8,-5.6)),("実際に近い形: 2 本は定刻前、3 本は +5・+10・+15 秒",(-4,-2.8,5,10,15)),("従来(v1.24 まで)の実際: +2・+12・+10・+14・+15 秒",(2,10,10,15,15))):
    print(name.ljust(40)," / ".join("%s %.1f"%(n,wr(rs,sched(offs))) for n,rs in S))
for p in PAIRS: print(p," ".join("%+g:%.1f"%(o,wr([r for r in rows if r[1]==p],lambda r:r[2][o])) for o in (-12,-8,-4,-0.4,2,5,10,15,25)))

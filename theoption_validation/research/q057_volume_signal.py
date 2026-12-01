"""Q057: 出来高(Dukascopy の出来高・ティック数)を強弱の信号に使えるか。ユーザー「出来高でも検証してください」。
「多い」= その通貨の同じ窓の出来高が、直前 20 回分の中央値より多い(単位の変化・季節をならすため相対値)。
(A) 月曜 3 本: 金曜 1 日(木 21:00 → 金 21:00 UTC)の出来高。金曜の下げとの 2×2 も。
(B) AUDJPY 02:00: 13:00〜16:59 UTC の出来高。直前 4 時間の下げとの 2×2 も。
(C) 仲値 5 本: 09:30:00〜09:54:30 のティック数と出来高(ティックがある 516 日)。建ては v1.25 の時刻割り、判定 10:05。直前の上げとの 2×2 も。
事前登録: 「多い − 少ない」の勝率差 5pt 以上、前半・後半とも同じ向き、z 2.5 以上(月曜は 1.41、仲値は 1.92 で割る)。
使い方: python3 -I q057_volume_signal.py <時間足の置き場> <ティックの置き場>
"""
import sys,os,csv,gzip,json,datetime as dt,math,statistics,collections,glob,lzma,struct,bisect
H,TD=sys.argv[1],sys.argv[2]; D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data")
def wr(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-"
def z(a,b):
    if len(a)<20 or len(b)<20: return 0.0
    p=(sum(a)+sum(b))/(len(a)+len(b)); return (sum(a)/len(a)-sum(b)/len(b))/math.sqrt(p*(1-p)*(1/len(a)+1/len(b)))
def report(name,T,adj,lab2):   # T = (date, win, high_vol, cond2)
    T=[t for t in T if t[2] is not None]; T.sort(key=lambda t:t[0]); h=T[len(T)//2][0]
    a=[t[1] for t in T if t[2]]; b=[t[1] for t in T if not t[2]]
    d=lambda s:100*(sum(t[1] for t in s if t[2])/max(1,sum(1 for t in s if t[2]))-sum(t[1] for t in s if not t[2])/max(1,sum(1 for t in s if not t[2])))
    print("\n==",name,"n",len(T)); print("出来高が多い",wr(a),"/ 少ない",wr(b),"差 %+.1f | 前半 %+.1f 後半 %+.1f | z %.2f"%(d(T),d([t for t in T if t[0]<h]),d([t for t in T if t[0]>=h]),z(a,b)/adj))
    print("2×2(%s): あり×多い %s / あり×少ない %s / なし×多い %s / なし×少ない %s"%(lab2,wr([t[1] for t in T if t[3] and t[2]]),wr([t[1] for t in T if t[3] and not t[2]]),wr([t[1] for t in T if t[3] is False and t[2]]),wr([t[1] for t in T if t[3] is False and not t[2]])))
def hourly_vol(p):
    v={}
    for r in csv.DictReader(gzip.open(f"{H}/{p}.csv.gz","rt")):
        x=float(r["volume"])
        if x>0: v[dt.datetime.strptime(r["timestamp"],"%Y-%m-%d %H:%M:%S")]=x
    return v
def rel(series):   # {key(sorted): value} -> {key: value > 直前 20 個の中央値}
    ks=sorted(series); out={}
    for i,k in enumerate(ks):
        if i>=20: out[k]=series[k]>statistics.median(series[q] for q in ks[i-20:i])
    return out
rows=json.load(open(f"{D}/trades_night_10y.json"))
VOL={p:hourly_vol(p) for p in ("EURJPY","AUDJPY","NZDJPY")}
# (A) 月曜
T=[]
for p in VOL:
    day=collections.defaultdict(float)
    for k,x in VOL[p].items():
        end=(k+dt.timedelta(days=1)).date() if k.hour>=21 else k.date(); day[end]+=x
    fr={d:x for d,x in day.items() if d.weekday()==4}; hi=rel(fr)
    for i,d,w,st,po,c in rows:
        if i==p+"_N6": T.append((d,w,hi.get(dt.date.fromisoformat(d)-dt.timedelta(days=3)),c))
report("(A) 月曜 3 本 × 金曜の出来高",T,1.41,"金曜下落")
# (B) AUDJPY 02:00
win=collections.defaultdict(float)
for k,x in VOL["AUDJPY"].items():
    if 13<=k.hour<=16 and k.weekday()<4: win[k.date()]+=x
hi=rel(win); T=[(d,w,hi.get(dt.date.fromisoformat(d)-dt.timedelta(days=1)),c) for i,d,w,st,po,c in rows if i=="AUDJPY_02"]
report("(B) AUDJPY 02:00 × 13〜17 UTC の出来高",T,1.0,"直前 4 時間に下げ")
# (C) 仲値(ティック)
PAIRS=("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"); SCH=(-4,-3,-1,0,1)
def load(f):
    b=open(f,"rb").read()
    if not b: return None
    try: b=lzma.decompress(b)
    except Exception: return None
    ts=[];m=[];v=[]
    for i in range(0,len(b),20):
        ms,a,bd,av,bv=struct.unpack(">IIIff",b[i:i+20]); ts.append(ms); m.append((a+bd)/2000); v.append(av+bv)
    return ts,m,v
def at(ts,m,ms):
    i=bisect.bisect_right(ts,ms)-1
    return None if i<0 or ms-ts[i]>60000 else m[i]
rec=collections.defaultdict(dict)
for dd in sorted({os.path.basename(f).split("_")[1] for f in glob.glob(TD+"/*_0.bi5")}):
    for k,p in enumerate(PAIRS):
        f0,f1=f"{TD}/{p}_{dd}_0.bi5",f"{TD}/{p}_{dd}_1.bi5"
        if not(os.path.exists(f0) and os.path.exists(f1)): continue
        a=load(f0); b=load(f1)
        if not a or not b or not a[0] or not b[0]: continue
        t0,m0,v0=a; e=at(t0,m0,55*60000+SCH[k]*1000); j=at(b[0],b[1],5*60000); r0=at(t0,m0,30*60000); pre=at(t0,m0,54*60000+30000)
        if None in (e,j,r0,pre): continue
        i0=bisect.bisect_left(t0,30*60000); i1=bisect.bisect_right(t0,54*60000+30000)
        rec[p][dd]=(j<e,pre>r0,i1-i0,sum(v0[i0:i1]))
for lab,ix in (("ティック数",2),("出来高(業者の数量)",3)):
    T=[]
    for p in PAIRS:
        hi=rel({d:x[ix] for d,x in rec[p].items()})
        T+=[(d,x[0],hi.get(d),x[1]) for d,x in rec[p].items()]
    report("(C) 仲値 5 本 × 09:30〜09:54 の"+lab,T,1.92,"直前の上げ")

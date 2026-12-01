"""Q056: 仲値 × 前日の S&P500 の騰落(Q055 で基準を通った唯一の組み合わせ)の掘り下げ。
(1) 既存の強弱(直前の上げ)との 2×2。(2) ティック(v1.25 の時刻割り −4,−3,−1,0,+1 秒で建て、10:05 判定)での再現。(3) 年別。(4) 配分にした場合の賭け金あたりの期待値。
使い方: python3 -I q056_nakane_spx.py <S&P の json> <ティックの置き場>
"""
import sys,os,json,datetime as dt,bisect,collections,glob,lzma,struct
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data")
y=json.load(open(sys.argv[1]))["chart"]["result"][0]
sp=[(dt.datetime.utcfromtimestamp(t).date(),c) for t,c in zip(y["timestamp"],y["indicators"]["quote"][0]["close"]) if c]; spd=[d for d,_ in sp]
def up(day):
    i=bisect.bisect_right(spd,day-dt.timedelta(days=1))-1
    return None if i<1 else sp[i][1]>sp[i-1][1]
def wr(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-"
T=[(d,w,c,up(dt.date.fromisoformat(d))) for i,d,w,st,po,c in json.load(open(f"{D}/trades_nakane_10y.json"))]; T=[t for t in T if t[3] is not None and t[2] is not None]
print("(1) 2×2(分足 10 年、n %d): 直前上げ × 株高 %s / 直前上げ × 株安 %s / 上げなし × 株高 %s / 上げなし × 株安 %s"%(len(T),wr([t[1] for t in T if t[2] and t[3]]),wr([t[1] for t in T if t[2] and not t[3]]),wr([t[1] for t in T if not t[2] and t[3]]),wr([t[1] for t in T if not t[2] and not t[3]])))
print("    株高の日に直前上げだった割合 %.0f%% / 株安の日 %.0f%%"%(100*sum(t[2] for t in T if t[3])/sum(1 for t in T if t[3]),100*sum(t[2] for t in T if not t[3])/sum(1 for t in T if not t[3])))
by=collections.defaultdict(lambda:[[],[]])
for t in T: by[t[0][:4]][0 if t[3] else 1].append(t[1])
print("(3) 年別の差(株高 − 株安):"," ".join("%s %+.0f"%(y_,100*(sum(v[0])/max(1,len(v[0]))-sum(v[1])/max(1,len(v[1])))) for y_,v in sorted(by.items())))
def ev(sub,fn,lo,hi):
    st=pl=0
    for t in sub:
        k=fn(t); k=hi if k is True else lo if k is False else 1.0; st+=k; pl+=k*(0.85 if t[1] else -1)
    return 100*pl/st
h=sorted(t[0] for t in T)[len(T)//2]
for lab,sub in (("全体",T),("前半",[t for t in T if t[0]<h]),("後半",[t for t in T if t[0]>=h])):
    print("(4)",lab,"期待値: 均等 %.1f%% / 現行(直前上げ ×1.4・他 ×0.4) %.1f%% / 株高 ×1.4・株安 ×0.4 %.1f%% / 両方そろえば ×1.4・どちらも無ければ ×0.4・他 ×1.0 %.1f%%"%(ev(sub,lambda t:None,1,1),ev(sub,lambda t:t[2],0.4,1.4),ev(sub,lambda t:t[3],0.4,1.4),ev(sub,lambda t:True if (t[2] and t[3]) else False if (not t[2] and not t[3]) else None,0.4,1.4)))
# (2) ティック
TD=sys.argv[2]; PAIRS=("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"); SCH=(-4,-3,-1,0,1)
def load(f):
    b=open(f,"rb").read()
    if not b: return [],[]
    try: b=lzma.decompress(b)
    except Exception: return [],[]
    ts=[];m=[]
    for i in range(0,len(b),20):
        ms,a,bd,_,_=struct.unpack(">IIIff",b[i:i+20]); ts.append(ms); m.append((a+bd)/2000)
    return ts,m
def at(ts,m,ms):
    i=bisect.bisect_right(ts,ms)-1
    return None if i<0 or ms-ts[i]>60000 else m[i]
K=[]
for dd in sorted({os.path.basename(f).split("_")[1] for f in glob.glob(TD+"/*_0.bi5")}):
    u=up(dt.date.fromisoformat(dd))
    if u is None: continue
    for k,p in enumerate(PAIRS):
        f0,f1=f"{TD}/{p}_{dd}_0.bi5",f"{TD}/{p}_{dd}_1.bi5"
        if not(os.path.exists(f0) and os.path.exists(f1)): continue
        t0,m0=load(f0); t1,m1=load(f1)
        if not t0 or not t1: continue
        e=at(t0,m0,55*60000+SCH[k]*1000); j=at(t1,m1,5*60000); r0=at(t0,m0,30*60000); pre=at(t0,m0,54*60000+30000)
        if None in (e,j,r0,pre): continue
        K.append((dd,j<e,pre>r0,u))
hk=sorted(k[0] for k in K)[len(K)//2]
print("(2) ティック(n %d、日数 %d):"%(len(K),len({k[0] for k in K})))
for lab,sub in (("全体",K),("前半(〜%s)"%hk,[k for k in K if k[0]<hk]),("後半",[k for k in K if k[0]>=hk])):
    print("   ",lab,"株高",wr([k[1] for k in sub if k[3]]),"株安",wr([k[1] for k in sub if not k[3]]),"| 直前上げ",wr([k[1] for k in sub if k[2]]),"上げなし",wr([k[1] for k in sub if not k[2]]),"| 期待値 均等 %.1f%% / 直前上げで配分 %.1f%% / 株高で配分 %.1f%%"%(ev(sub,lambda t:None,1,1),ev(sub,lambda t:t[2],0.4,1.4),ev(sub,lambda t:t[3],0.4,1.4)))
print("\n(5) 配分の形の比較(賭け金あたりの期待値 %。分足 10 年 全体/前半/後半 | ティック 全体/前半/後半)")
def evk(sub,kf,ci,si):
    st=pl=0
    for t in sub:
        k=kf(t[ci],t[si]); st+=k; pl+=k*(0.85 if t[1] else -1)
    return 100*pl/st
SCHEMES=[("均等",lambda c,s:1.0),("現行: 直前上げ 1.4 / 他 0.4",lambda c,s:1.4 if c else 0.4),("株高 1.4 / 株安 0.4",lambda c,s:1.4 if s else 0.4),("掛け算: 直前上げ(1.4/0.4)× 株(1.25/0.75)",lambda c,s:(1.4 if c else 0.4)*(1.25 if s else 0.75)),("足し算: 2 つ 1.6 / 1 つ 1.0 / なし 0.4",lambda c,s:0.4+0.6*c+0.6*s),("足し算: 2 つ 1.5 / 1 つ 1.0 / なし 0(見送り)",lambda c,s:(1.5 if c and s else 1.0 if c or s else 0.0))]
for n,kf in SCHEMES:
    a=[evk(sub,kf,2,3) for sub in (T,[t for t in T if t[0]<h],[t for t in T if t[0]>=h])]
    b=[evk(sub,kf,2,3) for sub in (K,[k for k in K if k[0]<hk],[k for k in K if k[0]>=hk])]
    print(n.ljust(40),"%.1f / %.1f / %.1f | %.1f / %.1f / %.1f"%(*a,*b))
print("ティックの 2×2: 直前上げ×株高",wr([k[1] for k in K if k[2] and k[3]]),"/ 直前上げ×株安",wr([k[1] for k in K if k[2] and not k[3]]),"/ 上げなし×株高",wr([k[1] for k in K if not k[2] and k[3]]),"/ 上げなし×株安",wr([k[1] for k in K if not k[2] and not k[3]]))
